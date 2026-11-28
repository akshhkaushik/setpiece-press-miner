"""Mine real recorded pressing events, keeping proxies, exclusions and lineage explicit."""

import csv
import hashlib
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from spm import config  # noqa: E402
from spm.data.loader import EventIndex, EventLoader  # noqa: E402
from spm.data.provenance import AnalysisRun  # noqa: E402
from spm.pressing.extract import extract_pressures  # noqa: E402
from spm.pressing.features import (  # noqa: E402
    build_up_episodes,
    possession_intervals,
    under_pressure_actions,
)
from spm.pressing.metrics import league_metrics, pattern_tables  # noqa: E402
from spm.pressing.regain import (  # noqa: E402
    counterpress_losses,
    possession_changes,
    post_regain_outcomes,
)
from spm.pressing.triggers import classify_preceding, extract_bursts  # noqa: E402
from spm.setpieces.outcomes import MatchBootstrap  # noqa: E402

LOGGER = logging.getLogger(__name__)


def burst_variations(index, pressures, context, default) -> list[dict]:
    """Vary one definition at a time on the same real events, without outcome tuning."""
    rows = []
    variants = [
        ("minimum_pressures", value, {"minimum": value}) for value in config.BURST_MIN_SENSITIVITY
    ]
    variants += [
        ("gap_seconds", value, {"max_gap": value}) for value in config.BURST_GAP_SENSITIVITY
    ]
    variants += [
        ("span_seconds", value, {"max_span": value}) for value in config.BURST_SPAN_SENSITIVITY
    ]
    for family, parameter, kwargs in variants:
        for burst in extract_bursts(index, pressures, context, **kwargs):
            rows.append(
                {
                    **context.columns(),
                    "team_id": burst["team_id"],
                    "family": family,
                    "parameter": parameter,
                    "first_pressure_event_id": burst["first_pressure_event_id"],
                    "trigger_label": burst["trigger_label"],
                }
            )
    lookup = {row["pressure_event_id"]: row for row in pressures}
    for family, thresholds, argument in [
        ("lookback_seconds", config.TRIGGER_LOOKBACK_SENSITIVITY, "lookback"),
        ("backpass_units", config.BACKPASS_SENSITIVITY, "backpass_units"),
    ]:
        for parameter in thresholds:
            for burst in default:
                first = lookup[burst["first_pressure_event_id"]]
                label = classify_preceding(index, first, **{argument: parameter})["trigger_label"]
                rows.append(
                    {
                        **context.columns(),
                        "team_id": burst["team_id"],
                        "family": family,
                        "parameter": parameter,
                        "first_pressure_event_id": first["pressure_event_id"],
                        "trigger_label": label,
                    }
                )
    return rows


