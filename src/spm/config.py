"""Central configuration; future analysis thresholds remain unimplemented."""

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
DERIVED = ROOT / "data" / "derived"
DATA_COMMIT = "4b73468fc5b0f1950f9f66fada70ad3a4f9327cb"
SOURCE = "StatsBomb Open Data"
RAW_BASE = f"https://raw.githubusercontent.com/statsbomb/open-data/{DATA_COMMIT}"
ARCHIVE_URL = f"https://codeload.github.com/statsbomb/open-data/tar.gz/{DATA_COMMIT}"
PITCH_LENGTH = 120.0
PITCH_WIDTH = 80.0
RANDOM_SEED = 42
SMALL_MATCH_SAMPLE = 10
RESTART_TYPES = ("Corner", "Free Kick", "Throw-in", "Goal Kick")
NETWORK_TIMEOUT_SECONDS = 60
LOG_EVERY_MATCHES = 100

# Stage 2: event-window definitions, not learned tactical parameters.
COMPETITION_ID = 11
SEASON_ID = 27
FOCUS_TEAM_ID = 217
SETPIECE_WINDOW_SECONDS = 15.0
SETPIECE_SENSITIVITY_SECONDS = (10.0, 15.0, 20.0)
REGAIN_WINDOW_SECONDS = 5.0
REGAIN_SENSITIVITY_SECONDS = (3.0, 5.0, 8.0)
OPEN_PLAY_PERIODS = (1, 2, 3, 4)
MIDFIELD_X = PITCH_LENGTH / 2
MIDFIELD_Y = PITCH_WIDTH / 2
PENALTY_AREA_X = 102.0
PENALTY_AREA_Y = (18.0, 62.0)
SIX_YARD_X = 114.0
SIX_YARD_Y = (30.0, 50.0)
PENALTY_SPOT_X = 108.0
GOAL_Y = (36.0, 44.0)
PITCH_CIRCLE_RADIUS = 10.0
ZONE_SCHEMA = "draft-v1"
ZONE_REGIONS = (
    ("short_corner_area", (108.0, 120.0, 0.0, 18.0)),
    ("near_post", (114.0, 120.0, 30.0, 38.0)),
    ("six_yard_box", (114.0, 120.0, 38.0, 42.0)),
    ("far_post", (114.0, 120.0, 42.0, 50.0)),
    ("penalty_spot", (104.0, 114.0, 30.0, 50.0)),
    ("edge_of_box", (96.0, 104.0, 18.0, 62.0)),
    ("back_zone", (104.0, 120.0, 50.0, 62.0)),
)
CONTACT_EVENT_TYPES = frozenset(
    {
        "Ball Receipt*",
        "Ball Receipt",
        "Pass",
        "Shot",
        "Clearance",
        "Interception",
        "Ball Recovery",
        "Miscontrol",
        "Dribble",
        "Carry",
        "Duel",
        "50/50",
        "Block",
        "Goal Keeper",
        "Own Goal For",
        "Own Goal Against",
    }
)
CONTROL_EVENT_TYPES = frozenset(
    {"Pass", "Carry", "Shot", "Ball Recovery", "Interception", "Dribble"}
)
STOPPAGE_EVENT_TYPES = frozenset(
    {
        "Foul Committed",
        "Foul Won",
        "Offside",
        "Injury Stoppage",
        "Half End",
        "Referee Ball-Drop",
        "Ball Out",
    }
)
PRESSED_TARGET_EVENT_TYPES = frozenset(
    {
        "Pass",
        "Carry",
        "Shot",
        "Dribble",
        "Ball Receipt*",
        "Ball Receipt",
        "Miscontrol",
    }
)
FIGURE_DPI = 180
KNOWN_MATCH_AUDIT_ID = 3825660
EXTRA_TIME_AUDIT_SCOPE = (55, 43, 3795506)


@dataclass(frozen=True)
class MatchContext:
    """Explicit scope attached to every extracted event-derived row."""

    competition_id: int
    season_id: int
    match_id: int
    provenance_id: str

    def columns(self) -> dict:
        """Return the common scope columns for a derived table."""
        return {
            "competition_id": self.competition_id,
            "season_id": self.season_id,
            "match_id": self.match_id,
            "provenance_id": self.provenance_id,
        }
