"""Pressure events, linked-player evidence and censored post-pressure regain windows."""

import json
import math

from spm.config import (
    CONTROL_EVENT_TYPES,
    OPEN_PLAY_PERIODS,
    PRESSED_TARGET_EVENT_TYPES,
    REGAIN_SENSITIVITY_SECONDS,
    REGAIN_WINDOW_SECONDS,
    STOPPAGE_EVENT_TYPES,
    MatchContext,
)
from spm.data.loader import EventIndex, event_seconds
from spm.pitch.coords import normalise_location
from spm.setpieces.extract import restart_type


def _controlled(event: dict) -> bool:
    kind = event["type"]["name"]
    if (
        kind not in CONTROL_EVENT_TYPES
        or restart_type(event)
        or (event.get("pass", {}).get("type", {}).get("name") == "Kick Off")
    ):
        return False
    if kind == "Ball Recovery":
        return event.get("ball_recovery", {}).get("recovery_failure") is not True
    if kind == "Interception":
        return event.get("interception", {}).get("outcome", {}).get("name") in {
            "Won",
            "Success In Play",
            "Success",
        }
    if kind == "Dribble":
        return event.get("dribble", {}).get("outcome", {}).get("name") == "Complete"
    return True


def pressed_player(event: dict, index: EventIndex) -> dict:
    """Resolve only unambiguous linked on-ball actors overlapping the pressure.

    A pass starting before pressure could be receiver pressure, so its passer is
    deliberately not guessed as the target. No nearest-player inference is used.
    """
    team_id = event["team"]["id"]
    start = event_seconds(event)
    duration = event.get("duration")
    linked = []
    if isinstance(duration, (int, float)) and duration >= 0:
        for event_id in event.get("related_events", []):
            candidate = index.by_id.get(event_id)
            if (
                not candidate
                or candidate["team"]["id"] == team_id
                or (
                    candidate["period"] != event["period"]
                    or "player" not in candidate
                    or candidate["type"]["name"] not in PRESSED_TARGET_EVENT_TYPES
                )
            ):
                continue
            clock = event_seconds(candidate)
            overlapping = start <= clock <= start + duration
            if candidate["type"]["name"] == "Carry" and candidate.get("duration", -1) >= 0:
                overlapping = overlapping or clock <= start <= clock + candidate["duration"]
            if overlapping:
                linked.append(candidate)
    actors = {candidate["player"]["id"] for candidate in linked}
    if len(actors) != 1:
        reason = "AMBIGUOUS_LINKED_PLAYERS" if actors else "NO_UNAMBIGUOUS_OVERLAPPING_LINK"
        return {
            "pressed_player_id": math.nan,
            "pressed_player": math.nan,
            "pressed_position": math.nan,
            "pressed_player_reason": reason,
            "pressed_position_reason": reason,
            "pressed_linked_event_ids": json.dumps([candidate["id"] for candidate in linked]),
        }
    actor = linked[0]["player"]
    positions = {candidate["position"]["name"] for candidate in linked if "position" in candidate}
    return {
        "pressed_player_id": actor["id"],
        "pressed_player": actor["name"],
        "pressed_position": next(iter(positions)) if len(positions) == 1 else math.nan,
        "pressed_player_reason": "UNAMBIGUOUS_RELATED_EVENT_PROXY",
        "pressed_position_reason": "LINKED_EVENT_POSITION"
        if len(positions) == 1
        else "AMBIGUOUS_POSITION"
        if positions
        else "POSITION_NOT_RECORDED",
        "pressed_linked_event_ids": json.dumps([candidate["id"] for candidate in linked]),
    }


