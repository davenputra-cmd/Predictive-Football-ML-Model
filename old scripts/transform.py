# %%
# Primary Function: Compiling the different dataset from different position
# Obsolete due to ingest_full.py no longer take data based off position and therefore need no more compiling
import pandas as pd
from sqlalchemy import create_engine, inspect

print("Starting the Data Transformer Engine...")

# ==========================================
# CONFIGURATION VARIABLES
# ==========================================
TARGET_TEAM = "Manchester Utd"
TARGET_POSITIONS = ['gk', 'df', 'mf', 'fw'] 
# ==========================================

db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)
inspector = inspect(engine) 

team_prefix = TARGET_TEAM.lower().replace(' ', '_')
master_dataframes = []

print(f"Scanning vault for {TARGET_TEAM} data...")

def fetch_and_merge(pos_name):
    std_table = f"{team_prefix}_{pos_name}_standard_history"
    pt_table = f"{team_prefix}_{pos_name}_playingtime_history"
    
    if inspector.has_table(std_table) and inspector.has_table(pt_table):
        print(f"Found historical tables for: {pos_name.upper()}. Merging...")
        df_std = pd.read_sql(f'SELECT * FROM "{std_table}"', engine)
        df_pt = pd.read_sql(f'SELECT * FROM "{pt_table}"', engine)
        
        # --- Column Standardizer ---
        for df in [df_std, df_pt]:
            rename_map = {}
            for col in df.columns:
                col_lower = str(col).lower()
                if 'season' in col_lower and 'Season' not in rename_map.values():
                    rename_map[col] = 'Season'
                elif 'squad' in col_lower and 'Squad' not in rename_map.values():
                    rename_map[col] = 'Squad'
            df.rename(columns=rename_map, inplace=True)
        # ------------------------------------
        
        # Merge horizontally
        merged_df = pd.merge(
            df_std, 
            df_pt, 
            on=['Player_Name', 'Season', 'Squad'], 
            how='inner',
            suffixes=('_std', '_pt')
        )
        merged_df['Master_Position'] = pos_name.upper()
        
        # --- THE NEW FIX: Clean Summary Rows & Reorder Columns ---
        # 1. Drop FBref junk summary rows (e.g. "Manchester Utd (5 Seasons)", or blanks)
        merged_df = merged_df.dropna(subset=['Season'])
        merged_df = merged_df[~merged_df['Season'].astype(str).str.contains('Season', case=False, na=False)]
        
        # 2. Force Player_Name and key identifiers to be the very first columns!
        front_cols = ['Player_Name', 'Master_Position', 'Season', 'Squad']
        other_cols = [c for c in merged_df.columns if c not in front_cols]
        merged_df = merged_df[front_cols + other_cols]
        # ---------------------------------------------------------
        
        return merged_df
    return None

# 1. Logic Routing
all_merged = fetch_and_merge('all')

if all_merged is not None:
    print("'ALL' position data found! Bypassing individual checks.")
    master_dataframes.append(all_merged)
else:
    for pos in TARGET_POSITIONS:
        pos_merged = fetch_and_merge(pos)
        if pos_merged is not None:
            master_dataframes.append(pos_merged)

