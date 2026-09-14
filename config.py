"""Central configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

TARGET_LEAGUE = os.getenv("TARGET_LEAGUE", "Premier League")
LEAGUE_PREFIX = TARGET_LEAGUE.lower().replace(" ", "_")

_KNOWN_FBREF_LEAGUE_URLS = {
    "Premier League": "https://fbref.com/en/comps/9/Premier-League-Stats",
}
FBREF_LEAGUE_URL = os.getenv("FBREF_LEAGUE_URL") or _KNOWN_FBREF_LEAGUE_URLS.get(
    TARGET_LEAGUE
)

DATABASE_URL = os.getenv("DATABASE_URL")

TARGET_TEAMS_FILE = Path(os.getenv("TARGET_TEAMS_FILE", BASE_DIR / "target_teams.txt"))
DATASET_PATH = Path(
    os.getenv("DATASET_PATH", BASE_DIR / "premier_league_ml_dataset.csv")
)
MODEL_PATH = Path(os.getenv("MODEL_PATH", BASE_DIR / "xgboost_injury_model.pkl"))

SCRAPE_SEASONS = tuple(
    season.strip()
    for season in os.getenv(
        "SCRAPE_SEASONS", "2023-2024,2024-2025,2025-2026"
    ).split(",")
    if season.strip()
)

_chrome_version = os.getenv("CHROME_VERSION", "").strip()
CHROME_VERSION = int(_chrome_version) if _chrome_version else None
FBREF_WAIT_SECONDS = int(os.getenv("FBREF_WAIT_SECONDS", "120"))
CHROME_PROFILE_DIR = Path(
    os.getenv("CHROME_PROFILE_DIR", BASE_DIR / ".chrome-profile")
)


def chrome_driver_kwargs() -> dict[str, int | str]:
    """Return shared driver settings, including a persistent local profile."""
    kwargs: dict[str, int | str] = {"user_data_dir": str(CHROME_PROFILE_DIR)}
    if CHROME_VERSION:
        kwargs["version_main"] = CHROME_VERSION
    return kwargs


def require_database_url() -> str:
    """Return the database URL or explain how to configure it."""
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is not configured. Copy .env.example to .env and set "
            "the PostgreSQL connection string."
        )
    return DATABASE_URL
