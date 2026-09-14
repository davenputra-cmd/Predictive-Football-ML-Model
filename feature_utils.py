"""Pure feature-engineering helpers shared by the pipeline and tests."""

from __future__ import annotations

import pandas as pd


def assign_season(date_value: pd.Timestamp) -> str:
    """Map a date to a European football season beginning in July."""
    year = date_value.year
    return f"{year}-{year + 1}" if date_value.month >= 7 else f"{year - 1}-{year}"


def convert_transfermarkt_season(value: object) -> str:
    """Convert Transfermarkt's 23/24 notation to 2023-2024."""
    text = str(value)
    parts = text.split("/")
    if len(parts) == 2 and all(part.isdigit() and len(part) == 2 for part in parts):
        return f"20{parts[0]}-20{parts[1]}"
    return text


def get_currently_injured_players(
    injuries: pd.DataFrame,
    *,
    as_of: pd.Timestamp | None = None,
    unknown_return_window_days: int = 30,
) -> list[str]:
    """Return players whose latest injury is active at ``as_of``.

    A known return date must be in the future. An unknown return date is treated
    as active only when the injury began within the configured safety window.
    """
    required = {"Player_Name", "Injury", "from", "until"}
    missing = required.difference(injuries.columns)
    if missing:
        raise ValueError(f"Missing injury columns: {', '.join(sorted(missing))}")

    valid = injuries[injuries["Injury"].ne("None")].copy()
    if valid.empty:
        return []

    valid["from_date"] = pd.to_datetime(
        valid["from"], format="%d/%m/%Y", errors="coerce"
    )
    valid["until_date"] = pd.to_datetime(
        valid["until"], format="%d/%m/%Y", errors="coerce"
    )
    latest = (
        valid.sort_values("from_date", ascending=False, na_position="last")
        .drop_duplicates("Player_Name", keep="first")
    )

    today = pd.Timestamp.now().normalize() if as_of is None else pd.Timestamp(as_of)
    cutoff = today - pd.Timedelta(days=unknown_return_window_days)
    known_active = latest["until_date"] > today
    unknown_active = (
        latest["until"].astype(str).str.contains(r"\?", na=False)
        & latest["from_date"].gt(cutoff)
    )
    return latest.loc[known_active | unknown_active, "Player_Name"].tolist()
