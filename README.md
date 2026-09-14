# Football Injury Risk Predictor

**Languages:** [English](README.md) | [Deutsch](README-de.md)

## Live App

[Open the Football Injury Risk Dashboard](https://predictive-football-ml-model-dp.streamlit.app/)

## Overview

This project is an end-to-end data engineering and machine-learning prototype for analyzing injury risk in professional football. It collects match logs from FBref and injury histories from Transfermarkt, stores them in PostgreSQL, engineers workload features, trains an XGBoost classifier, and presents squad-level results in Streamlit.

The current example covers ten Premier League clubs—the top five and bottom five selected when the league reconnaissance scraper runs. The committed demonstration dataset contains **889 player-seasons across three seasons**.

> **Model status:** The current model is a research prototype, not medical advice. It classifies season-level injury outcomes using season-level workload totals. A future phase will replace this with time-based player snapshots and forward prediction windows before the probability can be interpreted as near-term injury risk.

## Tech Stack

- **Extraction:** Python, Selenium, undetected-chromedriver, Beautiful Soup
- **Storage:** PostgreSQL 15 via Docker Compose
- **Processing:** pandas and NumPy
- **Machine learning:** scikit-learn and XGBoost
- **Dashboard:** Streamlit and Plotly
- **Testing:** pytest

## Pipeline

1. `ingest_leagues.py` identifies the top and bottom five clubs in the configured league.
2. `ingest_full.py` collects player match logs for the configured seasons.
3. `injuries_leagues.py` collects injury histories for those players.
4. `ml_features.py` creates the player-season modeling table.
5. `ml_model.py` trains the model and exports the CSV and model artifacts.
6. `app.py` serves the exported artifacts through Streamlit.

## Local Setup

### 1. Create an environment and install dependencies

```bash
python -m venv .venv
source .venv/Scripts/activate  # Git Bash on Windows
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

Three pin files are layered so the deployed dashboard, the pipeline and CI stay in agreement:

| File | Contents | Used by |
| --- | --- | --- |
| `requirements.txt` | Dashboard runtime only | Streamlit Cloud, `app.py` |
| `requirements-pipeline.txt` | Adds scraping, PostgreSQL and training deps | `ingest_*.py`, `ml_*.py` |
| `requirements-dev.txt` | Adds `pytest` | Local development, CI |

Pins match the environment that exports `xgboost_injury_model.pkl`, so the dashboard always unpickles the model under the same XGBoost major version.

### 2. Configure local settings

Copy the example file and replace the placeholder database password:

```bash
cp .env.example .env
```

`DATABASE_URL` and `POSTGRES_PASSWORD` in `.env` must use the same password. The `.env` file is ignored by Git and must never be committed.

Available settings include:

| Variable | Purpose | Default/example |
| --- | --- | --- |
| `TARGET_LEAGUE` | League discovered by the scraper | `Premier League` |
| `FBREF_LEAGUE_URL` | Direct competition URL that avoids unreliable index discovery | Premier League competition URL |
| `FBREF_WAIT_SECONDS` | Time allowed for FBref security verification | `120` |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection string | Required for pipeline scripts |
| `SCRAPE_SEASONS` | Comma-separated seasons to collect | `2023-2024,2024-2025,2025-2026` |
| `CHROME_VERSION` | Optional Chrome major-version override | Auto-detected when omitted |
| `CHROME_PROFILE_DIR` | Ignored local profile that retains verification cookies | `.chrome-profile` |
| `DATASET_PATH` | Dashboard CSV artifact | `premier_league_ml_dataset.csv` |
| `MODEL_PATH` | Trained model artifact | `xgboost_injury_model.pkl` |

### 3. Start PostgreSQL

```bash
docker compose up -d db
```

### 4. Run the pipeline

```bash
python ingest_leagues.py
python ingest_full.py
python injuries_leagues.py
python ml_features.py
python ml_model.py
```

Scraping depends on third-party page structures and terms of service. Use responsible request rates and confirm that your use complies with the source sites' policies.

### 5. Start the dashboard

```bash
streamlit run app.py
```

## Tests

The unit tests cover season alignment and active-injury date logic without requiring a browser or database:

```bash
pytest -q
```

## Security

- Runtime secrets are read from `.env` or environment variables.
- `.env.example` contains placeholders only and is safe to commit.
- If the former example database password was reused anywhere, rotate it. Removing it from the current files does not remove it from Git history.

## Next Steps

The next planned phase normalizes the database and introduces stable player identifiers. After that, the modeling dataset will move from whole-season rows to time-based snapshots with genuine future injury windows and temporal backtesting.
