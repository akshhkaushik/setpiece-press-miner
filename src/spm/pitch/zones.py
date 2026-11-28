"""Draft nonoverlapping analytic regions, separate from physical pitch markings."""

import math

from spm.config import PITCH_LENGTH, PITCH_WIDTH, ZONE_REGIONS


def zone_name(x: float, y: float) -> tuple[str, str]:
    """Classify one canonical point; near/far labels assume the take side is top.

    Bounds are closed at the lower edge, open at the upper edge except the outer
    pitch boundary. The six-yard region is its central strip: near/far channels
    partition the remainder. No tactical marking style is implied.
    """
    if not math.isfinite(x) or not math.isfinite(y):
        return "unknown", "MISSING_COORDINATES"
    if not (0 <= x <= PITCH_LENGTH and 0 <= y <= PITCH_WIDTH):
        return "unknown", "OUT_OF_PITCH"
    for name, (x0, x1, y0, y1) in ZONE_REGIONS:
        if (
            x0 <= x
            and (x < x1 or x == x1 == PITCH_LENGTH)
            and y0 <= y
            and (y < y1 or y == y1 == PITCH_WIDTH)
        ):
            return name, "DRAFT_ZONE_SCHEMA"
    third = PITCH_LENGTH / 3
    return (
        "defensive_third"
        if x < third
        else "middle_third"
        if x < 2 * third
        else "other_attacking_area"
    ), "DRAFT_ZONE_SCHEMA"
