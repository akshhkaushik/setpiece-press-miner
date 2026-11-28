"""Real-event pressing features and an explicitly approximate possession clock."""

import math

import numpy as np

from spm.config import (
    ESCAPE_PROGRESS_SENSITIVITY,
    ESCAPE_PROGRESS_UNITS,
    LONG_PASS_SENSITIVITY,
    LONG_PASS_UNITS,
    MAX_EXPOSURE_GAP_SECONDS,
    PITCH_LENGTH,
    PITCH_WIDTH,
    MatchContext,
)
from spm.data.loader import EventIndex, event_seconds
from spm.pitch.coords import normalise_location
from spm.pressing.extract import _controlled

ON_BALL_TYPES = frozenset(
    {
        "Pass",
        "Carry",
        "Shot",
        "Dribble",
        "Miscontrol",
        "Dispossessed",
        "Ball Receipt*",
        "Ball Receipt",
        "Ball Recovery",
        "Interception",
    }
)


def is_restart(event: dict) -> bool:
    """Recognise observed restart actions, including penalties and kickoffs."""
    kind = event["type"]["name"]
    if kind == "Pass":
        return event.get("pass", {}).get("type", {}).get("name") in {
            "Corner",
            "Free Kick",
            "Goal Kick",
            "Throw-in",
            "Kick Off",
        }
    return kind == "Shot" and event.get("shot", {}).get("type", {}).get("name") in {
        "Corner",
        "Free Kick",
        "Penalty",
        "Kick Off",
    }


def is_stoppage(event: dict) -> bool:
    """Use recorded stoppage evidence; preserve the schema's explicit advantage flag."""
    kind = event["type"]["name"]
    if kind in {"Foul Won", "Foul Committed"}:
        body = event.get("foul_won" if kind == "Foul Won" else "foul_committed", {})
        return body.get("advantage") is not True
    return (
        kind
        in {
            "Half End",
            "Offside",
            "Injury Stoppage",
            "Referee Ball-Drop",
            "Own Goal For",
            "Own Goal Against",
        }
        or event.get("out") is True
        or event.get("pass", {}).get("outcome", {}).get("name")
        in {"Out", "Injury Clearance", "Pass Offside"}
        or event.get("shot", {}).get("outcome", {}).get("name") == "Goal"
    )


def field_zone(x: float, y: float) -> tuple[str, str]:
    """A noninterpolated 3×3 grid in the current actor's attack direction."""
    if not math.isfinite(x) or not math.isfinite(y):
        return "unknown", "MISSING_COORDINATES"
    if not 0 <= x <= PITCH_LENGTH or not 0 <= y <= PITCH_WIDTH:
        return "unknown", "OUT_OF_PITCH"
    third = min(int(x / (PITCH_LENGTH / 3)), 2)
    channel = min(int(y / (PITCH_WIDTH / 3)), 2)
    return ("defensive", "middle", "attacking")[third] + "_" + ("top", "centre", "bottom")[
        channel
    ], "ACTOR_FRAME_3_BY_3_GRID"


