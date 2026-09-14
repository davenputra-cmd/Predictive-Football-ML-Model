import pandas as pd
import pytest

from feature_utils import (
    assign_season,
    convert_transfermarkt_season,
    get_currently_injured_players,
)


@pytest.mark.parametrize(
    ("date", "expected"),
    [
        ("2025-06-30", "2024-2025"),
        ("2025-07-01", "2025-2026"),
        ("2026-01-15", "2025-2026"),
    ],
)
def test_assign_season_boundaries(date, expected):
    assert assign_season(pd.Timestamp(date)) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("23/24", "2023-2024"), ("2025-2026", "2025-2026"), ("None", "None")],
)
def test_convert_transfermarkt_season(value, expected):
    assert convert_transfermarkt_season(value) == expected


def test_current_injury_status_uses_only_latest_event():
    injuries = pd.DataFrame(
        [
            {
                "Player_Name": "Returned Player",
                "Injury": "Old injury",
                "from": "01/01/2026",
                "until": "01/08/2026",
            },
            {
                "Player_Name": "Returned Player",
                "Injury": "Latest injury",
                "from": "01/06/2026",
                "until": "15/06/2026",
            },
            {
                "Player_Name": "Active Player",
                "Injury": "Muscle injury",
                "from": "10/07/2026",
                "until": "10/08/2026",
            },
            {
                "Player_Name": "Recent Unknown",
                "Injury": "Unknown return",
                "from": "10/07/2026",
                "until": "?",
            },
            {
                "Player_Name": "Old Unknown",
                "Injury": "Unknown return",
                "from": "01/05/2026",
                "until": "?",
            },
            {
                "Player_Name": "Healthy Player",
                "Injury": "None",
                "from": "None",
                "until": "None",
            },
        ]
    )

    result = get_currently_injured_players(
        injuries, as_of=pd.Timestamp("2026-07-20")
    )

    assert set(result) == {"Active Player", "Recent Unknown"}


def test_current_injury_status_validates_schema():
    with pytest.raises(ValueError, match="Missing injury columns"):
        get_currently_injured_players(pd.DataFrame({"Player_Name": []}))
