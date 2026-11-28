"""Pressing tests use actual pinned source events; never generate football records."""

import importlib.util
import json
import math
import os

import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from spm import config
from spm.data.loader import EventIndex, EventLoader
from spm.data.provenance import AnalysisRun, code_identity
from spm.pressing.extract import extract_pressures
from spm.pressing.features import (
    build_up_episodes,
    completion,
    field_zone,
    is_restart,
    possession_intervals,
    under_pressure_actions,
)
from spm.pressing.metrics import aggregate_metric, league_metrics, pattern_tables
from spm.pressing.regain import counterpress_losses, possession_changes, post_regain_outcomes
from spm.pressing.triggers import classify_preceding, extract_bursts


@pytest.fixture(scope="module", params=[3825660, 3825573, 3825905])
def real_match(request):
    if not (config.RAW / "manifest.json").exists():
        pytest.skip("Real source cache unavailable; no replacement data generated")
    mid = request.param
    events, _ = EventLoader(config.RAW, config.DERIVED / "provenance.sqlite").read_events(mid)
    upstream = pd.read_csv(
        config.DERIVED / "stage2/pressures.csv", usecols=["match_id", "provenance_id"]
    )
    pid = upstream.loc[upstream.match_id.eq(mid), "provenance_id"].iloc[0]
    context = config.MatchContext(config.COMPETITION_ID, config.SEASON_ID, mid, pid)
    teams = sorted({e["team"]["id"] for e in events})
    opponents = {(mid, team): next(other for other in teams if other != team) for team in teams}
    return EventIndex(events), context, opponents


def test_real_exposure_is_disjoint_and_never_repairs_source_clocks(real_match):
    index, context, _ = real_match
    original = [e["timestamp"] for e in index.events]
    rows, contexts = possession_intervals(index, context)
    assert len(contexts) == len(index.events)
    for row in rows:
        assert row["start_event_id"] in index.by_id and row["end_event_id"] in index.by_id
        assert row["interval_seconds"] > 0 and row["unknown_live_seconds"] >= 0
        if math.isfinite(row["assigned_live_seconds"]):
            assert 0 <= row["assigned_live_seconds"] <= row["interval_seconds"]
        else:
            assert row["exposure_reason"] not in {
                "EVENT_ESTIMATED_LIVE_SOURCE_POSSESSION",
                "DOCUMENTED_PAUSE_NO_LIVE_EXPOSURE",
            }
    for period in index.period_ends:
        part = [r for r in rows if r["period"] == period]
        measured = sum(
            r["assigned_live_seconds"] for r in part if math.isfinite(r["assigned_live_seconds"])
        )
        unknown = sum(r["unknown_live_seconds"] for r in part)
        assert measured + unknown <= index.period_ends[period] + 1e-6
    assert original == [e["timestamp"] for e in index.events]
    with pytest.raises(ValueError):
        possession_intervals(index, context, max_gap=0)


def test_real_pressure_flags_sparse_completion_and_actions_preserved(real_match):
    index, context, opponents = real_match
    rows = under_pressure_actions(index, context, opponents)
    for row in rows:
        event = index.by_id[row["event_id"]]
        assert event.get("under_pressure") is True
        assert row["analysis_team_id"] == opponents[(context.match_id, event["team"]["id"])]
        if event["type"]["name"] == "Pass":
            if "outcome" not in event["pass"]:
                assert row["pass_completed"] is True
                assert math.isnan(row["raw_pass_outcome"])
                assert row["completion_reason"].startswith("SCHEMA_DEFINED")
            if math.isfinite(row["delivery_length"]):
                start = event["location"]
                end = event["pass"]["end_location"]
                assert math.isclose(
                    row["delivery_length"], math.hypot(end[0] - start[0], end[1] - start[1])
                )
        else:
            assert math.isnan(row["pass_completed"]) and row["completion_reason"] == "NOT_A_PASS"
    for event in index.events:
        if event["type"]["name"] == "Pass" and event["pass"].get("outcome", {}).get("name") in {
            "Incomplete",
            "Out",
            "Injury Clearance",
            "Pass Offside",
        }:
            assert completion(event)[0] is False
    assert field_zone(math.nan, 0)[1] == "MISSING_COORDINATES"
    assert field_zone(-1, 0)[1] == "OUT_OF_PITCH"
    assert field_zone(120, 80)[0] == "attacking_bottom"