def possession_intervals(
    index: EventIndex, context: MatchContext, *, max_gap: float = MAX_EXPOSURE_GAP_SECONDS
) -> tuple[list[dict], list[dict]]:
    """Estimate disjoint live-ball source-possession intervals without capping gaps.

    This is an event-clock estimate, not tracking-derived possession time. Long
    unobserved live gaps and clock reversals are quarantined, never interpolated.
    Known stoppage time is excluded. Missing flight duration leaves uncertainty.
    """
    if not math.isfinite(max_gap) or max_gap <= 0:
        raise ValueError("max_gap must be positive")
    rows, contexts = [], []
    live: bool | None = False
    last_period = None
    accounted_end = 0.0
    prior_quality = "PERIOD_START"
    for i, event in enumerate(index.events):
        period, clock = event["period"], index.times[i]
        if period != last_period:
            live, accounted_end, prior_quality = False, clock, "PERIOD_START"
            last_period = period
        contexts.append({"live_before": live, "prior_interval_quality": prior_quality})
        if is_restart(event):
            live = True
        elif _controlled(event) and not is_stoppage(event):
            live = True  # This action establishes current play, not an earlier unseen restart.
        stop = is_stoppage(event)
        if i + 1 >= len(index.events) or index.events[i + 1]["period"] != period:
            if stop:
                live = False
            continue
        next_clock = index.times[i + 1]
        difference = next_clock - clock
        if difference < 0:
            # Quarantine the offending pair; do not rewrite the valid earlier clock.
            live, prior_quality = None, "BACKWARDS_SOURCE_CLOCK"
            continue
        if difference == 0:
            if stop:
                live = False
            continue
        uncovered = max(0.0, next_clock - max(clock, accounted_end))
        owner = event.get("possession_team", {}).get("id")
        assigned, uncertain, reason = math.nan, uncovered, "UNRESOLVED_LIVE_CONTEXT"
        if clock < accounted_end:
            reason = "OVERLAP_AFTER_CLOCK_REVERSAL_EXCLUDED"
        elif live is False:
            assigned, uncertain, reason = 0.0, 0.0, "DOCUMENTED_PAUSE_NO_LIVE_EXPOSURE"
        elif owner is None:
            reason = "MISSING_SOURCE_POSSESSION_OWNER"
        elif (
            difference > max_gap
            and not (
                isinstance(event.get("duration"), (int, float))
                and math.isfinite(event["duration"])
                and event["duration"] >= difference
            )
            and live is not False
        ):
            reason, live = "LONG_UNOBSERVED_LIVE_GAP_EXCLUDED", None
        elif live is True:
            if stop and (event.get("out") is True or event["type"]["name"] == "Shot"):
                duration = event.get("duration")
                if isinstance(duration, (int, float)) and duration >= 0:
                    assigned, uncertain, reason = (
                        min(duration, difference),
                        0.0,
                        "OBSERVED_FLIGHT_PREFIX_BEFORE_STOPPAGE",
                    )
                else:
                    reason = "STOPPING_FLIGHT_DURATION_NOT_RECORDED_OR_INVALID"
            elif stop:
                assigned, uncertain, reason = 0.0, 0.0, "CODED_STOPPAGE_AT_EVENT_CLOCK"
            else:
                assigned, uncertain, reason = (
                    difference,
                    0.0,
                    "EVENT_ESTIMATED_LIVE_SOURCE_POSSESSION",
                )
        if stop:
            live = False
        accounted_end = max(accounted_end, next_clock)
        prior_quality = "OBSERVED" if uncertain == 0 else reason
        rows.append(
            {
                **context.columns(),
                "start_event_id": event["id"],
                "end_event_id": index.events[i + 1]["id"],
                "period": period,
                "possession": event.get("possession", math.nan),
                "possession_reason": "SOURCE_RECORDED" if "possession" in event else "NOT_RECORDED",
                "possession_team_id": owner if owner is not None else math.nan,
                "owner_reason": "SOURCE_RECORDED" if owner is not None else "NOT_RECORDED",
                "start_seconds": clock,
                "end_seconds": next_clock,
                "interval_seconds": difference,
                "assigned_live_seconds": assigned,
                "unknown_live_seconds": uncertain,
                "exposure_reason": reason,
                "gap_threshold_seconds": max_gap,
            }
        )
    return rows, contexts


def completion(event: dict) -> tuple[float | bool, str]:
    """Decode the explicit StatsBomb sparse-outcome contract, not a statistical fill.

    Specification v1.1 page 28 states passes missing outcome are completed passes.
    The raw absence remains absent; this separate derived status records why.
    """
    if event["type"]["name"] != "Pass":
        return math.nan, "NOT_A_PASS"
    passing = event.get("pass", {})
    if "outcome" not in passing:
        return True, "SCHEMA_DEFINED_COMPLETION_ABSENT_OUTCOME_SPEC_V1_1_P28"
    value = passing["outcome"].get("name")
    if value in {"Incomplete", "Out", "Injury Clearance", "Pass Offside"}:
        return False, "RECORDED_NONCOMPLETION_OUTCOME"
    return math.nan, "SOURCE_OUTCOME_UNKNOWN_OR_UNRECOGNISED"


