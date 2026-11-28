"""Guard coverage semantics independently of future tactical extraction."""

import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "coverage_report", Path(__file__).resolve().parents[1] / "scripts/coverage_report.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_restarts_are_not_all_play_pattern_events(events):
    events[1]["play_pattern"] = {"id": 2, "name": "From Corner"}
    counts = MODULE.event_counts(events)
    assert counts["corners"] == 1
    assert counts["pressures"] == 1
    assert counts["events"] == 2


def test_direct_free_kick_shot_is_counted(events):
    events[0]["type"] = {"id": 16, "name": "Shot"}
    events[0]["shot"] = {"type": {"id": 62, "name": "Free Kick"}}
    counts = MODULE.event_counts(events)
    assert counts["free_kicks"] == 1
    assert counts["direct_free_kick_shots"] == 1
    assert counts["free_kick_passes"] == 0


def test_write_csv(tmp_path):
    MODULE.write_csv(tmp_path / "result.csv", [{"a": 1, "reason": "OBSERVED"}])
    assert (tmp_path / "result.csv").read_text().splitlines() == ["a,reason", "1,OBSERVED"]
