"""Transparent restart chains, with observed-event proxies rather than tracking claims."""

import json
import math

from spm.config import (
    CONTACT_EVENT_TYPES,
    OPEN_PLAY_PERIODS,
    RESTART_TYPES,
    SETPIECE_WINDOW_SECONDS,
    MatchContext,
)
from spm.data.loader import EventIndex, event_seconds
from spm.pitch.coords import canonical_corner, normalise_location, take_side


def restart_type(event: dict) -> str | None:
    """Identify actual restart passes and directly taken free-kick shots."""
    kind = event["type"]["name"]
    if kind == "Pass":
        value = event.get("pass", {}).get("type", {}).get("name")
        return value if value in RESTART_TYPES else None
    if kind == "Shot" and event.get("shot", {}).get("type", {}).get("name") == "Free Kick":
        return "Free Kick"
    return None


def delivery_type(event: dict) -> tuple[str, str]:
    """Use recorded curve/technique evidence; foot and straight endpoints cannot prove curve."""
    passing = event.get("pass", {})
    technique = passing.get("technique", {}).get("name")
    labels = {"Inswinging": "inswinger", "Outswinging": "outswinger", "Straight": "straight"}
    evidence = {label for raw, label in labels.items() if technique == raw}
    for key, label in (
        ("inswinging", "inswinger"),
        ("outswinging", "outswinger"),
        ("straight", "straight"),
    ):
        if passing.get(key) is True:
            evidence.add(label)
    if len(evidence) > 1:
        return "unknown", "CONFLICTING_CURVE_ANNOTATION"
    return (
        (next(iter(evidence)), "SOURCE_CURVE_ANNOTATION")
        if evidence
        else ("unknown", "CURVE_NOT_RECORDED_FOOT_ALONE_INSUFFICIENT")
    )


def _contact(event: dict) -> bool:
    kind = event["type"]["name"]
    if kind not in CONTACT_EVENT_TYPES or "player" not in event:
        return False
    if kind in {"Ball Receipt", "Ball Receipt*"}:
        return event.get("ball_receipt", {}).get("outcome", {}).get("name") != "Incomplete"
    if kind == "Ball Recovery" and event.get("ball_recovery", {}).get("recovery_failure") is True:
        return False
    return True