def extract_pressures(
    index: EventIndex,
    context: MatchContext,
    *,
    regain_seconds: float = REGAIN_WINDOW_SECONDS,
    sensitivity_seconds: tuple[float, ...] = REGAIN_SENSITIVITY_SECONDS,
) -> list[dict]:
    """Retain every Pressure; evidence of a controlled new possession is association.

    Stop on dead-ball events and restarts. Missing ownership, backwards clocks,
    and short observation windows remain unknown, not failed regains. Several
    pressures may link to the same regain: they are not independent recoveries.
    """
    windows = tuple(sorted(set((*sensitivity_seconds, regain_seconds))))
    if not windows or any(not math.isfinite(value) or value <= 0 for value in windows):
        raise ValueError("Regain windows must be positive and finite")
    maximum = max(windows)
    rows = []
    for position, event in enumerate(index.events):
        if event["type"]["name"] != "Pressure":
            continue
        period, team_id = event["period"], event["team"]["id"]
        start = index.times[position]
        owner = event.get("possession_team", {}).get("id")
        status = "OBSERVED"
        if period not in OPEN_PLAY_PERIODS:
            status = "NON_OPEN_PLAY_PERIOD"
        elif owner is None or "possession" not in event:
            status = "MISSING_POSSESSION_CONTEXT"
        elif owner == team_id:
            status = "NOT_OPPONENT_POSSESSION"
        regain = None
        delta = math.nan
        horizon = 0.0
        previous = start
        closed_reason = None
        if status == "OBSERVED":
            for next_pos in range(position + 1, len(index.events)):
                candidate = index.events[next_pos]
                if candidate["period"] != period:
                    closed_reason = "PERIOD_END_CENSORED"
                    break
                clock = index.times[next_pos]
                if clock < previous:
                    status = "TIMESTAMP_ORDER_ANOMALY"
                    break
                difference = clock - start
                horizon = min(difference, maximum)
                if difference > maximum:
                    break
                if candidate["type"]["name"] == "Half End":
                    closed_reason = "PERIOD_END_CENSORED"
                    break
                if (
                    candidate["type"]["name"] in STOPPAGE_EVENT_TYPES
                    or restart_type(candidate)
                    or candidate.get("out") is True
                    or candidate["type"]["name"] in {"Own Goal For", "Own Goal Against"}
                    or candidate.get("shot", {}).get("outcome", {}).get("name") == "Goal"
                    or candidate.get("pass", {}).get("type", {}).get("name") == "Kick Off"
                ):
                    closed_reason = "STOPPAGE_BEFORE_REGAIN"
                    break
                candidate_owner = candidate.get("possession_team", {}).get("id")
                if candidate_owner is None or "possession" not in candidate:
                    status = "MISSING_POSSESSION_CONTEXT"
                    break
                if (
                    candidate["team"]["id"] == team_id
                    and candidate_owner == team_id
                    and candidate["possession"] != event["possession"]
                    and _controlled(candidate)
                ):
                    regain, delta = candidate, difference
                    break
                previous = clock
        x, y, location_reason = normalise_location(
            event.get("location"), period=period, event_team_id=team_id
        )
        regain_x, regain_y, regain_location_reason = normalise_location(
            regain.get("location") if regain else None, period=period, event_team_id=team_id
        )
        duration = event.get("duration", math.nan)
        duration_reason = "NOT_RECORDED" if "duration" not in event else "OBSERVED"
        if duration < 0:
            duration, duration_reason = math.nan, "INVALID_NEGATIVE_DURATION"
        row = {
            **context.columns(),
            "pressure_event_id": event["id"],
            "event_index": event["index"],
            "team_id": team_id,
            "team": event["team"]["name"],
            "period": period,
            "timestamp": event["timestamp"],
            "start_seconds": start,
            "player_id": event.get("player", {}).get("id", math.nan),
            "player": event.get("player", {}).get("name", math.nan),
            "player_reason": "OBSERVED" if "player" in event else "NOT_RECORDED",
            "x": x,
            "y": y,
            "location_reason": location_reason,
            "duration": duration,
            "duration_reason": duration_reason,
            "counterpress": event.get("counterpress", math.nan),
            "counterpress_reason": "OBSERVED" if "counterpress" in event else "NOT_RECORDED",
            "opponent_team_id": owner if owner is not None else math.nan,
            "opponent_team_reason": "SOURCE_POSSESSION_TEAM"
            if owner is not None
            else "NOT_RECORDED",
            "possession": event.get("possession", math.nan),
            "possession_reason": "OBSERVED" if "possession" in event else "NOT_RECORDED",
            "regain_window_seconds": regain_seconds,
            "window_status": status,
            "observed_horizon_seconds": horizon,
            "closed_reason": closed_reason or "NOT_CLOSED",
            "regain_event_id": regain["id"] if regain else math.nan,
            "regain_event_reason": "CONTROLLED_NEW_POSSESSION_PROXY"
            if regain
            else "NO_ELIGIBLE_REGAIN",
            "regain_delay_seconds": delta,
            "regain_delay_reason": "OBSERVED_EVENT_CLOCK" if regain else "NO_ELIGIBLE_REGAIN",
            "regain_x": regain_x,
            "regain_y": regain_y,
            "regain_location_reason": regain_location_reason,
            **pressed_player(event, index),
        }
        for window in windows:
            if regain and delta <= window:
                flag, reason = True, "OBSERVED_ASSOCIATION_NOT_CAUSATION"
            elif status != "OBSERVED":
                flag, reason = math.nan, status
            elif closed_reason == "STOPPAGE_BEFORE_REGAIN":
                flag, reason = False, "STOPPAGE_BEFORE_REGAIN"
            elif horizon >= window:
                flag, reason = False, "NO_REGAIN_WITHIN_WINDOW"
            else:
                flag, reason = math.nan, "PERIOD_END_CENSORED"
            label = f"regain_within_{window:g}s"
            row[label], row[f"{label}__reason"] = flag, reason
            if window == regain_seconds:
                row["regain_flag"], row["regain_flag_reason"] = flag, reason
        rows.append(row)
    return rows
