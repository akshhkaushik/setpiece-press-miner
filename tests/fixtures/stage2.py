"""SYNTHETIC hand-built scenarios only; never used in real-data outputs."""

from spm.config import MatchContext
from spm.data.loader import EventIndex

CONTEXT = MatchContext(1, 1, 1, "SYNTHETIC_TEST_ONLY")


def event(
    number: int,
    second: float,
    kind: str,
    *,
    team: int = 1,
    possession: int = 1,
    owner: int = 1,
    period: int = 1,
    **fields,
) -> dict:
    """Construct an explicitly labelled SYNTHETIC event."""
    minutes, seconds = divmod(second, 60)
    return {
        "id": f"SYNTHETIC-{number}",
        "index": number,
        "period": period,
        "timestamp": f"00:{int(minutes):02d}:{seconds:06.3f}",
        "type": {"id": number, "name": kind},
        "team": {"id": team, "name": f"SYNTHETIC Team {team}"},
        "player": {"id": team * 10 + number, "name": f"SYNTHETIC Player {number}"},
        "position": {"id": 1, "name": "SYNTHETIC Position"},
        "location": [100.0, 40.0],
        "possession": possession,
        "possession_team": {"id": owner, "name": f"SYNTHETIC Team {owner}"},
        **fields,
    }


def corner_chain() -> EventIndex:
    """SYNTHETIC corner, off-ball pressure, contact, two shots, new possession."""
    return EventIndex(
        [
            event(
                1,
                0,
                "Pass",
                location=[120, 80],
                pass_ignored="SYNTHETIC",
                **{
                    "pass": {
                        "type": {"id": 61, "name": "Corner"},
                        "end_location": [110, 44],
                        "body_part": {"id": 38, "name": "Left Foot"},
                        "height": {"id": 3, "name": "High Pass"},
                        "technique": {"id": 104, "name": "Inswinging"},
                    }
                },
            ),
            event(2, 0.5, "Pressure", team=2, duration=1),
            event(3, 1, "Ball Receipt*"),
            event(
                4, 3, "Shot", shot={"statsbomb_xg": 0.2, "outcome": {"id": 100, "name": "Saved"}}
            ),
            event(5, 10, "Carry"),
            event(6, 17, "Shot", shot={"statsbomb_xg": 0.1, "outcome": {"id": 97, "name": "Goal"}}),
            event(7, 19, "Pass", team=2, possession=2, owner=2),
        ]
    )


def pressure_chain(regain_at: float = 4.0) -> EventIndex:
    """SYNTHETIC opponent possession, one pressure, controlled recovery."""
    pressure = event(
        1,
        1,
        "Pressure",
        team=1,
        owner=2,
        duration=2,
        related_events=["SYNTHETIC-2"],
        counterpress=True,
    )
    onball = event(2, 2, "Pass", team=2, owner=2)
    recovery = event(3, 1 + regain_at, "Ball Recovery", team=1, owner=1, possession=2)
    end = event(4, 20, "Half End", team=1, owner=1, possession=2)
    return EventIndex([pressure, onball, recovery, end])
