# Primary Function: Checking the top and bottom 5 on the chosen leagues

import pandas as pd
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from bs4 import BeautifulSoup
import time
from io import StringIO
import sys

print("Checking Details on desired Leagues...")

TARGET_LEAGUE = "Premier League"

options = uc.ChromeOptions()
driver = uc.Chrome(options=options, version_main=148)

target_teams = []

try:
    print("Establishing trusted session...")
    # 1. Go directly to the Competitions Master Page
    driver.get("https://fbref.com/en/comps/")
    time.sleep(6)

    print(f"Locating the {TARGET_LEAGUE}...")
    
    # 2. Extract the exact URL from the HTML rather than trying to click the screen
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    league_url = None
    
    for a in soup.find_all('a'):
        if a.text and TARGET_LEAGUE.lower() in a.text.lower():
            # Ensure it is an actual competition link and not a random article
            if a.has_attr('href') and '/comps/' in a['href']:
                league_url = "https://fbref.com" + a['href']
                break
                
    if league_url:
        print(f"Link acquired. Navigating to: {league_url}")
        driver.get(league_url)
        time.sleep(5)
    else:
        print(f"Error: Could not find a link for {TARGET_LEAGUE}.")
        driver.quit()
        sys.exit()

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
        
        with open("target_teams.txt", "w", encoding="utf-8") as f:
            for team in target_teams:
                f.write(f"{team}\n")
        print("\nLocked 'target_teams.txt' for the data pipeline.")
        
    else:
        print("Could not locate the standings table on the league page.")

finally:
    try:
        driver.quit()
    except:
        pass
    print("Reconnaissance complete.")