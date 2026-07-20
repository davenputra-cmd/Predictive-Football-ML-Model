# Football Injury Risk Predictor

**Languages:** [English](README.md) | [Deutsch](README-de.md)

## Live App

[Open the Football Injury Risk Dashboard](https://predictive-football-ml-model-dp.streamlit.app/)

---

This project is an automated, end-to-end data engineering and machine learning pipeline designed to predict injury risk in professional football. Teams from the English Premier League are used as the example here, but the codes can be adjusted to any number of leagues and teams. Rather than relying solely on total minutes played, the system continuously extracts match logs and medical records to calculate cumulative physiological strain—specifically isolating fixture congestion (matches on less than 4 days of rest) and structural injury memory. 

An XGBoost classification algorithm processes these workloads to forecast immediate injury risk, with the results deployed to an interactive Streamlit web dashboard for squad-wide and player-specific monitoring.



## Tech Stack
* **Data Extraction:** Python, Selenium, undetected_chromedriver, BeautifulSoup
* **Data Storage:** PostgreSQL (Containerized via Docker)
* **Data Processing & Engineering:** Pandas, NumPy
* **Machine Learning:** Scikit-Learn, XGBoost
* **Web UI / Data Visualization:** Streamlit, Plotly

## System Architecture & Data Pipeline
The system operates autonomously to build a live analytical dataset from raw web sources. 

1. **Extraction (Spiders):** Custom Selenium spiders bypass Cloudflare protections to scrape raw match logs from FBref and historical medical records from Transfermarkt.
2. **Storage (The Vault):** Raw HTML data is parsed into structured DataFrames and loaded directly into a containerized PostgreSQL database.
3. **Feature Engineering:** The system calculates physiological load metrics (e.g., days of rest between matches) and resolves mid-season transfers.
4. **Inference:** The XGBoost model applies historical learned weights to current player data to assign an injury probability percentage.

## Key Engineering Challenges Solved

### 1. The Mid-Season Transfer & Outbound Loan Filter
In professional sports, players frequently change teams mid-season. A naive data merge would split a player's physical fatigue across two separate clubs, corrupting the predictive model. 
* **The Solution:** The pipeline utilizes a **Dynamic Matchweek Filter**. It scans the absolute latest Premier League matchweek a player participated in for the current season, assigns that as their true `Current_Team`, and mathematically rolls all their previous minutes and fatigue from old clubs into that single current row. It simultaneously purges players loaned out to foreign leagues.

### 2. Temporal Injury Anchoring & Formatting Collisions
European and American date format collisions caused false mathematical flags for active injuries. Furthermore, historical injuries lacking a definitive return date caused "ghost injuries" to haunt the model years later.
* **The Solution:** Implemented strict temporal anchors and explicit European datetime parsing (`DD/MM/YYYY`). The system isolates only the single most recent medical event per player and applies a strict 30-day expiration window to undocumented return dates.

## Machine Learning Performance (XGBoost)
The model currently trains on a dataset of **856 player-seasons** across the Premier League.

* **Overall Accuracy:** 65.12%
* **Injury Recall:** 70% (The model successfully identifies 70% of actual injury cases).
* **Optimization Strategy:** The algorithm prioritizes Recall over absolute precision. In professional sports, a false positive (resting a healthy player) is highly preferable to a false negative (playing a vulnerable player who then suffers a catastrophic injury).



### Primary Drivers of Injury (Feature Importance)
1. **Matches on Short Rest (31.34%):** Participating in fixtures with 4 days or fewer of recovery time.
2. **Prior Injury Days (30.84%):** Cumulative days spent in medical rehabilitation during the previous season.
3. **Total Matches Played (13.66%)**
4. **Average Rest Days (12.19%)**
5. **Cumulative Minutes Played (11.97%)**

## Local Setup & Usage

### 1. Environment & Database
Clone the repository and install dependencies:
```bash
pip install -r requirements.txt