def extract_setpieces(
    index: EventIndex,
    context: MatchContext,
    *,
    window_seconds: float = SETPIECE_WINDOW_SECONDS,
) -> list[dict]:
    """Extract an inclusive time window bounded by possession and period.

    Source order is retained. A backwards clock or missing possession truncates
    the chain explicitly. An observed next ball-action is only a contact proxy.
    """
    if not math.isfinite(window_seconds) or window_seconds <= 0:
        raise ValueError("window_seconds must be positive and finite")
    rows = []
    for position, event in enumerate(index.events):
        restart = restart_type(event)
        if restart is None or event["period"] not in OPEN_PLAY_PERIODS:
            continue
        team_id, period = event["team"]["id"], event["period"]
        start_time, possession = index.times[position], event.get("possession")
        chain = [event]
        end_reason = "END_OF_AVAILABLE_PERIOD"
        incomplete = False
        if possession is None:
            end_reason, incomplete = "MISSING_POSSESSION", True
        else:
            previous_time = start_time
            for next_pos in range(position + 1, len(index.events)):
                candidate = index.events[next_pos]
                clock = index.times[next_pos]
                if candidate["period"] != period:
                    end_reason = "PERIOD_BOUNDARY"
                    break
                if clock < previous_time:
                    end_reason, incomplete = "TIMESTAMP_ORDER_ANOMALY", True
                    break
                if clock - start_time > window_seconds:
                    end_reason = "TIME_LIMIT"
                    break
                if candidate.get("possession") is None:
                    end_reason, incomplete = "MISSING_POSSESSION", True
                    break
                if candidate["possession"] != possession:
                    end_reason = "POSSESSION_END"
                    break
                if restart_type(candidate):
                    end_reason, incomplete = "NEW_RESTART_WITHIN_POSSESSION", True
                    break
                chain.append(candidate)
                previous_time = clock
                if candidate["type"]["name"] == "Half End":
                    end_reason = "PERIOD_END"
                    break
        x, y, location_reason = normalise_location(
            event.get("location"), period=period, event_team_id=team_id
        )
        side = take_side(y)
        endpoint = event.get("pass", {}).get("end_location")
        if event["type"]["name"] == "Shot":
            endpoint = event.get("shot", {}).get("end_location")
        end_x, end_y, endpoint_reason = normalise_location(
            endpoint, period=period, event_team_id=team_id
        )
        can_x, can_y = canonical_corner(x, y, side) if restart == "Corner" else (x, y)
        target_x, target_y = (
            canonical_corner(end_x, end_y, side) if restart == "Corner" else (end_x, end_y)
        )
        contact = next((candidate for candidate in chain[1:] if _contact(candidate)), None)
        contact_x, contact_y, contact_location_reason = normalise_location(
            contact.get("location") if contact else None,
            period=period,
            event_team_id=contact["team"]["id"] if contact else team_id,
            reference_team_id=team_id,
        )
        shots = [
            candidate
            for candidate in chain
            if candidate["type"]["name"] == "Shot" and candidate["team"]["id"] == team_id
        ]
        goal = any(
            (
                candidate["team"]["id"] == team_id
                and (
                    candidate.get("shot", {}).get("outcome", {}).get("name") == "Goal"
                    or candidate["type"]["name"] == "Own Goal For"
                )
            )
            or (
                candidate["team"]["id"] != team_id
                and candidate["type"]["name"] == "Own Goal Against"
            )
            for candidate in chain
        )
        shot_xg = shots[0].get("shot", {}).get("statsbomb_xg", math.nan) if shots else math.nan
        delivery, delivery_reason = delivery_type(event)
        passing = event.get("pass", {})
        player = event.get("player", {})
        first = chain[1] if len(chain) > 1 else None
        row = {
            **context.columns(),
            "restart_event_id": event["id"],
            "event_index": event["index"],
            "team_id": team_id,
            "team": event["team"]["name"],
            "period": period,
            "timestamp": event["timestamp"],
            "start_seconds": start_time,
            "setpiece_type": restart,
            "taker_id": player.get("id", math.nan),
            "taker": player.get("name", math.nan),
            "taker_reason": "OBSERVED" if player else "NOT_RECORDED",
            "side": side,
            "delivery_type": delivery,
            "delivery_type_reason": delivery_reason,
            "body_part": passing.get("body_part", {}).get("name", math.nan),
            "body_part_reason": "OBSERVED" if "body_part" in passing else "NOT_RECORDED",
            "start_x": x,
            "start_y": y,
            "location_reason": location_reason,
            "end_x": end_x,
            "end_y": end_y,
            "end_location_reason": endpoint_reason,
            "canonical_start_x": can_x,
            "canonical_start_y": can_y,
            "canonical_end_x": target_x,
            "canonical_end_y": target_y,
            "height": passing.get("height", {}).get("name", math.nan),
            "height_reason": "OBSERVED"
            if "height" in passing
            else "NOT_A_PASS"
            if event["type"]["name"] != "Pass"
            else "NOT_RECORDED",
            "possession": possession if possession is not None else math.nan,
            "possession_reason": "OBSERVED" if possession is not None else "NOT_RECORDED",
            "window_seconds": window_seconds,
            "end_reason": end_reason,
            "sequence_complete": not incomplete,
            "sequence_event_ids": json.dumps([candidate["id"] for candidate in chain]),
            "sequence_event_count": len(chain),
            "last_observed_seconds": event_seconds(chain[-1]),
            "first_subsequent_event_id": first["id"] if first else math.nan,
            "first_subsequent_event_reason": "OBSERVED" if first else "NO_SUBSEQUENT_EVENT",
            "first_contact_event_id": contact["id"] if contact else math.nan,
            "first_contact_team_id": contact["team"]["id"] if contact else math.nan,
            "first_contact_type": contact["type"]["name"] if contact else math.nan,
            "first_contact_reason": "BALL_ACTION_PROXY_NOT_VERIFIED_TOUCH"
            if contact
            else "NO_CONTACT_EVENT_IN_SEQUENCE",
            "first_contact_x": contact_x,
            "first_contact_y": contact_y,
            "first_contact_location_reason": contact_location_reason,
            "shot_event_ids": json.dumps([shot["id"] for shot in shots]),
            "shot_xg_values": json.dumps(
                [
                    {
                        "event_id": shot["id"],
                        "xg": shot.get("shot", {}).get("statsbomb_xg"),
                        "reason": "OBSERVED"
                        if "statsbomb_xg" in shot.get("shot", {})
                        else "NOT_RECORDED",
                    }
                    for shot in shots
                ]
            ),
            "shot_count": len(shots),
            "shot_flag": True if shots else math.nan if incomplete else False,
            "shot_flag_reason": "OBSERVED" if shots or not incomplete else end_reason,
            "shot_xg": shot_xg,
            "shot_xg_reason": "NO_SHOT_IN_SEQUENCE"
            if not shots
            else "OBSERVED"
            if "statsbomb_xg" in shots[0].get("shot", {})
            else "NOT_RECORDED",
            "goal_flag": True if goal else math.nan if incomplete else False,
            "goal_flag_reason": "OBSERVED" if goal or not incomplete else end_reason,
        }
        rows.append(row)
    return rows
