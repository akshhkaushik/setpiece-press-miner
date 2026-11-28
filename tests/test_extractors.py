"""Boundary and missingness cases use labelled SYNTHETIC fixture factories."""

import math

import pytest
from fixtures.stage2 import CONTEXT, corner_chain, event, pressure_chain

from spm.data.loader import EventIndex
from spm.pressing.extract import extract_pressures, pressed_player
from spm.setpieces.extract import delivery_type, extract_setpieces, restart_type


@pytest.mark.parametrize(
    ("kind", "fields", "expected"),
    [
        ("Ball Recovery", {"ball_recovery": {"recovery_failure": True}}, False),
        ("Interception", {"interception": {"outcome": {"name": "Won"}}}, True),
        ("Interception", {"interception": {"outcome": {"name": "Lost"}}}, False),
        ("Dribble", {"dribble": {"outcome": {"name": "Complete"}}}, True),
        ("Dribble", {"dribble": {"outcome": {"name": "Incomplete"}}}, False),
        ("Duel", {}, False),
    ],
)
def test_control_evidence_matters(kind, fields, expected):
    source = pressure_chain().events
    source[2] = event(3, 3, kind, possession=2, **fields)
    assert extract_pressures(EventIndex(source), CONTEXT)[0]["regain_flag"] is expected


def test_failed_recovery_is_not_asserted_as_first_contact():
    source = corner_chain().events
    source[2] = event(3, 1, "Ball Recovery", ball_recovery={"recovery_failure": True})
    assert (
        extract_setpieces(EventIndex(source), CONTEXT)[0]["first_contact_event_id"] == "SYNTHETIC-4"
    )


def test_default_corner_chain_and_contact_proxy():
    row = extract_setpieces(corner_chain(), CONTEXT)[0]
    assert row["setpiece_type"] == "Corner" and row["side"] == "bottom"
    assert row["canonical_start_y"] == 0 and row["canonical_end_y"] == 36
    assert row["first_subsequent_event_id"] == "SYNTHETIC-2"
    assert row["first_contact_event_id"] == "SYNTHETIC-3"
    assert row["first_contact_reason"] == "BALL_ACTION_PROXY_NOT_VERIFIED_TOUCH"
    assert row["shot_count"] == 1 and row["shot_xg"] == 0.2 and row["goal_flag"] is False
    assert row["end_reason"] == "TIME_LIMIT" and row["sequence_complete"] is True
    assert row["provenance_id"] == "SYNTHETIC_TEST_ONLY"


def test_window_sensitivity_and_possession_end():
    row = extract_setpieces(corner_chain(), CONTEXT, window_seconds=20)[0]
    assert row["shot_count"] == 2 and row["goal_flag"] is True
    assert row["end_reason"] == "POSSESSION_END" and row["sequence_event_count"] == 6
    assert (
        extract_setpieces(corner_chain(), CONTEXT, window_seconds=10)[0]["sequence_event_count"]
        == 5
    )


@pytest.mark.parametrize("window", [0, -1, math.nan, math.inf])
def test_invalid_setpiece_window(window):
    with pytest.raises(ValueError):
        extract_setpieces(corner_chain(), CONTEXT, window_seconds=window)


@pytest.mark.parametrize(
    "passing",
    [
        {"technique": {"name": "Inswinging"}},
        {"inswinging": True},
    ],
)
def test_recorded_curve(passing):
    assert delivery_type({"pass": passing}) == ("inswinger", "SOURCE_CURVE_ANNOTATION")


def test_unknown_curve_and_conflicting_labels():
    assert delivery_type({"pass": {"body_part": {"name": "Right Foot"}}})[0] == "unknown"
    assert delivery_type({"pass": {"inswinging": True, "outswinging": True}})[1] == (
        "CONFLICTING_CURVE_ANNOTATION"
    )