def test_real_regains_are_distinct_and_shots_are_actual_bounded_events(real_match):
    index, context, opponents = real_match
    _, contexts = possession_intervals(index, context)
    changes = possession_changes(index, contexts, context)
    assert len({(r["period"], r["possession"]) for r in changes}) == len(changes)
    assert len({r["regain_event_id"] for r in changes}) == len(changes)
    for row in changes:
        event = index.by_id[row["regain_event_id"]]
        assert row["team_id"] == event["team"]["id"] == event["possession_team"]["id"]
        if row["episode_eligible"]:
            assert not is_restart(event)
    post = post_regain_outcomes(index, changes, context)
    for row in post:
        chain = [index.by_id[eid] for eid in json.loads(row["sequence_event_ids"])]
        assert all(
            e["period"] == row["period"] and e["possession"] == row["possession"] for e in chain
        )
        assert all(
            0
            <= index.times[index.positions[e["id"]]] - row["regain_seconds"]
            <= row["window_seconds"]
            for e in chain
        )
        shots = [index.by_id[eid] for eid in json.loads(row["shot_event_ids"])]
        assert len(shots) == row["shot_count"]
        assert all(e["type"]["name"] == "Shot" and e["team"]["id"] == row["team_id"] for e in shots)
        if row["xg_reason"] == "STRUCTURAL_ZERO_NO_SHOT_OBSERVED":
            assert row["sequence_xg"] == 0 and not shots
        elif row["xg_reason"] == "SUM_OF_RECORDED_SOURCE_XG":
            assert math.isclose(row["sequence_xg"], sum(e["shot"]["statsbomb_xg"] for e in shots))
    actions = under_pressure_actions(index, context, opponents)
    episodes = build_up_episodes(index, actions, context, opponents)
    for row in episodes:
        assert set(json.loads(row["flagged_action_event_ids"])) <= set(index.by_id)


def test_real_counterpress_and_bursts_preserve_annotation_ids_and_windows(real_match):
    index, context, _ = real_match
    pressures = extract_pressures(index, context)
    _, contexts = possession_intervals(index, context)
    changes = possession_changes(index, contexts, context)
    losses = counterpress_losses(index, changes, pressures, context)
    annotated = {
        e["id"]
        for e in index.events
        if e["type"]["name"] == "Pressure" and e.get("counterpress") is True
    }
    assert {eid for row in losses for eid in json.loads(row["counterpress_event_ids"])} == annotated
    used = set()
    for row in extract_bursts(index, pressures, context):
        ids = json.loads(row["pressure_event_ids"])
        assert len(ids) >= 3 and not used.intersection(ids)
        used.update(ids)
        clocks = [index.times[index.positions[eid]] for eid in ids]
        assert clocks[-1] - clocks[0] <= 5 and all(
            0 <= b - a <= 2 for a, b in zip(clocks, clocks[1:], strict=False)
        )
        assert row["first_pressure_event_id"] == ids[0]
        if isinstance(row["preceding_event_id"], str):
            assert row["preceding_event_id"] in index.by_id
            assert 0 <= row["preceding_gap_seconds"] <= 5
    with pytest.raises(ValueError):
        extract_bursts(index, pressures, context, minimum=1)
    if pressures:
        assert classify_preceding(index, pressures[0])["trigger_reason"]


def test_aggregate_counts_zero_qualifying_events_without_filling_unknown_measurements(real_match):
    index, context, _ = real_match
    p = pd.DataFrame(extract_pressures(index, context))
    skeleton = p[["match_id", "team_id"]].drop_duplicates()
    subset = p.loc[p.team_id.eq(p.team_id.iloc[0])]
    result = aggregate_metric(subset, subset.regain_flag, team_column="team_id", skeleton=skeleton)
    assert result.support_n.sum() == subset.regain_flag.notna().sum()
    assert result.unknown_n.sum() == subset.regain_flag.isna().sum()
    assert result.numerator.sum() == subset.regain_flag.eq(True).sum()
    assert np.isfinite(result.denominator).all()


