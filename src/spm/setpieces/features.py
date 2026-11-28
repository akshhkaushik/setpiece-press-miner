"""Delivery features from real event coordinates; no imputation or outcome leakage."""

import math

import numpy as np
import pandas as pd

from spm.config import (
    PENALTY_AREA_X,
    PENALTY_AREA_Y,
    PITCH_LENGTH,
    PITCH_WIDTH,
    RESTART_ORIGIN_TOLERANCE_UNITS,
    SHORT_DELIVERY_SENSITIVITY,
    SHORT_DELIVERY_UNITS,
    SIX_YARD_X,
    SIX_YARD_Y,
)
from spm.pitch.coords import canonical_corner
from spm.pitch.zones import zone_name
from spm.setpieces.outcomes import attach_outcomes

NUMERIC_CLUSTER_FEATURES = (
    "canonical_start_x",
    "canonical_start_y",
    "canonical_end_x",
    "canonical_end_y",
    "delivery_length",
)
CATEGORICAL_CLUSTER_FEATURES = (
    "start_zone",
    "target_zone",
    "model_height",
    "delivery_type",
    "restart_action",
)
EXCLUDED_CLUSTER_FEATURES = {
    "first_contact_zone": "POST_DELIVERY_RESPONSE_PROXY_NOT_ROUTINE_INTENT",
    "shot_flag": "OUTCOME_LEAKAGE",
    "goal_flag": "OUTCOME_LEAKAGE",
    "sequence_xg": "OUTCOME_LEAKAGE",
    "attackers_in_box": "NOT_OBSERVED_AT_DELIVERY",
    "visible_teammates_in_box_at_anchor": "PARTIAL_SNAPSHOT_AND_SPARSE_COVERAGE",
    "short_delivery": "DUPLICATES_CONTINUOUS_LENGTH_AND_ARBITRARY_THRESHOLD",
}


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Retain every restart, including those ineligible for numerical clustering."""
    result = attach_outcomes(frame)
    result["delivery_length"] = np.hypot(
        result.end_x - result.start_x, result.end_y - result.start_y
    )
    result["delivery_length_reason"] = np.where(
        result.delivery_length.notna(),
        "DERIVED_FROM_RECORDED_ENDPOINTS_STATSBOMB_UNITS",
        "MISSING_OR_OUT_OF_PITCH_ENDPOINT",
    )
    start_zones, end_zones, contact_zones = [], [], []
    for row in result.itertuples():
        start_zones.append(zone_name(row.canonical_start_x, row.canonical_start_y)[0])
        end_zones.append(zone_name(row.canonical_end_x, row.canonical_end_y)[0])
        x, y = row.first_contact_x, row.first_contact_y
        if row.setpiece_type == "Corner":
            x, y = canonical_corner(x, y, row.side)
        contact_zones.append(zone_name(x, y)[0])
    result["start_zone"], result["target_zone"], result["first_contact_zone"] = (
        start_zones,
        end_zones,
        contact_zones,
    )
    result["zone_reference_reason"] = np.where(
        result.setpiece_type.eq("Corner"),
        "TAKE_SIDE_CANONICAL_TOP",
        "FIXED_ACTOR_GRID_NEAR_FAR_NAMES_ARE_UPPER_LOWER",
    )
    result["first_contact_zone_reason"] = np.where(
        result.first_contact_zone.eq("unknown"),
        "NO_LOCATED_CONTACT_PROXY",
        "LOCATED_BALL_ACTION_PROXY_NOT_VERIFIED_FIRST_TOUCH",
    )
    result["restart_action"] = np.where(
        result.height_reason.eq("NOT_A_PASS"), "direct_shot", "pass"
    )
    result["model_height"] = result.height.astype(object)
    result.loc[result.height.isna(), "model_height"] = "__HEIGHT_UNRECORDED__"
    result.loc[result.height_reason.eq("NOT_A_PASS"), "model_height"] = "__NOT_A_PASS__"
    result["model_height_reason"] = np.where(
        result.height.notna(),
        "RECORDED_HEIGHT_CATEGORY",
        "EXPLICIT_STRUCTURAL_OR_MISSING_CATEGORY_NOT_NUMERIC_IMPUTATION",
    )
    result["attackers_in_box"] = np.nan
    result["attackers_in_box_reason"] = "NO_FULL_DELIVERY_FRAME_NO_360_IN_SELECTED_SEASON"
    result["visible_teammates_in_box_at_anchor"] = np.nan
    result["visible_teammates_reason"] = "NO_SNAPSHOT_AT_RESTART"
    result["short_delivery"] = result.delivery_length.le(SHORT_DELIVERY_UNITS).astype(object)
    result.loc[result.delivery_length.isna(), "short_delivery"] = np.nan
    result["short_delivery_reason"] = np.where(
        result.delivery_length.notna(), "DERIVED_THRESHOLD_IN_STATSBOMB_UNITS", "MISSING_LENGTH"
    )
    for distance in SHORT_DELIVERY_SENSITIVITY:
        column = f"short_at_{distance:g}_units"
        result[column] = result.delivery_length.le(distance).astype(object)
        result.loc[result.delivery_length.isna(), column] = np.nan
    core = np.isfinite(result[list(NUMERIC_CLUSTER_FEATURES)]).all(axis=1)
    result["origin_distance_to_legal_area"] = np.nan
    corner = result.setpiece_type.eq("Corner")
    throwing = result.setpiece_type.eq("Throw-in")
    goal_kick = result.setpiece_type.eq("Goal Kick")
    result.loc[corner, "origin_distance_to_legal_area"] = np.hypot(
        result.loc[corner, "canonical_start_x"] - PITCH_LENGTH,
        result.loc[corner, "canonical_start_y"],
    )
    result.loc[throwing, "origin_distance_to_legal_area"] = np.minimum(
        result.loc[throwing, "start_y"], PITCH_WIDTH - result.loc[throwing, "start_y"]
    )
    dx = np.maximum(0, result.loc[goal_kick, "start_x"] - (PITCH_LENGTH - SIX_YARD_X))
    dy = np.maximum(
        np.maximum(SIX_YARD_Y[0] - result.loc[goal_kick, "start_y"], 0),
        result.loc[goal_kick, "start_y"] - SIX_YARD_Y[1],
    )
    result.loc[goal_kick, "origin_distance_to_legal_area"] = np.hypot(dx, dy)
    result["origin_distance_reason"] = np.where(
        result.setpiece_type.eq("Free Kick"),
        "NO_FIXED_ORIGIN_AREA_FOR_FREE_KICKS",
        "DISTANCE_FROM_RECORDED_ORIGIN_NO_CORRECTION",
    )
    result["origin_eligible"] = result.setpiece_type.eq(
        "Free Kick"
    ) | result.origin_distance_to_legal_area.le(RESTART_ORIGIN_TOLERANCE_UNITS)
    result["origin_eligibility_reason"] = np.where(
        result.origin_eligible,
        "WITHIN_DECLARED_ORIGIN_TOLERANCE_OR_UNCONSTRAINED_FREE_KICK",
        "ATYPICAL_RECORDED_RESTART_ORIGIN_RETAINED_NOT_CORRECTED",
    )
    result.loc[~result.origin_eligible, "outcome_eligible"] = False
    result.loc[~result.origin_eligible, "outcome_eligibility_reason"] = (
        "ATYPICAL_SOURCE_RESTART_ANCHOR"
    )
    result["cluster_eligible"] = core & result.origin_eligible
    result["cluster_eligibility_reason"] = np.where(
        result.cluster_eligible,
        "OBSERVED_CORE_DELIVERY_FEATURES",
        np.where(
            ~core,
            "MISSING_CORE_COORDINATE_OR_LENGTH_NO_IMPUTATION",
            "ATYPICAL_SOURCE_RESTART_ANCHOR",
        ),
    )
    return result


def snapshot_count(anchor: dict) -> tuple[float, str]:
    """Count only visible teammates in an anchor shot frame, never total attackers."""
    snapshot = anchor.get("shot", {}).get("freeze_frame")
    if snapshot is None:
        return math.nan, "NO_SNAPSHOT_AT_RESTART"
    if any(
        not isinstance(player, dict)
        or not isinstance(player.get("teammate"), bool)
        or not isinstance(player.get("location"), list)
        or len(player["location"]) < 2
        for player in snapshot
    ):
        return math.nan, "INCOMPLETE_SNAPSHOT_SCHEMA"
    count = sum(
        player["teammate"]
        and PENALTY_AREA_X <= player["location"][0] <= PITCH_LENGTH
        and PENALTY_AREA_Y[0] <= player["location"][1] <= PENALTY_AREA_Y[1]
        for player in snapshot
    )
    return float(count), "VISIBLE_TEAMMATES_EXCLUDING_SHOOTER_NOT_TOTAL_ATTACKERS"
