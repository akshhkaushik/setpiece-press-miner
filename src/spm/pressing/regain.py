"""Recorded possession changes, distinct regain proxies and real post-regain events."""

import json
import math

from spm.config import (
    HIGH_REGAIN_X,
    POST_REGAIN_SECONDS,
    POST_REGAIN_SENSITIVITY,
    REGAIN_WINDOW_SECONDS,
    MatchContext,
)
from spm.data.loader import EventIndex
from spm.pitch.coords import normalise_location
from spm.pressing.extract import _controlled
from spm.pressing.features import is_restart, is_stoppage


def noncontiguous_possessions(index: EventIndex) -> set[tuple[int, int]]:
    """Identify source possession IDs reused after another possession intervenes."""
    seen, bad = set(), set()
    previous = None
    for event in index.events:
        if "possession" not in event:
            continue
        key = (event["period"], event["possession"])
        if key != previous and key in seen:
            bad.add(key)
        seen.add(key)
        previous = key
    return bad


def possession_changes(
    index: EventIndex, contexts: list[dict], context: MatchContext
) -> list[dict]:
    """Keep observed owner changes, separating live-regain candidates from restarts."""
    rows = []
    last_key = None
    previous_owner = None
    current = None
    used = set()
    bad = noncontiguous_possessions(index)
    for i, event in enumerate(index.events):
        if "possession" not in event:
            continue
        key = (event["period"], event["possession"])
        owner = event.get("possession_team", {}).get("id")
        if key != last_key:
            before = previous_owner if last_key is not None and last_key[0] == key[0] else None
            current = {
                "before_owner": before,
                "owner": owner,
                "boundary_event_id": event["id"],
                "boundary_seconds": index.times[i],
            }
            previous_owner = owner
            last_key = key
        if key in used or not current or owner is None or event["team"]["id"] != owner:
            continue
        if not (_controlled(event) or is_restart(event)):
            # Only controlled actions or explicit restarts can establish the proxy.
            continue
        used.add(key)
        before = current["before_owner"]
        if before is None or before == owner:
            continue
        x, y, location_reason = normalise_location(
            event.get("location"), period=event["period"], event_team_id=owner
        )
        if key in bad:
            eligible, reason = False, "NONCONTIGUOUS_SOURCE_POSSESSION"
        elif is_restart(event):
            eligible, reason = False, "RECORDED_RESTART_NOT_LIVE_REGAIN"
        elif contexts[i]["live_before"] is not True:
            eligible, reason = False, "PAUSE_OR_UNRESOLVED_PRIOR_LIVE_CONTEXT"
        elif contexts[i]["prior_interval_quality"] not in {"OBSERVED", "PERIOD_START"}:
            eligible, reason = False, "TIMELINE_QUALITY_PREVENTS_REGAIN_ATTRIBUTION"
        else:
            eligible, reason = True, "FIRST_CONTROLLED_NEW_SOURCE_OWNERSHIP_PROXY"
        rows.append(
            {
                **context.columns(),
                "regain_event_id": event["id"],
                "event_index": event["index"],
                "period": event["period"],
                "possession": event["possession"],
                "team_id": owner,
                "lost_team_id": before,
                "boundary_event_id": current["boundary_event_id"],
                "boundary_seconds": current["boundary_seconds"],
                "regain_seconds": index.times[i],
                "x": x,
                "y": y,
                "location_reason": location_reason,
                "episode_eligible": eligible,
                "episode_reason": reason,
                "high_regain": x >= HIGH_REGAIN_X if math.isfinite(x) and eligible else math.nan,
                "high_regain_reason": "ATTACKING_THIRD_CONTROL_PROXY"
                if eligible and math.isfinite(x)
                else "INELIGIBLE_OR_MISSING_LOCATION",
            }
        )
    return rows


def post_regain_outcomes(
    index: EventIndex, changes: list[dict], context: MatchContext
) -> list[dict]:
    """Bound post-regain observations by period, possession and declared time windows."""
    positions = {event["id"]: i for i, event in enumerate(index.events)}
    rows = []
    for change in changes:
        if not change["episode_eligible"]:
            continue
        start = positions[change["regain_event_id"]]
        anchor = index.events[start]
        for window in POST_REGAIN_SENSITIVITY:
            chain = []
            complete = True
            reason = "DEFINED_WINDOW_OR_SOURCE_POSSESSION_END"
            previous = index.times[start]
            for j in range(start, len(index.events)):
                event = index.events[j]
                clock = index.times[j]
                if event["period"] != anchor["period"] or event.get("possession") != anchor.get(
                    "possession"
                ):
                    break
                if clock < previous:
                    complete, reason = False, "TIMESTAMP_ORDER_ANOMALY"
                    break
                if clock - index.times[start] > window:
                    break
                chain.append(event)
                previous = clock
                if is_stoppage(event):
                    break
            shots = [
                e
                for e in chain
                if e["type"]["name"] == "Shot" and e["team"]["id"] == change["team_id"]
            ]
            missing_xg = any("statsbomb_xg" not in e.get("shot", {}) for e in shots)
            if not complete:
                xg, xg_reason = math.nan, "INCOMPLETE_POST_REGAIN_WINDOW"
            elif missing_xg:
                xg, xg_reason = math.nan, "MISSING_RECORDED_SHOT_XG"
            elif not shots:
                xg, xg_reason = 0.0, "STRUCTURAL_ZERO_NO_SHOT_OBSERVED"
            else:
                xg, xg_reason = (
                    sum(e["shot"]["statsbomb_xg"] for e in shots),
                    "SUM_OF_RECORDED_SOURCE_XG",
                )
            rows.append(
                {
                    **change,
                    "window_seconds": window,
                    "post_sequence_complete": complete,
                    "post_sequence_reason": reason,
                    "shot_count": len(shots),
                    "shot_flag": True if shots else False if complete else math.nan,
                    "shot_flag_reason": "OBSERVED_BOUNDED_CHAIN" if shots or complete else reason,
                    "sequence_xg": xg,
                    "xg_reason": xg_reason,
                    "shot_event_ids": json.dumps([e["id"] for e in shots]),
                    "sequence_event_ids": json.dumps([e["id"] for e in chain]),
                    "default_window": window == POST_REGAIN_SECONDS,
                }
            )
    return rows