@pytest.mark.integration
def test_real_cached_metric_rebuild_and_minimum_guards():
    if code_identity()["code_dirty"]:
        pytest.skip("Clean code required for an honestly attributed validation run")
    folder = config.DERIVED / "stage4"
    if (
        not (folder / "run.json").exists()
        or json.loads((folder / "run.json").read_text())["status"] != "COMPLETE"
    ):
        pytest.skip("Completed real cache required; no synthetic replacements")
    names = (
        "pressures",
        "under_pressure_actions",
        "possession_changes",
        "bursts",
        "post_regain",
        "counterpress_losses",
        "build_up_episodes",
        "exposure_summary",
    )
    paths = [folder / f"{name}.csv" for name in names]
    run = AnalysisRun(
        "real_validation_stage4", {"purpose": "recompute actual cached statistics"}, paths
    )
    tables = {
        name: pd.read_csv(path, low_memory=False) for name, path in zip(names, paths, strict=True)
    }
    with threadpool_limits(limits=1):
        actual, contributions = league_metrics(tables, run)
        patterns = pattern_tables(tables, run)
    saved = pd.read_csv(folder / "league_metrics.csv")
    keys = ["team_id", "metric"]
    a, b = actual.sort_values(keys), saved.sort_values(keys)
    assert list(zip(a.team_id, a.metric, strict=True)) == list(
        zip(b.team_id, b.metric, strict=True)
    )
    for column in (
        "estimate",
        "ci_low",
        "ci_high",
        "baseline",
        "difference",
        "difference_low",
        "difference_high",
    ):
        assert np.allclose(a[column], b[column], equal_nan=True)
    # Independent direct sums on actual source-observation columns.
    team = config.FOCUS_TEAM_ID
    p = tables["pressures"].loc[tables["pressures"].team_id.eq(team)]
    focus = actual.loc[actual.team_id.eq(team)].set_index("metric")
    assert math.isclose(focus.loc["press_height", "estimate"], p.x.mean())
    assert math.isclose(
        focus.loc["pressure_regain_5s", "estimate"],
        p.regain_flag.eq(True).sum() / p.regain_flag.notna().sum(),
    )
    small = actual.loc[
        actual.metric.str.startswith("burst_preceded_by_")
        & actual.nonzero_n.lt(config.MIN_PRESS_PATTERN_EVENTS)
    ]
    assert small.confidence.eq("Low").all()
    assert actual.loc[actual.metric.eq("intensity_outside_own_third"), "confidence"].eq("Low").all()
    selected = actual.loc[actual.unusual_exploratory]
    assert selected.bootstrap_q.le(0.1).all() and selected.confidence.eq("Medium").all()
    assert selected.nominal_interval_excludes_zero.all()
    assert contributions.groupby("metric").size().eq(760).all()
    assert patterns["escape_routes"].loc[patterns["escape_routes"].meets_minimum, "n"].ge(20).all()
    run.write_table("actual_recomputed_metrics", actual)
    run.complete(checks={"real_cached_metric_point_estimates_and_intervals_reproduced": True})


@pytest.mark.integration
def test_full_real_analysis_pipeline_when_requested():
    if os.getenv("SPM_REBUILD_REAL_ANALYSIS") != "1":
        pytest.skip("Full 380-match rebuild is opt-in; no synthetic fallback")
    for stage in (3, 4):
        path = config.ROOT / f"scripts/stage{stage}_mine.py"
        spec = importlib.util.spec_from_file_location(f"real_stage{stage}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.main()
        metadata = json.loads((config.DERIVED / f"stage{stage}/run.json").read_text())
        assert metadata["status"] == "COMPLETE" and metadata["synthetic_analytical_rows"] == 0
        assert len(metadata["match_ids"]) == 380 and not metadata["code_dirty"]
        if stage == 3:
            stats = pd.read_csv(config.DERIVED / "stage3/routine_statistics.csv")
            unstable = (
                stats.geometry_min_ari.lt(config.METHOD_AGREEMENT_THRESHOLD)
                | stats.geometry_min_ari.isna()
            )
            assert stats.loc[unstable, "confidence"].eq("Low").all()
