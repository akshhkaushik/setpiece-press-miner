"""Draw source-coordinate markings without an additional pitch-library dependency."""

from matplotlib.axes import Axes
from matplotlib.patches import Arc, Circle, Rectangle

from spm.config import (
    GOAL_Y,
    MIDFIELD_X,
    MIDFIELD_Y,
    PENALTY_AREA_X,
    PENALTY_AREA_Y,
    PENALTY_SPOT_X,
    PITCH_CIRCLE_RADIUS,
    PITCH_LENGTH,
    PITCH_WIDTH,
    SIX_YARD_X,
    SIX_YARD_Y,
)
from spm.viz.theme import INK


def draw_pitch(ax: Axes) -> None:
    """Draw 120×80 markings; y increases downwards as in StatsBomb's diagram."""
    style = {"fill": False, "edgecolor": INK, "linewidth": 1.5, "zorder": 3}
    ax.add_patch(Rectangle((0, 0), PITCH_LENGTH, PITCH_WIDTH, **style))
    ax.plot([MIDFIELD_X, MIDFIELD_X], [0, PITCH_WIDTH], color=INK, lw=1.5)
    ax.add_patch(Circle((MIDFIELD_X, MIDFIELD_Y), PITCH_CIRCLE_RADIUS, **style))
    for right in (False, True):
        for depth, limits in (
            (PITCH_LENGTH - PENALTY_AREA_X, PENALTY_AREA_Y),
            (PITCH_LENGTH - SIX_YARD_X, SIX_YARD_Y),
        ):
            ax.add_patch(
                Rectangle(
                    (PITCH_LENGTH - depth if right else 0, limits[0]),
                    depth,
                    limits[1] - limits[0],
                    **style,
                )
            )
        spot = PENALTY_SPOT_X if right else PITCH_LENGTH - PENALTY_SPOT_X
        ax.plot(spot, MIDFIELD_Y, "o", color=INK, ms=3, zorder=4)
        ax.add_patch(
            Arc(
                (spot, MIDFIELD_Y),
                2 * PITCH_CIRCLE_RADIUS,
                2 * PITCH_CIRCLE_RADIUS,
                theta1=126.87 if right else -53.13,
                theta2=233.13 if right else 53.13,
                color=INK,
                lw=1.5,
                zorder=3,
            )
        )
        ax.plot([PITCH_LENGTH if right else 0] * 2, list(GOAL_Y), color=INK, lw=4, zorder=4)
    ax.set_aspect("equal")
    ax.set_ylim(PITCH_WIDTH + 2, -2)
    ax.set_xlim(-2, PITCH_LENGTH + 2)
    ax.set_axis_off()
