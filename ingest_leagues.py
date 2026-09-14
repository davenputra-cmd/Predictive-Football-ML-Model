# Primary Function: Checking the top and bottom 5 on the chosen leagues

import pandas as pd
import undetected_chromedriver as uc
from bs4 import BeautifulSoup
import time
from io import StringIO
import sys

from config import (
    FBREF_LEAGUE_URL,
    FBREF_WAIT_SECONDS,
    TARGET_LEAGUE,
    TARGET_TEAMS_FILE,
    chrome_driver_kwargs,
)
from fbref_utils import wait_for_fbref_standings

print("Checking Details on desired Leagues...")

options = uc.ChromeOptions()
driver = uc.Chrome(options=options, **chrome_driver_kwargs())

target_teams = []

try:
    print("Establishing trusted session...")
    league_url = FBREF_LEAGUE_URL

    # The competitions index is frequently blocked or changed. Prefer a stable,
    # configured competition page and retain index discovery for other leagues.
    if not league_url:
        driver.get("https://fbref.com/en/comps/")
        time.sleep(6)
        print(f"Locating the {TARGET_LEAGUE} from the competitions index...")
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        for a in soup.find_all('a'):
            if a.text and TARGET_LEAGUE.lower() in a.text.lower():
                if a.has_attr('href') and '/comps/' in a['href']:
                    league_url = "https://fbref.com" + a['href']
                    break
                
    if league_url:
        print(f"Navigating directly to: {league_url}")
        driver.get(league_url)
        wait_for_fbref_standings(driver, FBREF_WAIT_SECONDS)
    else:
        print(f"Error: Could not find a link for {TARGET_LEAGUE}.")
        sys.exit(1)

    print("Scanning current league standings...")
    # Update the soup variable for the new page
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    
    standings_table = soup.find('table', {'id': lambda L: L and L.startswith('results') and 'overall' in L})
    
    if standings_table:
        df_standings = pd.read_html(StringIO(str(standings_table)))[0]
        
        teams = df_standings['Squad'].astype(str).str.strip().tolist()
        
        top_5 = teams[:5]
        bottom_5 = teams[-5:]
        
        target_teams = top_5 + bottom_5
        
        print(f"\nSuccessfully identified the 10 target teams for the {TARGET_LEAGUE} DNA profile:")
        print("\n--- TOP 5 ---")
        for t in top_5: 
            print(f"  {t}")
        print("\n--- BOTTOM 5 ---")
        for t in bottom_5: 
            print(f"  {t}")
        
        with TARGET_TEAMS_FILE.open("w", encoding="utf-8") as f:
            for team in target_teams:
                f.write(f"{team}\n")
        print("\nLocked 'target_teams.txt' for the data pipeline.")
        
    else:
        print("Could not locate the standings table on the league page.")

finally:
    try:
        driver.quit()
        # undetected-chromedriver calls quit() again from __del__ on Windows.
        driver.__class__.__del__ = lambda self: None
    except:
        pass
    print("Reconnaissance complete.")
