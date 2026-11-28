"""Observed pressure bursts and preceding-event associations, never causal triggers."""

import json
import math

from spm.config import (
    BACKPASS_MIN_UNITS,
    BURST_MAX_GAP_SECONDS,
    BURST_MAX_SPAN_SECONDS,
    BURST_MIN_PRESSURES,
    TRIGGER_LOOKBACK_SECONDS,
    MatchContext,
)
from spm.data.loader import EventIndex


def classify_preceding(
    index: EventIndex,
    first: dict,
    *,
    lookback: float = TRIGGER_LOOKBACK_SECONDS,
    backpass_units: float = BACKPASS_MIN_UNITS,
) -> dict:
    """Find the nearest qualifying recorded opposing action before the burst."""
    empty = {
        "preceding_event_id": math.nan,
        "preceding_player_id": math.nan,
        "preceding_player": math.nan,
        "preceding_gap_seconds": math.nan,
        "trigger_label": "unidentified",
        "trigger_reason": "NO_QUALIFYING_RECORDED_OPPONENT_EVENT",
    }
    if first.get("opponent_team_id") == first["team_id"]:
        return {**empty, "trigger_reason": "AMBIGUOUS_SOURCE_POSSESSION_CONTEXT"}
    start = index.positions[first["pressure_event_id"]]
    clock = first["start_seconds"]
    for j in range(start - 1, -1, -1):
        event = index.events[j]
        if event["period"] != first["period"]:
            break
        gap = clock - index.times[j]
        if gap < 0:
            return {**empty, "trigger_reason": "PAST_EVENT_CLOCK_AFTER_BURST_CLOCK"}
        if gap > lookback:
            break
        if event["team"]["id"] == first["team_id"] or event.get("possession") != first.get(
            "possession"
        ):
            continue
        kind = event["type"]["name"]
        if kind not in {"Pass", "Miscontrol"}:
            continue
        if kind == "Miscontrol":
            label, reason = "bad_touch", "RECORDED_MISCONTROL_PRECEDES_BURST"
        else:
            passing = event.get("pass", {})
            mode = passing.get("type", {}).get("name")
            if mode == "Throw-in":
                label, reason = "throw_in", "RECORDED_THROW_IN_PRECEDES_BURST"
            elif mode == "Goal Kick":
                label, reason = "goal_kick", "RECORDED_GOAL_KICK_PRECEDES_BURST"
            elif "location" not in event or "end_location" not in passing:
                label, reason = "unidentified", "PASS_DIRECTION_NOT_RECORDED"
            else:
                backward = event["location"][0] - passing["end_location"][0]
                label = "back_pass" if backward > 0 and backward >= backpass_units else "other_pass"
                reason = (
                    "RECORDED_BACKWARD_PASS_PRECEDES_BURST"
                    if label == "back_pass"
                    else "OTHER_RECORDED_PASS_PRECEDES_BURST"
                )
        return {
            "preceding_event_id": event["id"],
            "preceding_player_id": event.get("player", {}).get("id", math.nan),
            "preceding_player": event.get("player", {}).get("name", math.nan),
            "preceding_gap_seconds": gap,
            "trigger_label": label,
            "trigger_reason": reason,
        }
    return empty


def extract_bursts(
    index: EventIndex,
    pressures: list[dict],
    context: MatchContext,
    *,
    minimum: int = BURST_MIN_PRESSURES,
    max_gap: float = BURST_MAX_GAP_SECONDS,
    max_span: float = BURST_MAX_SPAN_SECONDS,
    lookback: float = TRIGGER_LOOKBACK_SECONDS,
    backpass_units: float = BACKPASS_MIN_UNITS,
) -> list[dict]:
    """Nonoverlapping source-order groups with explicit gaps, span and sample guards."""
    if minimum < 2 or min(max_gap, max_span, lookback) <= 0 or backpass_units < 0:
        raise ValueError("Invalid burst or preceding-event definition")
    groups: dict[tuple, list[dict]] = {}
    for pressure in pressures:
        groups.setdefault(
            (pressure["team_id"], pressure["period"], pressure["possession"]), []
        ).append(pressure)
    rows = []
    for (team, period, possession), group in sorted(groups.items()):
        i = 0
        while i < len(group):
            j = i + 1
            while j < len(group):
                gap = group[j]["start_seconds"] - group[j - 1]["start_seconds"]
                span = group[j]["start_seconds"] - group[i]["start_seconds"]
                if gap < 0 or gap > max_gap or span > max_span:
                    break
                j += 1
            if j - i < minimum:
                i += 1
                continue
            members = group[i:j]
            first = members[0]
            players = sorted(
                {int(e["player_id"]) for e in members if math.isfinite(float(e["player_id"]))}
            )
            rows.append(
                {
                    **context.columns(),
                    "team_id": team,
                    "period": period,
                    "possession": possession,
                    "first_pressure_event_id": first["pressure_event_id"],
                    "pressure_event_ids": json.dumps([e["pressure_event_id"] for e in members]),
                    "pressures": len(members),
                    "start_seconds": first["start_seconds"],
                    "end_seconds": members[-1]["start_seconds"],
                    "first_x": first["x"],
                    "first_y": first["y"],
                    "location_reason": first["location_reason"],
                    "first_player_id": first["player_id"],
                    "first_player": first["player"],
                    "first_player_reason": first["player_reason"],
                    "observed_pressing_player_ids": json.dumps(players),
                    "unknown_player_events": sum(
                        not math.isfinite(float(e["player_id"])) for e in members
                    ),
                    "minimum_pressures": minimum,
                    "gap_seconds": max_gap,
                    "span_seconds": max_span,
                    "lookback_seconds": lookback,
                    "backpass_threshold_units": backpass_units,
                    **classify_preceding(
                        index, first, lookback=lookback, backpass_units=backpass_units
                    ),
                    "interpretation": "PRECEDING_EVENT_ASSOCIATION_NOT_PROVEN_TRIGGER_OR_CAUSE",
                }
            )
            i = j
    return rows
