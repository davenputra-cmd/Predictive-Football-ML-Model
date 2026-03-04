# Primary Function: Scraping injury data based off the 10 chosen teams of specific leagues
 
import pandas as pd
from sqlalchemy import create_engine, inspect
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
import time
import urllib.parse
from io import StringIO

print("Starting the Multi-Team Injury Spider...")

TARGET_LEAGUE = "Premier League"
# Use the unified league tables
source_table = f"{TARGET_LEAGUE.lower().replace(' ', '_')}_raw_matchlogs"
target_table = f"{TARGET_LEAGUE.lower().replace(' ', '_')}_injuries"

db_url = 'postgresql://admin:REDACTED_ROTATE_ME@localhost:5432/football_data'
engine = create_engine(db_url)
inspector = inspect(engine)

# 1. Get the list of players we just scraped from FBref
try:
    query = f'SELECT DISTINCT "Player_Name", "Team" FROM "{source_table}";'
    df_players = pd.read_sql(query, engine)
    players_to_scrape = df_players.to_dict('records')
    print(f"Loaded {len(players_to_scrape)} players from the match logs vault.")
except Exception as e:
    print(f"Error: Could not read '{source_table}'. Ensure ingest_full.py finishes first.")
    exit()

# 2. Checkpoint Logic
scraped_players = []
if inspector.has_table(target_table):
    try:
        existing = pd.read_sql(f'SELECT DISTINCT "Player_Name" FROM "{target_table}"', engine)
        scraped_players = existing['Player_Name'].tolist()
        print(f"Checkpoint found: {len(scraped_players)} players already safely in the vault.")
    except Exception as e:
        pass

options = uc.ChromeOptions()
driver = uc.Chrome(options=options, version_main=145)

try:
    print("Establishing trusted session...")
    driver.get("https://www.transfermarkt.com/")
    time.sleep(6)

    for p in players_to_scrape:
        player_name = p['Player_Name']
        team_name = p['Team']

        if player_name in scraped_players:
            print(f"Skipping {player_name} - Already in the vault.")
            continue
            
        print(f"Searching for injuries: {player_name} ({team_name})")
        
        # Search Transfermarkt
        search_url = f"https://www.transfermarkt.com/schnellsuche/ergebnis/schnellsuche?query={urllib.parse.quote(player_name)}"
        driver.get(search_url)
        time.sleep(4)

        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        player_link = None
        table = soup.find('table', {'class': 'items'})
        if table:
            first_row = table.find('tbody').find('tr')
            if first_row:
                a_tag = first_row.find('td', {'class': 'hauptlink'}).find('a')
                if a_tag:
                    base_href = a_tag['href']
                    injury_href = base_href.replace('profil', 'verletzungen')
                    player_link = "https://www.transfermarkt.com" + injury_href

        if not player_link:
            print(f"  -> Could not find Transfermarkt profile for {player_name}.")
            continue

        driver.get(player_link)
        time.sleep(4)

        inj_soup = BeautifulSoup(driver.page_source, 'html.parser')
        inj_table = inj_soup.find('table', {'class': 'items'})
        
        if inj_table:
            # Applying the StringIO fix for Pandas
            df_inj = pd.read_html(StringIO(str(inj_table)))[0]
            df_inj['Player_Name'] = player_name
            df_inj['Team'] = team_name
            
            df_inj.to_sql(target_table, engine, if_exists='append', index=False)
            scraped_players.append(player_name)
            print(f"  -> Success: Saved injury records for {player_name}.")
        else:
            print(f"  -> No injury history found for {player_name}.")
            # Save a dummy row so we don't repeatedly search for completely healthy players
            dummy_data = pd.DataFrame([{'Season': 'None', 'Injury': 'None', 'from': 'None', 'until': 'None', 'Days': '0 days', 'Games missed': '0', 'Player_Name': player_name, 'Team': team_name}])
            dummy_data.to_sql(target_table, engine, if_exists='append', index=False)
            scraped_players.append(player_name)

finally:
    try:
        driver.quit()
    except:
        pass
    print("Injury extraction cleanly shut down.")