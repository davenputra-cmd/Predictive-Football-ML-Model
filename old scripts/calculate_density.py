# Primary Function: Calculate new variables that deals with intensity and rests between games
# Obsolete due to the new logic which search the top and bottom 5 of the desired leagues and not only one specific teams
# Functions overtaken by ml_features.py
import pandas as pd
from sqlalchemy import create_engine
import numpy as np

print("Starting the Fixture Congestion Engine...")

TARGET_TEAM = "Manchester Utd"
team_prefix = TARGET_TEAM.lower().replace(' ', '_')
db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)

print("Pulling raw match logs from the vault...")
df_logs = pd.read_sql(f'SELECT * FROM "{team_prefix}_raw_matchlogs"', engine)

# 1. Clean the Data
# Convert Date to actual datetime object
df_logs['Date'] = pd.to_datetime(df_logs['Date'], errors='coerce')
df_logs = df_logs.dropna(subset=['Date'])

# Clean Minutes played (convert 'On matchday squad, but did not play' to 0)
df_logs['Min'] = pd.to_numeric(df_logs['Min'], errors='coerce').fillna(0)

# Filter to ONLY matches where the player actually stepped on the pitch
df_played = df_logs[df_logs['Min'] > 0].copy()

# Sort chronologically for each player
df_played = df_played.sort_values(by=['Player_Name', 'Date'])

print("Calculating rest days and congestion metrics...")

# 2. Calculate Rest Days Between Matches
# Shift the date column by 1 to get the 'Previous Match Date'
df_played['Previous_Match_Date'] = df_played.groupby('Player_Name')['Date'].shift(1)
df_played['Rest_Days'] = (df_played['Date'] - df_played['Previous_Match_Date']).dt.days

# 3. Define the Season based on the Date
# European seasons start in July (Month 7)
def assign_season(date_val):
    year = date_val.year
    month = date_val.month
    if month >= 7:
        return f"{year}-{year + 1}"
    else:
        return f"{year - 1}-{year}"

df_played['Season'] = df_played['Date'].apply(assign_season)

# 4. Create Congestion Features
# Let's count how many matches a player played on "Short Rest" (less than 4 days)
df_played['Short_Rest_Match'] = np.where(df_played['Rest_Days'] <= 4, 1, 0)

# Aggregate these metrics by Player and Season
season_density = df_played.groupby(['Player_Name', 'Season']).agg(
    Total_Matches_Played=('Date', 'count'),
    Avg_Rest_Days=('Rest_Days', 'mean'),
    Matches_On_Short_Rest=('Short_Rest_Match', 'sum')
).reset_index()

# Clean up averages
season_density['Avg_Rest_Days'] = season_density['Avg_Rest_Days'].round(1).fillna(7.0)

# 5. Merge with our existing ML Dataset
print("Merging congestion features into the final ML Dataset...")
ml_dataset = pd.read_sql(f'SELECT * FROM "{team_prefix}_ml_dataset"', engine)

# Merge the new density features
final_ml_dataset = pd.merge(ml_dataset, season_density, on=['Player_Name', 'Season'], how='left')

# Fill NaNs for players who didn't play any matches that season
final_ml_dataset['Total_Matches_Played'] = final_ml_dataset['Total_Matches_Played'].fillna(0)
final_ml_dataset['Matches_On_Short_Rest'] = final_ml_dataset['Matches_On_Short_Rest'].fillna(0)
final_ml_dataset['Avg_Rest_Days'] = final_ml_dataset['Avg_Rest_Days'].fillna(7.0)

# 6. Save back to the vault
final_ml_dataset.to_sql(f'{team_prefix}_ml_dataset', engine, if_exists='replace', index=False)

print("\nSuccess! The ML Dataset has been updated.")
print("\n--- NEW FEATURES PREVIEW ---")
preview_cols = ['Player_Name', 'Season', 'Total_Matches_Played', 'Avg_Rest_Days', 'Matches_On_Short_Rest', 'Target_Injured']
print(final_ml_dataset[preview_cols].head(10))