def under_pressure_actions(index: EventIndex, context: MatchContext, opponents: dict) -> list[dict]:
    """Keep actual flagged on-ball actions; unflagged events are not made unpressured."""
    rows = []
    for event in index.events:
        if event.get("under_pressure") is not True or event["type"]["name"] not in ON_BALL_TYPES:
            continue
        team = event["team"]["id"]
        x, y, location_reason = normalise_location(
            event.get("location"), period=event["period"], event_team_id=team
        )
        zone, zone_reason = field_zone(x, y)
        is_pass = event["type"]["name"] == "Pass"
        passing = event.get("pass", {})
        ex, ey, end_reason = normalise_location(
            passing.get("end_location"), period=event["period"], event_team_id=team
        )
        completed, completion_reason = completion(event)
        raw_length = passing.get("length", math.nan)
        length = (
            math.hypot(ex - x, ey - y)
            if all(math.isfinite(v) for v in (x, y, ex, ey))
            else math.nan
        )
        progress = ex - x if math.isfinite(ex) and math.isfinite(x) else math.nan
        owner = event.get("possession_team", {}).get("id")
        long_flag = length >= LONG_PASS_UNITS if math.isfinite(length) else math.nan
        escape = (
            bool(completed and progress >= ESCAPE_PROGRESS_UNITS)
            if not pd_missing(completed) and math.isfinite(progress)
            else math.nan
        )
        row = {
            **context.columns(),
            "event_id": event["id"],
            "event_index": event["index"],
            "actor_team_id": team,
            "analysis_team_id": opponents[(context.match_id, team)],
            "event_type": event["type"]["name"],
            "period": event["period"],
            "start_seconds": event_seconds(event),
            "possession": event.get("possession", math.nan),
            "possession_reason": "SOURCE_RECORDED" if "possession" in event else "NOT_RECORDED",
            "source_owner_id": owner if owner is not None else math.nan,
            "owner_reason": "SOURCE_RECORDED" if owner is not None else "NOT_RECORDED",
            "ownership_context_valid": owner == team,
            "ownership_context_reason": "ACTOR_IS_SOURCE_OWNER"
            if owner == team
            else "AMBIGUOUS_SOURCE_OWNER",
            "x": x,
            "y": y,
            "location_reason": location_reason,
            "start_zone": zone,
            "zone_reason": zone_reason,
            "in_build_up_zone": x <= PITCH_LENGTH / 3 if math.isfinite(x) else math.nan,
            "build_up_reason": "ACTOR_OWN_THIRD" if math.isfinite(x) else "MISSING_LOCATION",
            "pass_completed": completed,
            "completion_reason": completion_reason,
            "raw_pass_outcome": passing.get("outcome", {}).get("name", math.nan),
            "raw_pass_outcome_reason": "NOT_A_PASS"
            if not is_pass
            else "SOURCE_ABSENT_SCHEMA_SUCCESS"
            if "outcome" not in passing
            else "RECORDED",
            "end_x": ex,
            "end_y": ey,
            "end_location_reason": end_reason if is_pass else "NOT_A_PASS",
            "raw_pass_length": raw_length,
            "raw_pass_length_reason": "RECORDED"
            if "length" in passing
            else "NOT_RECORDED_OR_NOT_A_PASS",
            "delivery_length": length,
            "length_reason": "DERIVED_OBSERVED_ENDPOINTS"
            if math.isfinite(length)
            else "MISSING_ENDPOINT_OR_NOT_A_PASS",
            "progress_units": progress,
            "progress_reason": "RECORDED_X_DIFFERENCE"
            if math.isfinite(progress)
            else "MISSING_GEOMETRY_OR_NOT_A_PASS",
            "height": passing.get("height", {}).get("name", math.nan),
            "height_reason": "RECORDED" if "height" in passing else "NOT_RECORDED_OR_NOT_A_PASS",
            "raw_pass_type": passing.get("type", {}).get("name", math.nan),
            "raw_pass_type_reason": "RECORDED"
            if "type" in passing
            else "SOURCE_ABSENT_OR_NOT_A_PASS",
            "pass_mode": passing.get("type", {}).get("name", "ordinary_untyped_pass")
            if is_pass
            else "NOT_A_PASS",
            "long_ball": long_flag,
            "long_ball_reason": "OBSERVED_LENGTH_THRESHOLD"
            if math.isfinite(length)
            else "NOT_ESTIMABLE",
            "escape_proxy": escape,
            "escape_proxy_reason": "PROGRESSIVE_PRESSURE_FLAGGED_COMPLETION_NOT_PROVEN_LINE_BREAK"
            if not pd_missing(escape)
            else "UNKNOWN_COMPLETION_OR_GEOMETRY",
        }
        for threshold in LONG_PASS_SENSITIVITY:
            row[f"long_at_{threshold:g}"] = (
                length >= threshold if math.isfinite(length) else math.nan
            )
        for threshold in ESCAPE_PROGRESS_SENSITIVITY:
            row[f"escape_at_{threshold:g}"] = (
                bool(completed and progress >= threshold)
                if not pd_missing(completed) and math.isfinite(progress)
                else math.nan
            )
        rows.append(row)
    return rows


