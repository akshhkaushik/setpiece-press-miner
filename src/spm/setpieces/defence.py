"""Defensive target/outcome summaries; marking style and true touch wins stay unknown."""

import json
import math

import numpy as np
import pandas as pd

from spm.data.provenance import AnalysisRun
from spm.setpieces.outcomes import MatchBootstrap


def defensive_tables(features: pd.DataFrame, run: AnalysisRun) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Summarise conceded deliveries, retaining the difference between actor and winner."""
    data = features.copy()
    data["defending_team_id"] = [
        run.opponents[(int(mid), int(team))]
        for mid, team in zip(data.match_id, data.team_id, strict=True)
    ]
    rows, contacts = [], []
    for team, team_frame in data.groupby("defending_team_id", sort=True):
        team = int(team)
        boot = MatchBootstrap(run.team_matches[team])
        pid = run.scope("defensive_outcomes", team_id=team)
        for (kind, zone), part in team_frame.groupby(["setpiece_type", "target_zone"], sort=True):
            base = {
                "team_id": team,
                "team": run.team_names[team],
                "setpiece_type": kind,
                "target_zone": zone,
                "deliveries": len(part),
                "n_matches_observed": part.match_id.nunique(),
                "missing_outcomes": int((~part.outcome_eligible).sum()),
                "provenance_id": pid,
                "event_ids": json.dumps(part.restart_event_id.tolist()),
                "marking_style": math.nan,
                "marking_style_reason": "NOT_DETERMINABLE_NO_TRACKING_OR_DELIVERY_FRAMES",
            }
            for metric, column in (
                ("shot_rate_against", "shot_flag"),
                ("goal_rate_against", "goal_flag"),
                ("xg_per_restart_against", "sequence_xg"),
            ):
                valid = part.outcome_eligible & part[column].notna()
                denominator = valid.to_numpy(float)
                numerator = np.where(valid, part[column].to_numpy(float), 0.0)
                result = boot.ratio(part, numerator, denominator)
                rows.append({**base, "metric": metric, **result.columns()})
            located = part.first_contact_team_id.notna()
            numerator = (located & part.first_contact_team_id.eq(team)).to_numpy(float)
            result = boot.ratio(part, numerator, located.to_numpy(float))
            contacts.append(
                {
                    **base,
                    **result.columns(),
                    "metric": "DEFENDER_FIRST_RECORDED_BALL_ACTION_SHARE_PROXY",
                    "unknown_contact_events": int((~located).sum()),
                    "true_first_contact_win_rate": math.nan,
                    "true_first_contact_win_rate_reason": "EVENT_ACTION_ORDER_CANNOT_VERIFY"
                    "_PHYSICAL_FIRST_TOUCH_WIN",
                    "confidence": "Low",
                    "proxy_reason": "ACTION_ACTOR_IS_NOT_PROVEN_CONTACT_WINNER",
                }
            )
    return pd.DataFrame(rows), pd.DataFrame(contacts)