def extract_real_tables(run: AnalysisRun) -> dict[str, pd.DataFrame]:
    """Rebuild all 380 real matches and independently check upstream pressure IDs/flags."""
    upstream = pd.read_csv(config.DERIVED / "stage2/pressures.csv", low_memory=False)
    if (
        upstream.pressure_event_id.duplicated().any()
        or upstream.pressure_event_id.str.startswith("SYNTHETIC").any()
    ):
        raise ValueError("Pressure input is duplicated or synthetic")
    expected = {
        int(mid): part.set_index("pressure_event_id") for mid, part in upstream.groupby("match_id")
    }
    tables = {
        key: []
        for key in (
            "pressures",
            "under_pressure_actions",
            "build_up_episodes",
            "possession_changes",
            "post_regain",
            "counterpress_losses",
            "bursts",
            "burst_variations",
            "exposure_summary",
            "source_validation",
            "clock_anomalies",
        )
    }
    loader = EventLoader(config.RAW, run.database, run.identity)
    path = run.output / "possession_intervals.csv"
    interval_count = 0
    with path.open("w", newline="") as stream:
        writer = None
        for number, mid in enumerate(run.match_ids, 1):
            pid = run.scope("real_pressing_events", match_ids=[mid])
            context = config.MatchContext(config.COMPETITION_ID, config.SEASON_ID, mid, pid)
            events, _ = loader.read_events(mid)
            index = EventIndex(events)
            for i, event in enumerate(events[:-1]):
                following = events[i + 1]
                if event["period"] == following["period"] and index.times[i + 1] < index.times[i]:
                    tables["clock_anomalies"].append(
                        {
                            **context.columns(),
                            "event_id": event["id"],
                            "next_event_id": following["id"],
                            "period": event["period"],
                            "event_seconds": index.times[i],
                            "next_event_seconds": index.times[i + 1],
                            "reason": "BACKWARDS_SOURCE_CLOCK_PAIR_EXCLUDED_NO_TIMESTAMP_REPAIR",
                        }
                    )
            pressures = extract_pressures(index, context)
            if {r["pressure_event_id"] for r in pressures} != set(expected[mid].index):
                raise AssertionError(f"Raw pressure IDs differ from Stage 2: {mid}")
            for row in pressures:
                for window in config.REGAIN_SENSITIVITY_SECONDS:
                    key = f"regain_within_{window:g}s"
                    old, new = expected[mid].loc[row["pressure_event_id"], key], row[key]
                    if not ((pd.isna(old) and pd.isna(new)) or old == new):
                        raise AssertionError(
                            f"Regain definition drift: {mid} {row['pressure_event_id']}"
                        )
            intervals, contexts = possession_intervals(index, context)
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=list(intervals[0]))
                writer.writeheader()
            writer.writerows(intervals)
            interval_count += len(intervals)
            for threshold in config.EXPOSURE_GAP_SENSITIVITY:
                selected = (
                    intervals
                    if threshold == config.MAX_EXPOSURE_GAP_SECONDS
                    else possession_intervals(index, context, max_gap=threshold)[0]
                )
                frame = pd.DataFrame(selected)
                for team in sorted({m["team"]["id"] for m in events}):
                    opponent = run.opponents[(mid, team)]
                    live = frame.loc[frame.possession_team_id.eq(opponent), "assigned_live_seconds"]
                    tables["exposure_summary"].append(
                        {
                            **context.columns(),
                            "team_id": team,
                            "gap_threshold_seconds": threshold,
                            "opponent_live_seconds": float(live.sum()),
                            "unknown_live_seconds": float(frame.unknown_live_seconds.sum()),
                            "interval_count": len(frame),
                            "unknown_intervals": int(frame.assigned_live_seconds.isna().sum()),
                            "exposure_reason": "EVENT_CLOCK_EXCLUDES_PAUSES_LONG_GAPS_REVERSALS",
                        }
                    )
            actions = under_pressure_actions(index, context, run.opponents)
            changes = possession_changes(index, contexts, context)
            bursts = extract_bursts(index, pressures, context)
            tables["pressures"].extend(pressures)
            tables["under_pressure_actions"].extend(actions)
            tables["build_up_episodes"].extend(
                build_up_episodes(index, actions, context, run.opponents)
            )
            tables["possession_changes"].extend(changes)
            tables["post_regain"].extend(post_regain_outcomes(index, changes, context))
            tables["counterpress_losses"].extend(
                counterpress_losses(index, changes, pressures, context)
            )
            tables["bursts"].extend(bursts)
            tables["burst_variations"].extend(burst_variations(index, pressures, context, bursts))
            tables["source_validation"].append(
                {
                    **context.columns(),
                    "raw_event_count": len(events),
                    "raw_pressure_count": len(pressures),
                    "all_pressure_ids_match_stage2": True,
                    "all_regain_window_flags_match_stage2": True,
                    "synthetic_rows": 0,
                }
            )
            if number % 50 == 0:
                LOGGER.info(
                    "Verified and mined real pressing source: %s / %s matches",
                    number,
                    len(run.match_ids),
                )
    run.artifacts["possession_intervals"] = {
        "rows": interval_count,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    result = {key: pd.DataFrame(rows) for key, rows in tables.items()}
    for key, frame in result.items():
        if frame.empty:
            raise ValueError(
                f"No observed rows in {key}; review coverage instead of substituting data"
            )
        run.write_table(key, frame)
    return result


def sensitivity_statistics(tables: dict[str, pd.DataFrame], run: AnalysisRun) -> pd.DataFrame:
    """Intervals for declared threshold changes; repeated windows are not new regains."""
    result = []
    for team in sorted(run.team_names):
        boot = MatchBootstrap(run.team_matches[team])
        pid = run.scope("pressing_sensitivity", team_id=team)
        bursts = tables["burst_variations"].loc[tables["burst_variations"].team_id.eq(team)]
        for (family, parameter), part in bursts.groupby(["family", "parameter"], sort=True):
            for label in (
                "back_pass",
                "bad_touch",
                "throw_in",
                "goal_kick",
                "other_pass",
                "unidentified",
            ):
                result.append(
                    {
                        "team_id": team,
                        "family": family,
                        "parameter": parameter,
                        "measure": label,
                        **boot.ratio(
                            part, part.trigger_label.eq(label).to_numpy(float), np.ones(len(part))
                        ).columns(),
                        "provenance_id": pid,
                    }
                )
        post = tables["post_regain"].loc[tables["post_regain"].team_id.eq(team)]
        for window in config.POST_REGAIN_SENSITIVITY:
            for cutoff in config.HIGH_REGAIN_SENSITIVITY:
                part = post.loc[post.window_seconds.eq(window) & post.x.ge(cutoff)]
                for measure in ("shot_flag", "sequence_xg"):
                    valid = part.loc[part[measure].notna()]
                    result.append(
                        {
                            "team_id": team,
                            "family": "post_regain_window_and_height",
                            "parameter": window,
                            "high_regain_x": cutoff,
                            "measure": measure,
                            **boot.ratio(
                                valid, valid[measure].to_numpy(float), np.ones(len(valid))
                            ).columns(),
                            "unknown_n": int(part[measure].isna().sum()),
                            "provenance_id": pid,
                        }
                    )
        pressure = tables["pressures"].loc[tables["pressures"].team_id.eq(team)]
        counts = pressure.loc[pressure.x.ge(40)].groupby("match_id").size()
        exposure = tables["exposure_summary"].loc[tables["exposure_summary"].team_id.eq(team)]
        for threshold, part in exposure.groupby("gap_threshold_seconds", sort=True):
            numerator = part.match_id.map(counts).fillna(0).to_numpy(float)
            stats = boot.ratio(
                part,
                numerator,
                part.opponent_live_seconds.to_numpy(float) / 60,
                n=int(numerator.sum()),
            ).columns()
            stats["confidence"] = "Low"
            result.append(
                {
                    "team_id": team,
                    "family": "exposure_gap",
                    "parameter": threshold,
                    "measure": "intensity",
                    **stats,
                    "unknown_seconds": part.unknown_live_seconds.sum(),
                    "provenance_id": pid,
                }
            )
    frame = pd.DataFrame(result)
    frame["row_schema_reason"] = "FIELDS_OUTSIDE_NAMED_FAMILY_ARE_STRUCTURALLY_NOT_APPLICABLE"
    return frame


def main() -> None:
    """Complete Stage 4 only after real-source checks, estimates, comparisons and graphics."""
    upstream = config.DERIVED / "stage3/run.json"
    if json.loads(upstream.read_text())["status"] != "COMPLETE":
        raise RuntimeError("Stage 3 must complete before Stage 4")
    names = (
        "REGAIN_WINDOW_SECONDS",
        "REGAIN_SENSITIVITY_SECONDS",
        "MAX_EXPOSURE_GAP_SECONDS",
        "EXPOSURE_GAP_SENSITIVITY",
        "BURST_MIN_PRESSURES",
        "BURST_MIN_SENSITIVITY",
        "BURST_MAX_GAP_SECONDS",
        "BURST_GAP_SENSITIVITY",
        "BURST_MAX_SPAN_SECONDS",
        "BURST_SPAN_SENSITIVITY",
        "TRIGGER_LOOKBACK_SECONDS",
        "TRIGGER_LOOKBACK_SENSITIVITY",
        "BACKPASS_MIN_UNITS",
        "BACKPASS_SENSITIVITY",
        "LONG_PASS_UNITS",
        "LONG_PASS_SENSITIVITY",
        "ESCAPE_PROGRESS_UNITS",
        "ESCAPE_PROGRESS_SENSITIVITY",
        "HIGH_REGAIN_X",
        "HIGH_REGAIN_SENSITIVITY",
        "POST_REGAIN_SECONDS",
        "POST_REGAIN_SENSITIVITY",
        "MIN_PRESS_PATTERN_EVENTS",
        "PRESS_SAMPLE_SENSITIVITY",
        "BOOTSTRAP_REPLICATES",
        "INTERVAL_LEVEL",
        "RANDOM_SEED",
        "EXPLORATORY_FDR",
        "PRESS_GRID_X_BINS",
        "PRESS_GRID_Y_BINS",
    )
    run = AnalysisRun(
        "stage4",
        {name: getattr(config, name) for name in names},
        [upstream, config.DERIVED / "stage2/pressures.csv", config.DERIVED / "stage2/summary.json"],
    )
    with threadpool_limits(limits=1):
        tables = extract_real_tables(run)
        league, contributions = league_metrics(tables, run)
        run.write_table("league_metrics", league)
        run.write_table("metric_match_contributions", contributions)
        for name, frame in pattern_tables(tables, run).items():
            run.write_table(name, frame)
        run.write_table("definition_sensitivity", sensitivity_statistics(tables, run))
    from spm.report.brief import write_stage4_review
    from spm.viz.press_plots import render_stage4

    render_stage4(run)
    write_stage4_review(run)
    run.complete(
        checks={
            "all_real_pressure_ids_and_regain_flags_rebuilt": True,
            "synthetic_analytical_rows": 0,
            "pressure_count": len(tables["pressures"]),
            "under_pressure_action_count": len(tables["under_pressure_actions"]),
            "unique_live_regain_proxies": int(tables["possession_changes"].episode_eligible.sum()),
            "intensity_explicitly_low_confidence_event_clock_proxy": True,
            "unflagged_events_not_assumed_unpressured": True,
            "burst_predecessors_not_claimed_as_causes": True,
        }
    )
    LOGGER.info(
        "Stage 4 complete: %s real pressures, %s observed bursts",
        len(tables["pressures"]),
        len(tables["bursts"]),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
