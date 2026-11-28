"""Actor-relative StatsBomb coordinates; do not flip them again at half-time."""

import math
from collections.abc import Sequence

from spm.config import MIDFIELD_Y, OPEN_PLAY_PERIODS, PITCH_LENGTH, PITCH_WIDTH


def normalise_location(
    location: Sequence[float] | None,
    *,
    period: int,
    event_team_id: int,
    reference_team_id: int | None = None,
) -> tuple[float, float, str]:
    """Express a source event in a reference team's left-to-right frame.

    StatsBomb events are already oriented for the event's actor in all halves,
    including extra time. Only an opponent event in a fixed team/sequence view
    needs a 180-degree rotation. Missing/out-of-range inputs are never clamped.
    """
    if period not in OPEN_PLAY_PERIODS:
        return math.nan, math.nan, "NON_OPEN_PLAY_PERIOD"
    if location is None:
        return math.nan, math.nan, "NOT_RECORDED"
    if len(location) < 2 or any(
        not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v)
        for v in location[:2]
    ):
        return math.nan, math.nan, "INVALID_COORDINATES"
    x, y = float(location[0]), float(location[1])
    if not (0 <= x <= PITCH_LENGTH and 0 <= y <= PITCH_WIDTH):
        return math.nan, math.nan, "OUT_OF_PITCH"
    if reference_team_id is not None and reference_team_id != event_team_id:
        return PITCH_LENGTH - x, PITCH_WIDTH - y, "ROTATED_OPPONENT_FRAME"
    return x, y, "ACTOR_FRAME_ALREADY_LTR"


def take_side(y: float) -> str:
    """Return top/bottom/central in the actor's attack frame, not stadium side."""
    if not math.isfinite(y):
        return "unknown"
    return "top" if y < MIDFIELD_Y else "bottom" if y > MIDFIELD_Y else "central"


def canonical_corner(x: float, y: float, side: str) -> tuple[float, float]:
    """Mirror bottom-side corner views to top; this is separate from direction."""
    if side not in {"top", "bottom", "central", "unknown"}:
        raise ValueError("Invalid take side")
    if side == "unknown":
        return math.nan, math.nan
    return x, PITCH_WIDTH - y if side == "bottom" else y