@pytest.mark.parametrize("kind", ["Corner", "Free Kick", "Throw-in", "Goal Kick"])
def test_all_restart_types(kind):
    source = event(1, 0, "Pass", **{"pass": {"type": {"id": 1, "name": kind}}})
    row = extract_setpieces(EventIndex([source]), CONTEXT)[0]
    assert restart_type(source) == kind and row["setpiece_type"] == kind
    assert row["shot_xg_reason"] == "NO_SHOT_IN_SEQUENCE"
    assert (
        math.isnan(row["end_x"]) and row["first_contact_reason"] == "NO_CONTACT_EVENT_IN_SEQUENCE"
    )


def test_direct_free_kick_shot_is_anchor_and_outcome():
    source = event(
        1,
        0,
        "Shot",
        shot={
            "type": {"name": "Free Kick"},
            "end_location": [120, 40, 1],
            "outcome": {"name": "Goal"},
        },
    )
    row = extract_setpieces(EventIndex([source]), CONTEXT)[0]
    assert row["shot_flag"] is True and row["goal_flag"] is True
    assert row["height_reason"] == "NOT_A_PASS" and row["shot_xg_reason"] == "NOT_RECORDED"


def test_contact_in_opponent_frame_rotates_and_incomplete_receipt_is_skipped():
    source = corner_chain().events
    source[2]["ball_receipt"] = {"outcome": {"name": "Incomplete"}}
    source[3] = event(4, 3, "Clearance", team=2, location=[8, 12])
    row = extract_setpieces(EventIndex(source), CONTEXT)[0]
    assert row["first_contact_event_id"] == "SYNTHETIC-4"
    assert (row["first_contact_x"], row["first_contact_y"]) == (112, 68)


@pytest.mark.parametrize("case", ["missing_anchor", "missing_next", "backwards", "new_restart"])
def test_incomplete_chain_is_flagged(case):
    source = corner_chain().events[:3]
    if case == "missing_anchor":
        del source[0]["possession"]
    elif case == "missing_next":
        del source[1]["possession"]
    elif case == "backwards":
        source[0]["timestamp"] = "00:00:02.000"
    else:
        source[1] = event(2, 1, "Pass", **{"pass": {"type": {"name": "Throw-in"}}})
    row = extract_setpieces(EventIndex(source), CONTEXT)[0]
    assert row["sequence_complete"] is False and math.isnan(row["shot_flag"])


def test_period_boundaries_and_shootout_exclusion():
    source = corner_chain().events[:2]
    source[1]["period"] = 2
    assert extract_setpieces(EventIndex(source), CONTEXT)[0]["end_reason"] == "PERIOD_BOUNDARY"
    source[0]["period"] = 5
    assert extract_setpieces(EventIndex(source), CONTEXT) == []
    source[0]["period"] = 1
    source[1] = event(2, 1, "Half End")
    assert extract_setpieces(EventIndex(source), CONTEXT)[0]["end_reason"] == "PERIOD_END"


def test_pressure_windows_and_target_position():
    row = extract_pressures(pressure_chain(4), CONTEXT)[0]
    assert row["regain_within_3s"] is False and row["regain_within_5s"] is True
    assert row["regain_within_8s"] is True and row["regain_flag"] is True
    assert row["pressed_player_id"] == 22 and row["pressed_position"] == "SYNTHETIC Position"
    assert row["regain_event_id"] == "SYNTHETIC-3" and row["regain_delay_seconds"] == 4
    assert row["counterpress"] is True


@pytest.mark.parametrize("boundary", [3, 5, 8])
def test_inclusive_regain_boundaries(boundary):
    row = extract_pressures(pressure_chain(boundary), CONTEXT)[0]
    assert row[f"regain_within_{boundary}s"] is True


@pytest.mark.parametrize("window", [0, -1, math.inf, math.nan])
def test_invalid_pressure_windows(window):
    with pytest.raises(ValueError):
        extract_pressures(pressure_chain(), CONTEXT, regain_seconds=window)


def test_no_regain_then_full_observed_window_is_false():
    source = pressure_chain().events
    source[2] = event(3, 6, "Pass", team=2, owner=2)
    source[3] = event(4, 12, "Pass", team=2, owner=2)
    assert extract_pressures(EventIndex(source), CONTEXT)[0]["regain_flag"] is False


