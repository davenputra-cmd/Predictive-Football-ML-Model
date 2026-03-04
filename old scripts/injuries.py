# Primary Function: Scrapes injury data from transfermarkt on the desired teams
# Obsolete due to the new logic which search the top and bottom 5 of the desired leagues and not only one specific teams
# Functions overtaken by injuries_leagues.py
import pandas as pd
from sqlalchemy import create_engine
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from bs4 import BeautifulSoup
import time
from io import StringIO

print("Starting the Transfermarkt Injury Spider...")

# Configuration
TARGET_TEAM = "Manchester Utd"
db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)
team_prefix = TARGET_TEAM.lower().replace(' ', '_')
master_table = f"{team_prefix}_master_history"

# 1. Get the list of unique players from our vault
print("Fetching active player list from the vault...")
query = f'SELECT DISTINCT "Player_Name" FROM "{master_table}";' # You can add LIMIT 2 for testing minimum amount of data
try:
    players_df = pd.read_sql(query, engine)
    player_names = players_df['Player_Name'].tolist()
    print(f"Found {len(player_names)} players to search.")
except Exception as e:
    print(f"Error reading from database: {e}")
    exit()

# 2. Initialize the stealth browser
options = uc.ChromeOptions()
driver = uc.Chrome(options=options, version_main=145)

all_injuries = []

try:
    for player in player_names:
        print(f"Searching for: {player}")
        
        # Go to Transfermarkt search
        search_url = f"https://www.transfermarkt.com/schnellsuche/ergebnis/schnellsuche?query={player.replace(' ', '+')}"
        driver.get(search_url)
        time.sleep(5) # Wait for Cloudflare/Load
        
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Find the first player result in the search table
        result_table = soup.find('table', {'class': 'items'})
        if not result_table:
            print(f"   -> No search results found for {player}. Skipping.")
            continue
            
        first_result = result_table.find('td', {'class': 'hauptlink'})
        if not first_result or not first_result.find('a'):
            print(f"   -> Could not extract profile link for {player}. Skipping.")
            continue
            
        profile_link = first_result.find('a')['href']
        
        # Convert the profile URL to the injury history URL
        # Example: /marcus-rashford/profil/spieler/258923 -> /marcus-rashford/verletzungen/spieler/258923
        injury_link = "https://www.transfermarkt.com" + profile_link.replace('/profil/', '/verletzungen/')
        
        print(f"   -> Extracting injuries from: {injury_link}")
        driver.get(injury_link)
        time.sleep(4)
        
        # Parse the injury page
        injury_soup = BeautifulSoup(driver.page_source, 'html.parser')
        injury_table = injury_soup.find('table', {'class': 'items'})
        
        if injury_table:
            df_inj = pd.read_html(StringIO(str(injury_table)))[0]
            df_inj['Player_Name'] = player
            all_injuries.append(df_inj)
            print(f"   -> Successfully extracted {len(df_inj)} injury records.")
        else:
            print(f"   -> No injury history table found for {player}.")

    # 3. Combine and Save
    if all_injuries:
        print("\nCombining all injury data...")
        final_injury_df = pd.concat(all_injuries, ignore_index=True)
        
        # Clean up column names quickly before saving
        final_injury_df.columns = [str(c).strip() for c in final_injury_df.columns]
        
        injury_table_name = f"{team_prefix}_injuries"
        final_injury_df.to_sql(injury_table_name, engine, if_exists='replace', index=False)
        print(f"Locked the injury table '{injury_table_name}' into the vault.")
        
        print("\n--- PREVIEW ---")
        print(final_injury_df.head(5))
    else:
        print("\nNo injury data was extracted.")

finally:
    try:
        driver.quit()
    except:
        pass