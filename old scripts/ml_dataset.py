# Primary Function: Combine datasets from FBRef and Transfermarkt (data on playing time + injuries)
# Obsolete due to the new logic which search the top and bottom 5 of the desired leagues and not only one specific teams
# Functions overtaken by ml_features.py
import pandas as pd
from sqlalchemy import create_engine

print("Starting the ML Dataset Builder...")

TARGET_TEAM = "Manchester Utd"
team_prefix = TARGET_TEAM.lower().replace(' ', '_')

db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)

# 1. Load both tables from the vault
print("Pulling Features and Injury logs from the vault...")
df_features = pd.read_sql(f'SELECT * FROM "{team_prefix}_master_history"', engine)
df_injuries = pd.read_sql(f'SELECT * FROM "{team_prefix}_injuries"', engine)

# 2. Clean the Transfermarkt Injury Data
print("Standardizing injury timelines and formats...")
# Remove the word 'days' and convert to integer
df_injuries['Days'] = df_injuries['Days'].astype(str).str.replace(' days', '', regex=False).str.replace('-', '0', regex=False)
df_injuries['Days'] = pd.to_numeric(df_injuries['Days'], errors='coerce').fillna(0)

# Convert TM Season format '23/24' to FBref format '2023-2024'
def convert_season(tm_season):
    try:
        parts = str(tm_season).split('/')
        if len(parts) == 2:
            start_year = "20" + parts[0]
            end_year = "20" + parts[1]
            return f"{start_year}-{end_year}"
    except:
        pass
    return tm_season

df_injuries['Season_Aligned'] = df_injuries['Season'].apply(convert_season)

# 3. Aggregate Injuries (Sum days missed per player, per season)
season_injuries = df_injuries.groupby(['Player_Name', 'Season_Aligned'])['Days'].sum().reset_index()
season_injuries.rename(columns={'Days': 'Total_Days_Injured', 'Season_Aligned': 'Season'}, inplace=True)

# 4. Merging the 2 dataframes
print("Merging Target Variables with Feature data...")
ml_dataset = pd.merge(df_features, season_injuries, on=['Player_Name', 'Season'], how='left')

# If a player had no injuries in a season, they will have NaN. Fill with 0.
ml_dataset['Total_Days_Injured'] = ml_dataset['Total_Days_Injured'].fillna(0)

# 5. Create the Classification Target Variable
# 1 = Suffered an injury that season, 0 = Healthy
ml_dataset['Target_Injured'] = (ml_dataset['Total_Days_Injured'] > 0).astype(int)

# 6. Save the Final ML Dataset
ml_table_name = f"{team_prefix}_ml_dataset"
ml_dataset.to_sql(ml_table_name, engine, if_exists='replace', index=False)

print(f"Success, the unified dataset '{ml_table_name}' is saved in the database.")

print("\n--- ML DATASET PREVIEW ---")
columns_to_show = ['Player_Name', 'Season', 'Minutes_Played', 'Workload_Spike_Pct', 'Total_Days_Injured', 'Target_Injured']
# Filter columns that actually exist in the dataframe to prevent errors
existing_cols = [col for col in columns_to_show if col in ml_dataset.columns]
print(ml_dataset[existing_cols].head(10))
# Output should follow this pattern: Player Name -> Season -> Minutes Played -> Workload Spike -> Target Injured (0 or 1).