@pytest.mark.parametrize("kind", ["Foul Won", "Pass", "Shot", "Half End"])
def test_dead_ball_is_not_a_live_regain(kind):
    source = pressure_chain().events
    source[2] = event(3, 3, kind, possession=2)
    if kind == "Pass":
        source[2]["pass"] = {"type": {"name": "Free Kick"}}
    if kind == "Shot":
        source[2]["shot"] = {"outcome": {"name": "Goal"}}
    row = extract_pressures(EventIndex(source), CONTEXT)[0]
    if kind == "Half End":
        assert math.isnan(row["regain_flag"]) and row["regain_flag_reason"] == "PERIOD_END_CENSORED"
    else:
        assert row["regain_flag"] is False and row["closed_reason"] == "STOPPAGE_BEFORE_REGAIN"


@pytest.mark.parametrize(
    "case", ["missing_owner", "own_possession", "period5", "backwards", "missing_next"]
)
def test_unknown_pressure_windows(case):
    source = pressure_chain().events
    if case == "missing_owner":
        del source[0]["possession_team"]
    elif case == "own_possession":
        source[0]["possession_team"]["id"] = 1
    elif case == "period5":
        source[0]["period"] = 5
    elif case == "backwards":
        source[1]["timestamp"] = "00:00:00.000"
    else:
        del source[1]["possession"]
    assert math.isnan(extract_pressures(EventIndex(source), CONTEXT)[0]["regain_flag"])


def test_period_censor_and_absent_flags_remain_unknown():
    source = pressure_chain().events[:1]
    del source[0]["counterpress"]
    source[0]["duration"] = -1
    row = extract_pressures(EventIndex(source), CONTEXT)[0]
    assert math.isnan(row["regain_flag"]) and math.isnan(row["counterpress"])
    assert row["duration_reason"] == "INVALID_NEGATIVE_DURATION"
    source.append(event(2, 0, "Pass", period=2, owner=2))
    assert math.isnan(extract_pressures(EventIndex(source), CONTEXT)[0]["regain_flag"])


def test_ambiguous_targets_and_prior_pass_do_not_guess_receiver():
    source = pressure_chain().events
    source[0]["related_events"].append("SYNTHETIC-3")
    source[2] = event(3, 2.5, "Carry", team=2, owner=2)
    assert (
        pressed_player(source[0], EventIndex(source))["pressed_player_reason"]
        == "AMBIGUOUS_LINKED_PLAYERS"
    )
    source[0]["related_events"] = ["SYNTHETIC-2"]
    source[1]["timestamp"] = "00:00:00.000"
    assert math.isnan(pressed_player(source[0], EventIndex(source))["pressed_player_id"])


def test_linked_carry_overlaps_and_position_may_be_missing():
    source = pressure_chain().events
    source[1] = event(2, 0, "Carry", team=2, owner=2, duration=4)
    del source[1]["position"]
    target = pressed_player(source[0], EventIndex(source))
    assert (
        target["pressed_player_id"] == 22
        and target["pressed_position_reason"] == "POSITION_NOT_RECORDED"
    )


def test_opponents_own_goal_benefits_taking_team():
    source = corner_chain().events[:2]
    source[1] = event(2, 1, "Own Goal Against", team=2)
    row = extract_setpieces(EventIndex(source), CONTEXT)[0]
    assert row["goal_flag"] is True and row["shot_count"] == 0


def test_short_window_is_not_censored_when_longer_window_hits_half_end():
    source = pressure_chain().events[:2]
    source.append(event(3, 7, "Half End", team=2, owner=2))
    row = extract_pressures(EventIndex(source), CONTEXT)[0]
    assert row["regain_within_5s"] is False
    assert row["regain_within_5s__reason"] == "NO_REGAIN_WITHIN_WINDOW"
    assert math.isnan(row["regain_within_8s"])
    assert row["regain_within_8s__reason"] == "PERIOD_END_CENSORED"
