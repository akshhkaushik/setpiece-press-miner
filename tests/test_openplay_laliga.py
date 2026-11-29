"""Checks for the openplay La Liga 2021/22-2025/26 summaries."""

import importlib.util
import os
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/openplay_laliga.py"
spec = importlib.util.spec_from_file_location("openplay_laliga", SCRIPT)
openplay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(openplay)


def event(match_id, team_id, kind, **kw):
    base = {
        "match_id": match_id,
        "team_id": team_id,
        "type": kind,
        "period": "FirstHalf",
        "is_shot": False,
        "is_goal": False,
        "xg": None,
        "play_pattern": None,
        "q_OwnGoal": False,
        "x": 50.0,
    }
    return {**base, **kw}


def test_own_goal_counts_for_the_opponent_and_is_not_a_shot():
    matches = pd.DataFrame(
        [
            {
                "match_id": 1,
                "home_team_id": 10,
                "home_team": "A",
                "away_team_id": 20,
                "away_team": "B",
            }
        ]
    )
    events = pd.DataFrame(
        [
            event(1, 10, "Goal", is_shot=True, is_goal=True, xg=0.3, play_pattern="From Corner"),
            event(1, 20, "Goal", is_shot=True, is_goal=True, q_OwnGoal=True),
            event(1, 20, "SavedShot", is_shot=True, xg=0.1),
            event(1, 10, "CornerAwarded"),
        ]
    )
    teams = openplay.summarise(events, matches)
    a, b = teams["10"], teams["20"]
    assert (a["goals_for"], a["own_goals_received"], a["goals_against"]) == (2, 1, 0)
    assert (b["goals_for"], b["goals_against"]) == (0, 2)
    assert a["shots_for"] == 1 and b["shots_for"] == 1
    assert a["corner_shots"] == 1 and a["corner_goals"] == 1 and a["corners_awarded"] == 1


def test_season_labels():
    assert openplay.season_label("2122") == "2021-22"
    assert openplay.season_label("2526") == "2025-26"


@pytest.mark.skipif(
    not os.environ.get("OPENPLAY_CACHE"), reason="openplay download not present locally"
)
def test_goals_reconcile_with_the_official_match_table():
    cache = Path(os.environ["OPENPLAY_CACHE"])
    table = pd.read_parquet(cache / "matches.parquet")
    for code in openplay.SEASONS:
        events = pd.read_parquet(cache / f"events_esp_{code}.parquet")
        matches = table[(table.comp == "esp") & (table.season == code)]
        for team_id, record in openplay.summarise(events, matches).items():
            t = int(team_id)
            home, away = matches.home_team_id == t, matches.away_team_id == t
            goals_for = (
                matches.loc[home, "home_score"].sum() + matches.loc[away, "away_score"].sum()
            )
            goals_against = (
                matches.loc[home, "away_score"].sum() + matches.loc[away, "home_score"].sum()
            )
            assert (goals_for, goals_against) == (record["goals_for"], record["goals_against"])
