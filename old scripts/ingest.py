# Base logic for the whole App
# Primary function: Allow data extraction of specific Leagues/Team/Position 
# Started with scrapping direct html text of desired clubs
# In the end, the logic was made more complex by using step by step web crawler 
# Obsolete due to the new logic which search the top and bottom 5 of the desired leagues and not only one specific teams
# Functions overtaken by ingest_full.py
import pandas as pd
from io import StringIO
from sqlalchemy import create_engine
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
import time

print("Starting the App...")

# ==========================================
# ⚙️ CONFIGURATION VARIABLES
# ==========================================
TARGET_LEAGUE = "Premier League"
TARGET_TEAM = "Manchester Utd"
TARGET_POSITION = "FW"  # Options: 'GK', 'DF', 'MF', 'FW', or 'ALL'
# ==========================================

# Format: postgresql://user:password@localhost:port/database_name
db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)

options = uc.ChromeOptions()
driver = uc.Chrome(options=options, version_main=145)

try:
    # 1. Build Trust & Navigate to Team Page
    print("Step 1: Establishing trusted session...")
    driver.get("https://fbref.com/en/")
    time.sleep(6)

    print(f"Step 2: Navigating to {TARGET_TEAM}...")
    # Find the league link and use JavaScript to click it (bypassing ads)
    league_link = driver.find_element(By.PARTIAL_LINK_TEXT, TARGET_LEAGUE)
    driver.execute_script("arguments[0].click();", league_link)
    time.sleep(4)
    
    # Find the team link and use JavaScript to click it
    team_link = driver.find_element(By.PARTIAL_LINK_TEXT, TARGET_TEAM)
    driver.execute_script("arguments[0].click();", team_link)
    time.sleep(5)

    # 2. Extract Player Links (The Efficiency Upgrade)
    print("Step 3: Scanning the table for player profiles...")
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    
    # Find the main standard stats table
    team_table = soup.find('table', {'id': lambda L: L and L.startswith('stats_standard_')})
    
    target_players = []
    
    if team_table:
        # Loop through every row in the table
        for row in team_table.find('tbody').find_all('tr'):
            # Grab the position and the player name cells
            pos_cell = row.find('td', {'data-stat': 'position'})
            player_cell = row.find('th', {'data-stat': 'player'}) or row.find('td', {'data-stat': 'player'})
            
            if pos_cell and player_cell and player_cell.find('a'):
                pos = pos_cell.text.strip()
                name = player_cell.text.strip()
                link = "https://fbref.com" + player_cell.find('a')['href']
                
                # Check if the player matches our target position
                if TARGET_POSITION == 'ALL' or TARGET_POSITION in pos:
                    target_players.append({'name': name, 'url': link})

    print(f"Found {len(target_players)} players matching position: {TARGET_POSITION}")

    # 3. Traverse Individual Player Pages
    all_standard_stats = []
    all_playing_time = []

    for player in target_players:
        print(f"Extracting historical data for {player['name']}...")
        driver.get(player['url'])
        time.sleep(5)  # Crucial to wait so we don't trigger Cloudflare rate limits!
        
        # Unhide the HTML comments
        clean_html = driver.page_source.replace('', '')
        player_soup = BeautifulSoup(clean_html, 'html.parser')
        
        # Extract Table 1: Standard Stats (Domestic Leagues)
        std_table = player_soup.find('table', {'id': 'stats_standard_dom_lg'})
        if std_table:
            df_std = pd.read_html(StringIO(str(std_table)))[0]
            # Clean columns
            df_std.columns = ['_'.join(c).strip() if isinstance(c, tuple) else c for c in df_std.columns]
            df_std['Player_Name'] = player['name']  # Tag the data with the player's name!
            all_standard_stats.append(df_std)
            
        # Extract Table 2: Playing Time (Domestic Leagues)
        pt_table = player_soup.find('table', {'id': 'stats_playing_time_dom_lg'})
        if pt_table:
            df_pt = pd.read_html(StringIO(str(pt_table)))[0]
            df_pt.columns = ['_'.join(c).strip() if isinstance(c, tuple) else c for c in df_pt.columns]
            df_pt['Player_Name'] = player['name']
            all_playing_time.append(df_pt)

    # 4. Combine and Load into Database
    if all_standard_stats and all_playing_time:
        print("Cleaning and combining historical data...")
        final_std_df = pd.concat(all_standard_stats, ignore_index=True)
        final_pt_df = pd.concat(all_playing_time, ignore_index=True)
        
        table_prefix = f"{TARGET_TEAM.lower().replace(' ', '_')}_{TARGET_POSITION.lower()}"
        
        final_std_df.to_sql(f"{table_prefix}_standard_history", engine, if_exists='replace', index=False)
        final_pt_df.to_sql(f"{table_prefix}_playingtime_history", engine, if_exists='replace', index=False)
        
        print("Success! Historical data locked in the vault.")
    else:
        print("No historical tables found for these players.")

finally:
    pass

# In case of error, check if Docker Desktop is online. If not, open the football_postgres_vault and activate
# To check the database, go to football_postgres_vault and use "psql -U admin -d football_data"
# Use "\dt" to check all of the saved database