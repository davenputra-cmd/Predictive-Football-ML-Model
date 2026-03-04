# Primary Function: Calculate density of games (average match per weeks), while also preparing the dataframe to be used as features on ML Model
#%%

import pandas as pd
from sqlalchemy import create_engine
import numpy as np

print("Starting to build datasets for Feature Engineering...")

TARGET_LEAGUE = "Premier League"
prefix = TARGET_LEAGUE.lower().replace(' ', '_')

db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)

print("Pulling Raw Match Logs and Injuries from the vault...")
df_logs = pd.read_sql(f'SELECT * FROM "{prefix}_raw_matchlogs"', engine)
df_injuries = pd.read_sql(f'SELECT * FROM "{prefix}_injuries"', engine)

# --- 1. ENGINEER MATCH LOG FEATURES ---
df_logs['Date'] = pd.to_datetime(df_logs['Date'], errors='coerce')
df_logs = df_logs.dropna(subset=['Date'])

def assign_season(date_val):
    year = date_val.year
    month = date_val.month
    return f"{year}-{year + 1}" if month >= 7 else f"{year - 1}-{year}"

df_logs['Season'] = df_logs['Date'].apply(assign_season)

# Filter 0-minute bench appearances for the workload math
df_logs['Min'] = pd.to_numeric(df_logs['Min'], errors='coerce').fillna(0)
df_played = df_logs[df_logs['Min'] > 0].copy()
df_played = df_played.sort_values(by=['Player_Name', 'Date'])

df_played['Previous_Match_Date'] = df_played.groupby('Player_Name')['Date'].shift(1)
df_played['Rest_Days'] = (df_played['Date'] - df_played['Previous_Match_Date']).dt.days
df_played['Short_Rest_Match'] = np.where(df_played['Rest_Days'] <= 4, 1, 0)

# --- THE TRANSFER & LOAN FIX (DYNAMIC MATCHWEEK FILTER) ---
# 1. Clean the FBref 'Squad' column (removes 'eng ' or 'fr ' prefixes)
df_logs['Squad_Clean'] = df_logs['Squad'].astype(str).str.replace(r'^[a-z]{2,3}\s', '', regex=True)

# 2. Find the absolute latest Matchweek the player participated in for EACH season
latest_matches = df_logs[df_logs['Round'].str.contains('Matchweek', na=False)]
latest_matches = latest_matches.sort_values(by=['Player_Name', 'Date'])

# Extract their true current squad based on that final matchweek
latest_team = latest_matches.groupby(['Player_Name', 'Season'])['Squad_Clean'].last().reset_index()
latest_team.rename(columns={'Squad_Clean': 'Current_Team'}, inplace=True)

# 3. Merge this true squad back into the active match history
df_played = pd.merge(df_played, latest_team, on=['Player_Name', 'Season'], how='left')

# Fallback: if they did not play a league Matchweek, use their original Team column
df_played['Current_Team'] = df_played['Current_Team'].fillna(df_played['Team'])

# 4. Aggregate physiological loads strictly under this true Current_Team
features = df_played.groupby(['Player_Name', 'Current_Team', 'Season']).agg(
    Minutes_Played=('Min', 'sum'),
    Total_Matches_Played=('Date', 'count'),
    Avg_Rest_Days=('Rest_Days', 'mean'),
    Matches_On_Short_Rest=('Short_Rest_Match', 'sum')
).reset_index()

features.rename(columns={'Current_Team': 'Team'}, inplace=True)
features['Avg_Rest_Days'] = features['Avg_Rest_Days'].round(1).fillna(7.0)

# 5. The Premier League Purge: Completely remove players whose 25/26 team is not in our target list
try:
    with open('target_teams.txt', 'r') as f:
        target_clubs = [line.strip() for line in f.readlines() if line.strip()]
    
    # Identify what team every player played for at the very end of 2025-2026
    current_season_teams = features[features['Season'] == '2025-2026'].groupby('Player_Name')['Team'].last()
    
    # Keep only players whose final 25/26 team is actively in our target list
    valid_players = current_season_teams[current_season_teams.isin(target_clubs)].index.tolist()
    
    # Filter the entire dataset to only include these valid players
    features = features[features['Player_Name'].isin(valid_players)]
    print(f"Applied dynamic Matchweek filters. Purged outbound loans and updated mid-season transfers.")
except FileNotFoundError:
    print("Warning: target_teams.txt not found. Could not apply outbound loan filters.")
    
# --- 2. ENGINEER INJURY TARGET VARIABLES ---
df_injuries['Days'] = df_injuries['Days'].astype(str).str.replace(' days', '', regex=False).str.replace('-', '0', regex=False)
df_injuries['Days'] = pd.to_numeric(df_injuries['Days'], errors='coerce').fillna(0)

def convert_season(tm_season):
    try:
        parts = str(tm_season).split('/')
        if len(parts) == 2:
            return f"20{parts[0]}-20{parts[1]}"
    except: pass
    return tm_season

df_injuries['Season_Aligned'] = df_injuries['Season'].apply(convert_season)

season_injuries = df_injuries.groupby(['Player_Name', 'Season_Aligned'])['Days'].sum().reset_index()
season_injuries.rename(columns={'Days': 'Total_Days_Injured', 'Season_Aligned': 'Season'}, inplace=True)

# --- 3. MERGE ALL DATAFRAMES ---
print("Merging physiological loads with medical records...")
ml_dataset = pd.merge(features, season_injuries, on=['Player_Name', 'Season'], how='left')
ml_dataset['Total_Days_Injured'] = ml_dataset['Total_Days_Injured'].fillna(0)
ml_dataset['Target_Injured'] = (ml_dataset['Total_Days_Injured'] > 0).astype(int)

# --- 4. PREVIOUS INJURY & CURRENTLY INJURED FLAGS ---
ml_dataset = ml_dataset.sort_values(by=['Player_Name', 'Season'])
ml_dataset['Days_Injured_Previous_Season'] = ml_dataset.groupby('Player_Name')['Total_Days_Injured'].shift(1).fillna(0)

# 1. Filter out the healthy dummy rows so they do not confuse the math
valid_injuries = df_injuries[df_injuries['Injury'] != 'None'].copy()

# 2. Safely parse dates forcing the European format (DD/MM/YYYY)
valid_injuries['from_date'] = pd.to_datetime(valid_injuries['from'], format='%d/%m/%Y', errors='coerce')
valid_injuries['until_date'] = pd.to_datetime(valid_injuries['until'], format='%d/%m/%Y', errors='coerce')

# 3. Sort chronologically and grab ONLY the single most recent injury per player
latest_inj = valid_injuries.sort_values('from_date', ascending=False).groupby('Player_Name').first().reset_index()

today = pd.Timestamp.now()
thirty_days_ago = today - pd.Timedelta(days=30)

# Flag 1: The return date is explicitly in the future
future_condition = latest_inj['until_date'] > today

# Flag 2: The return date is unknown (?), AND the injury started very recently (last 30 days)
unknown_condition = latest_inj['until'].astype(str).str.contains(r'\?', na=False) & (latest_inj['from_date'] > thirty_days_ago)

# Extract the final clean list
currently_injured_players = latest_inj[future_condition | unknown_condition]['Player_Name'].tolist()

# Add the operational business logic flag
ml_dataset['Is_Currently_Injured'] = ml_dataset['Player_Name'].isin(currently_injured_players).astype(int)

table_name = f"{prefix}_ml_dataset"
ml_dataset.to_sql(table_name, engine, if_exists='replace', index=False)

print(f"\nDataset for the entire {TARGET_LEAGUE} is completed.")
# %%
