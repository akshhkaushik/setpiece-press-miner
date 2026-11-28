"""Coordinate invariants and draft zone boundaries, independent of match statistics."""

import math

import pytest

from spm.pitch.coords import canonical_corner, normalise_location, take_side
from spm.pitch.zones import zone_name


@pytest.mark.parametrize("period", [1, 2, 3, 4])
@pytest.mark.parametrize("team", [1, 2])
def test_actor_coordinates_already_ltr_in_every_period(period, team):
    assert normalise_location([120, 0.1], period=period, event_team_id=team)[:2] == (120, 0.1)


def test_opponent_coordinates_rotate_into_fixed_team_view():
    assert normalise_location([8, 15], period=2, event_team_id=2, reference_team_id=1) == (
        112,
        65,
        "ROTATED_OPPONENT_FRAME",
    )


def test_corner_lateral_mirroring_is_separate():
    assert canonical_corner(120, 79.9, "bottom") == pytest.approx(canonical_corner(120, 0.1, "top"))
    assert canonical_corner(100, 40, "central") == (100, 40)
    assert math.isnan(canonical_corner(100, 40, "unknown")[0])
    with pytest.raises(ValueError):
        canonical_corner(0, 0, "invalid")


@pytest.mark.parametrize(
    ("location", "period", "reason"),
    [
        (None, 1, "NOT_RECORDED"),
        ([10], 1, "INVALID_COORDINATES"),
        ([math.nan, 1], 1, "INVALID_COORDINATES"),
        ([True, 1], 1, "INVALID_COORDINATES"),
        ([121, 1], 1, "OUT_OF_PITCH"),
        ([10, -1], 1, "OUT_OF_PITCH"),
        ([120, 0], 5, "NON_OPEN_PLAY_PERIOD"),
    ],
)
def test_missing_invalid_and_shootout_locations(location, period, reason):
    x, y, actual = normalise_location(location, period=period, event_team_id=1)
    assert math.isnan(x) and math.isnan(y) and actual == reason


@pytest.mark.parametrize(
    ("y", "side"), [(0, "top"), (80, "bottom"), (40, "central"), (math.nan, "unknown")]
)
def test_take_side(y, side):
    assert take_side(y) == side


@pytest.mark.parametrize(
    ("x", "y", "name"),
    [
        (120, 0, "short_corner_area"),
        (117, 36, "near_post"),
        (117, 38, "six_yard_box"),
        (117, 42, "far_post"),
        (108, 40, "penalty_spot"),
        (100, 40, "edge_of_box"),
        (110, 55, "back_zone"),
        (30, 20, "defensive_third"),
        (40, 20, "middle_third"),
        (80, 20, "other_attacking_area"),
        (120, 80, "other_attacking_area"),
    ],
)
def test_named_zones_and_closed_pitch_edge(x, y, name):
    assert zone_name(x, y)[0] == name


def test_zone_unknown_is_explicit():
    assert zone_name(math.nan, 10) == ("unknown", "MISSING_COORDINATES")
    assert zone_name(121, 10) == ("unknown", "OUT_OF_PITCH")
