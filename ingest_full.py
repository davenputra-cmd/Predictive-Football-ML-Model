import pandas as pd
from sqlalchemy import create_engine, inspect
import undetected_chromedriver as uc
from bs4 import BeautifulSoup
import time
from io import StringIO
import sys

from config import (
    FBREF_LEAGUE_URL,
    FBREF_WAIT_SECONDS,
    LEAGUE_PREFIX,
    SCRAPE_SEASONS,
    TARGET_LEAGUE,
    TARGET_TEAMS_FILE,
    chrome_driver_kwargs,
    require_database_url,
)
from fbref_utils import wait_for_fbref_standings

print("Starting the Multi-Team Match Log Spider...")

# We now use a unified table for the whole league
table_name = f"{LEAGUE_PREFIX}_raw_matchlogs"

engine = create_engine(require_database_url())
inspector = inspect(engine)

# 1. Read the Target Teams from Reconnaissance
try:
    with TARGET_TEAMS_FILE.open("r", encoding="utf-8") as f:
        target_teams = [line.strip() for line in f if line.strip()]
    print(f"Loaded {len(target_teams)} teams from the reconnaissance file.")
except FileNotFoundError:
    print("Error: target_teams.txt not found. Run recon_scraper.py first.")
    sys.exit()

# 2. Checkpoint Resume Logic
scraped_players = []
if inspector.has_table(table_name):
    try:
        existing_logs = pd.read_sql(f'SELECT DISTINCT "Player_Name" FROM "{table_name}"', engine)
        scraped_players = existing_logs['Player_Name'].tolist()
        print(f"Checkpoint found: {len(scraped_players)} players already safely in the vault.")
    except Exception as e:
        print("Could not read existing checkpoint. Starting fresh.")

options = uc.ChromeOptions()
driver = uc.Chrome(options=options, **chrome_driver_kwargs())

try:
    print("Establishing trusted session...")
    league_url = FBREF_LEAGUE_URL

    # Prefer the stable configured competition page. Discover from the index
    # only when a URL has not been configured for the selected league.
    if not league_url:
        driver.get("https://fbref.com/en/comps/")
        time.sleep(6)
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        for a in soup.find_all('a'):
            if a.text and TARGET_LEAGUE.lower() in a.text.lower():
                if a.has_attr('href') and '/comps/' in a['href']:
                    league_url = "https://fbref.com" + a['href']
                    break
            
    if not league_url:
        print(f"Critical Error: Could not find the main link for {TARGET_LEAGUE}.")
        sys.exit(1)

    driver.get(league_url)
    wait_for_fbref_standings(driver, FBREF_WAIT_SECONDS)

    # 3. Loop through the 10 teams
    for team_name in target_teams:
        print(f"\n=========================================")
        print(f"INITIATING EXTRACTION FOR: {team_name.upper()}")
        print(f"=========================================")
        
        driver.get(league_url)
        wait_for_fbref_standings(driver, FBREF_WAIT_SECONDS)
        
        league_soup = BeautifulSoup(driver.page_source, 'html.parser')
        team_url = None
        for a in league_soup.find_all('a'):
            if a.text and team_name.lower() == a.text.lower().strip():
                if a.has_attr('href') and '/squads/' in a['href']:
                    team_url = "https://fbref.com" + a['href']
                    break
        
        if not team_url:
            print(f"Warning: Could not find FBref page for {team_name}. Skipping to next team.")
            continue
            
        driver.get(team_url)
        time.sleep(5)
        
        # Extract the squad roster
        team_soup = BeautifulSoup(driver.page_source, 'html.parser')
        team_table = team_soup.find('table', {'id': lambda L: L and L.startswith('stats_standard_')})
        
        squad_players = []
        if team_table:
            for row in team_table.find('tbody').find_all('tr'):
                player_cell = row.find('th', {'data-stat': 'player'}) or row.find('td', {'data-stat': 'player'})
                if player_cell and player_cell.find('a'):
                    name = player_cell.text.strip()
                    link = "https://fbref.com" + player_cell.find('a')['href']
                    squad_players.append({'name': name, 'url': link})

        print(f"Found {len(squad_players)} players in {team_name} squad.")

        # 4. Extract Match Logs for every player
        for player in squad_players:
            if player['name'] in scraped_players:
                print(f"  -> Skipping {player['name']} - Already in the vault.")
                continue

            print(f"  -> Scanning {player['name']}...")
            try:
                driver.get(player['url'])
                time.sleep(4)
                
                clean_html = driver.page_source.replace('', '')
                player_soup = BeautifulSoup(clean_html, 'html.parser')
                
                std_table = player_soup.find('table', {'id': 'stats_standard_dom_lg'})
                match_log_links = []
                
                if std_table:
                    for row in std_table.find('tbody').find_all('tr'):
                        matches_cell = row.find('td', {'data-stat': 'matches'})
                        if matches_cell and matches_cell.find('a'):
                            match_url = "https://fbref.com" + matches_cell.find('a')['href']
                            if any(season in match_url for season in SCRAPE_SEASONS):
                                match_log_links.append(match_url)
                
                match_log_links = list(set(match_log_links))
                player_match_logs = []
                
                for log_url in match_log_links:
                    driver.get(log_url)
                    time.sleep(4)
                    
                    log_html = driver.page_source.replace('', '')
                    log_soup = BeautifulSoup(log_html, 'html.parser')
                    log_table = log_soup.find('table', {'id': 'matchlogs_all'})
                    
                    if log_table:
                        df_log = pd.read_html(StringIO(str(log_table)))[0]
                        if isinstance(df_log.columns, pd.MultiIndex):
                            df_log.columns = ['_'.join(str(c) for c in col if 'Unnamed' not in str(c)).strip() for col in df_log.columns]
                        else:
                            df_log.columns = [str(c).strip() for c in df_log.columns]
                        
                        df_log['Player_Name'] = player['name']
                        df_log['Team'] = team_name # Tag the data with the correct team!
                        player_match_logs.append(df_log)

                # Instantly save to the vault (Checkpointing)
                if player_match_logs:
                    final_player_df = pd.concat(player_match_logs, ignore_index=True)
                    if 'Date' in final_player_df.columns:
                        final_player_df = final_player_df.dropna(subset=['Date'])
                        final_player_df = final_player_df[final_player_df['Date'] != 'Date']
                    
                    final_player_df.to_sql(table_name, engine, if_exists='append', index=False)
                    scraped_players.append(player['name'])
                    
            except Exception as e:
                print(f"  -> Error processing {player['name']}: {e}. Moving to next.")

finally:
    try:
        driver.quit()
        driver.__class__.__del__ = lambda self: None
    except:
        pass
    print("Multi-team extraction complete.")

# In case of error, check if Docker Desktop is online. If not, open the football_postgres_vault and activate
# To check the database, go to football_postgres_vault and use "psql -U admin -d football_data"
# Use "\dt" to check all of the saved database