def pd_missing(value: float | bool) -> bool:
    """Test nullable scalar flags without treating recorded False as missing."""
    return isinstance(value, (float, np.floating)) and math.isnan(value)


def event_clock(event: dict) -> float:
    """Read period time using the shared source parser."""
    from spm.data.loader import event_seconds

    return event_seconds(event)


def build_up_episodes(
    index: EventIndex, actions: list[dict], context: MatchContext, opponents: dict
) -> list[dict]:
    """Observe source-possession outcomes for flagged build-up episodes, not causal turnovers."""
    groups: dict[tuple[int, int], list[int]] = {}
    order: list[tuple[int, int]] = []
    noncontiguous = set()
    last_key = None
    for i, event in enumerate(index.events):
        if "possession" not in event:
            continue
        key = (event["period"], event["possession"])
        if key != last_key and key in groups:
            noncontiguous.add(key)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(i)
        last_key = key
    selected: dict[tuple[int, int, int], list[str]] = {}
    for action in actions:
        if action["in_build_up_zone"] is True and action["ownership_context_valid"]:
            selected.setdefault(
                (action["period"], int(action["possession"]), action["actor_team_id"]), []
            ).append(action["event_id"])
    rows = []
    positions = {key: i for i, key in enumerate(order)}
    for (period, possession, team), event_ids in sorted(selected.items()):
        key = (period, possession)
        indices = groups[key]
        events = [index.events[i] for i in indices]
        next_key = order[positions[key] + 1] if positions[key] + 1 < len(order) else None
        next_event = (
            index.events[groups[next_key][0]] if next_key and next_key[0] == period else None
        )
        shot = any(e["type"]["name"] == "Shot" and e["team"]["id"] == team for e in events)
        owner = next_event.get("possession_team", {}).get("id") if next_event else None
        clocks = [index.times[i] for i in indices]
        if key in noncontiguous:
            flag, reason = math.nan, "NONCONTIGUOUS_SOURCE_POSSESSION"
        elif any(b < a for a, b in zip(clocks, clocks[1:], strict=False)):
            flag, reason = math.nan, "TIMESTAMP_ORDER_ANOMALY"
        elif shot:
            flag, reason = False, "POSSESSION_REACHED_RECORDED_SHOT_NOT_PRE_SHOT_LOSS"
        elif owner is None:
            flag, reason = math.nan, "NEXT_POSSESSION_UNOBSERVED_OR_PERIOD_CENSORED"
        else:
            flag, reason = (
                owner != team,
                "SOURCE_POSSESSION_LOSS_BEFORE_SHOT_INCLUDES_DEAD_BALL_CHANGES",
            )
        rows.append(
            {
                **context.columns(),
                "period": period,
                "possession": possession,
                "actor_team_id": team,
                "analysis_team_id": opponents[(context.match_id, team)],
                "flagged_action_event_ids": json_ids(event_ids),
                "first_event_id": events[0]["id"],
                "last_event_id": events[-1]["id"],
                "next_possession_event_id": next_event["id"] if next_event else math.nan,
                "next_event_reason": "RECORDED" if next_event else "PERIOD_CENSORED",
                "reached_shot": shot,
                "loss_before_shot": flag,
                "loss_reason": reason,
            }
        )
    return rows


def json_ids(values: list[str]) -> str:
    """Serialize observed event IDs without inventing replacement identifiers."""
    import json

    return json.dumps(values)
