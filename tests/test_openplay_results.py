"""Checks for the openplay La Liga 2025/26 results added to the history archive."""

import importlib.util
import json
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/openplay_results.py"
spec = importlib.util.spec_from_file_location("openplay_results", SCRIPT)
results = importlib.util.module_from_spec(spec)
spec.loader.exec_module(results)


def frame(rows):
    cols = ["match_id", "date", "home_team", "away_team", "home_score", "away_score"]
    df = pd.DataFrame(rows, columns=cols)
    df["date"] = pd.to_datetime(df["date"])
    df["home_ht_score"] = 0
    df["away_ht_score"] = 0
    return df


@pytest.fixture
def names():
    return results.club_lookup(json.loads(results.REGISTRY.read_text()))


def test_totals_count_wins_draws_and_points(names):
    data = results.dataset(
        frame(
            [
                (1, "2025-08-15", "Barcelona", "Levante", 3, 1),
                (2, "2025-08-22", "Elche", "Barcelona", 1, 1),
            ]
        ),
        names,
    )
    clubs = json.loads(results.REGISTRY.read_text())["clubs"]
    rows, totals = results.season_census(data, clubs)
    barca = totals["217"]
    assert (barca["W"], barca["D"], barca["L"], barca["gf"], barca["ga"]) == (1, 1, 0, 4, 2)
    assert barca["points"] == 4
    assert rows[0]["basis"] == "THIRD_PARTY_SCRAPED_MATCH_TABLE"


def test_missing_score_is_not_replaced_with_zero(names):
    df = frame([(1, "2025-08-15", "Barcelona", "Levante", None, 1)])
    with pytest.raises(ValueError, match="Missing score"):
        results.dataset(df, names)


def test_unknown_club_stops_the_build(names):
    with pytest.raises(ValueError, match="not in the registry"):
        results.dataset(frame([(1, "2025-08-15", "Nowhere FC", "Levante", 1, 1)]), names)


def test_real_oviedo_is_in_the_registry(names):
    assert (
        results.club_lookup(json.loads(results.REGISTRY.read_text()))["realoviedo"]["id"]
        == "of-esp-realoviedo"
    )