def counterpress_losses(
    index: EventIndex, changes: list[dict], pressures: list[dict], context: MatchContext
) -> list[dict]:
    """Associate actual counterpress flags with loss episodes; retain absent flags."""
    eligible = [row for row in changes if row["episode_eligible"]]
    by_possession = {(row["period"], row["possession"]): row for row in eligible}
    pending: dict[tuple[int, int, int], list[dict]] = {}
    for row in pressures:
        if row["counterpress"] is True:
            pending.setdefault((row["period"], int(row["possession"]), row["team_id"]), []).append(
                row
            )
    rows = []
    for key, events in sorted(pending.items()):
        loss = by_possession.get((key[0], key[1]))
        pressing_team = events[0]["team_id"]
        matching = [e for e in events if loss and e["team_id"] == loss["lost_team_id"]]
        if not loss or not matching:
            rows.append(
                {
                    **context.columns(),
                    "team_id": pressing_team,
                    "period": key[0],
                    "opponent_possession": key[1],
                    "counterpress_event_ids": json.dumps([e["pressure_event_id"] for e in events]),
                    "loss_proxy_event_id": math.nan,
                    "loss_seconds": math.nan,
                    "loss_link_reason": "NO_UNAMBIGUOUS_LIVE_LOSS_PROXY",
                    "regain_event_id": math.nan,
                    "regain_within_5s": math.nan,
                    "regain_reason": "LOSS_CONTEXT_UNKNOWN",
                    "linked_loss": False,
                    "annotated_counterpress_events": len(events),
                }
            )
            continue
        after = [
            e
            for e in matching
            if 0 <= e["start_seconds"] - loss["regain_seconds"] <= REGAIN_WINDOW_SECONDS
        ]
        if not after:
            flag, reason, regain = math.nan, "ANNOTATION_TIMING_NOT_CONFIRMED_WITH_LOSS_PROXY", None
        else:
            regain = next(
                (
                    row
                    for row in changes
                    if row["team_id"] == loss["lost_team_id"]
                    and row["period"] == loss["period"]
                    and row["event_index"] > loss["event_index"]
                ),
                None,
            )
            end = index.period_ends[loss["period"]] - loss["regain_seconds"]
            if regain and regain["regain_seconds"] < loss["regain_seconds"]:
                flag, reason = math.nan, "BACKWARDS_LOSS_RETURN_CLOCK"
            elif regain and not regain["episode_eligible"]:
                flag, reason = math.nan, "RETURN_CONTEXT_NOT_AN_ELIGIBLE_LIVE_REGAIN"
            elif (
                regain
                and regain["regain_seconds"] - loss["regain_seconds"] <= REGAIN_WINDOW_SECONDS
            ):
                flag, reason = True, "OBSERVED_REGAIN_WITHIN_LOSS_WINDOW_NOT_CAUSAL"
            elif end >= REGAIN_WINDOW_SECONDS:
                flag, reason = False, "NO_CONTROLLED_REGAIN_IN_LOSS_WINDOW"
            else:
                flag, reason = math.nan, "PERIOD_END_CENSORED"
        rows.append(
            {
                **context.columns(),
                "team_id": loss["lost_team_id"],
                "period": key[0],
                "opponent_possession": key[1],
                "counterpress_event_ids": json.dumps([e["pressure_event_id"] for e in matching]),
                "loss_proxy_event_id": loss["regain_event_id"],
                "loss_seconds": loss["regain_seconds"],
                "loss_link_reason": "CONTROLLED_OPPONENT_OWNERSHIP_PROXY",
                "regain_event_id": regain["regain_event_id"] if regain else math.nan,
                "regain_within_5s": flag,
                "regain_reason": reason,
                "linked_loss": True,
                "annotated_counterpress_events": len(matching),
            }
        )
    return rows