# 2. Combine and Apply Quality of Life Data Cleaning
if master_dataframes:
    print("\nCombining extracted data...")
    final_master_df = pd.concat(master_dataframes, ignore_index=True)
    
    # ==========================================
    # QUALITY OF LIFE FILTERS
    # ==========================================
    print("\nApplying Quality of Life filters...")
    
    # QoL 1: Deduplicate multi-position players
    initial_rows = len(final_master_df)
    final_master_df = final_master_df.drop_duplicates(subset=['Player_Name', 'Season', 'Squad'], keep='first')
    print(f"   -> Deduplication: Removed {initial_rows - len(final_master_df)} overlapping multi-position rows.")
    
    # QoL 2: Remove Academy/Unused Players
    mp_col = None
    for col in final_master_df.columns:
        if 'MP_std' in col or 'MP_pt' in col or col == 'Playing Time_MP':
            mp_col = col
            break
    
    if mp_col:
        final_master_df[mp_col] = pd.to_numeric(final_master_df[mp_col], errors='coerce').fillna(0)
        
        current_season = final_master_df['Season'].dropna().max()
        current_season_data = final_master_df[final_master_df['Season'] == current_season]
        active_players = current_season_data[current_season_data[mp_col] > 0]['Player_Name'].unique()
        
        pre_filter_len = len(final_master_df)
        final_master_df = final_master_df[final_master_df['Player_Name'].isin(active_players)]
        
        print(f"   -> Academy Filter: Purged {pre_filter_len - len(final_master_df)} historical rows belonging to players with 0 matches in {current_season}.")
    else:
        print("   -> Could not locate the 'Matches Played (MP)' column. Skipping Academy filter.")
    # ==========================================

    print(f"\nSuccess! Final Master DataFrame created with {len(final_master_df)} cleaned historical rows.")
    
    # ==========================================
    # FEATURE ENGINEERING FOR ML MODEL
    # ==========================================
    print("\nEngineering fatigue and workload features for ML...")
    
    # Ensure the data is sorted chronologically for each player
    final_master_df = final_master_df.sort_values(by=['Player_Name', 'Season'])
    
    # 1. Standardize the Minutes and Age columns
    # Find the actual minutes and age columns (they might have suffixes)
    min_col = next((c for c in final_master_df.columns if 'Min_std' in c or 'Min_pt' in c or c == 'Playing Time_Min'), None)
    age_col = next((c for c in final_master_df.columns if 'Age' in c), None)
    
    if min_col and age_col:
        final_master_df['Minutes_Played'] = pd.to_numeric(final_master_df[min_col], errors='coerce').fillna(0)
        final_master_df['Age_Num'] = pd.to_numeric(final_master_df[age_col].astype(str).str[:2], errors='coerce')
        
        # 2. Year-over-Year Workload Spike
        # Shift the minutes column by 1 row (within each player's group) to get last year's minutes
        final_master_df['Previous_Season_Minutes'] = final_master_df.groupby('Player_Name')['Minutes_Played'].shift(1)
        
        # Calculate the % increase or decrease in workload
        final_master_df['Workload_Spike_Pct'] = ((final_master_df['Minutes_Played'] - final_master_df['Previous_Season_Minutes']) / final_master_df['Previous_Season_Minutes'].replace(0, pd.NA)) * 100
        final_master_df['Workload_Spike_Pct'] = final_master_df['Workload_Spike_Pct'].fillna(0).round(2)
        
        # 3. Cumulative 3-Year Wear and Tear
        # Calculate a rolling sum of minutes over the last 3 rows (seasons)
        final_master_df['3_Year_Cumulative_Minutes'] = final_master_df.groupby('Player_Name')['Minutes_Played'].transform(lambda x: x.rolling(window=3, min_periods=1).sum())
        
        # 4. Age-Load Index (Risk Multiplier)
        # Higher index = higher risk. (Minutes * Age) / 1000
        final_master_df['Age_Load_Index'] = (final_master_df['Minutes_Played'] * final_master_df['Age_Num']) / 1000
        final_master_df['Age_Load_Index'] = final_master_df['Age_Load_Index'].round(2)
        
        print("   -> Successfully calculated: Workload_Spike_Pct, 3_Year_Cumulative_Minutes, Age_Load_Index")
    else:
        print("   -> Warning: Could not find Minutes or Age columns to calculate features.")
    # ==========================================
    
    master_table_name = f"{team_prefix}_master_history"
    final_master_df.to_sql(master_table_name, engine, if_exists='replace', index=False)
    print(f"Locked the combined master table '{master_table_name}' into the vault.")
    
    # Print a targeted preview so you can actually see the names in your terminal!
    print("\n--- QUICK DATA PREVIEW ---")
    print(final_master_df[['Player_Name', 'Master_Position', 'Season', 'Squad']].head(10))
    
else:
    print("\nNo data was merged. Run the ingestion script first.")

#print(final_master_df.head(10))

# %%
