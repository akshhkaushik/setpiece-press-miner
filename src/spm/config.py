"""Central declared geometry, extraction and exploratory analysis parameters."""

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

# Stages 3–4. All modelling is exploratory and uses observed events only.
BOOTSTRAP_REPLICATES = 1000
INTERVAL_LEVEL = 0.90
MIN_BOOTSTRAP_VALID_FRACTION = 0.90
MIN_PATTERN_MATCHES = 5
MEDIUM_SAMPLE_EVENTS = 20
MEDIUM_SAMPLE_MATCHES = 10
MIN_ROUTINE_SIZE = 5
ROUTINE_SIZE_SENSITIVITY = (3, 5, 10)
KMEANS_K_MAX = 8
KMEANS_N_INIT = 20
KMEANS_MAX_ITER = 300
MIN_SILHOUETTE = 0.20
SILHOUETTE_SAMPLE_MAX = 500
METHOD_AGREEMENT_THRESHOLD = 0.60
SHORT_DELIVERY_UNITS = 15.0
SHORT_DELIVERY_SENSITIVITY = (10.0, 15.0, 20.0)
EXPLORATORY_FDR = 0.10
LONG_PASS_UNITS = 30.0
LONG_PASS_SENSITIVITY = (25.0, 30.0, 35.0)
ESCAPE_PROGRESS_UNITS = 10.0
ESCAPE_PROGRESS_SENSITIVITY = (5.0, 10.0, 15.0)
MIN_PRESS_PATTERN_EVENTS = 20
PRESS_SAMPLE_SENSITIVITY = (10, 20, 30)
MAX_EXPOSURE_GAP_SECONDS = 30.0
EXPOSURE_GAP_SENSITIVITY = (15.0, 30.0, 60.0)
BURST_MIN_PRESSURES = 3
BURST_MIN_SENSITIVITY = (2, 3, 4)
BURST_MAX_GAP_SECONDS = 2.0
BURST_GAP_SENSITIVITY = (1.0, 2.0, 3.0)
BURST_MAX_SPAN_SECONDS = 5.0
TRIGGER_LOOKBACK_SECONDS = 5.0
TRIGGER_LOOKBACK_SENSITIVITY = (3.0, 5.0, 8.0)
BACKPASS_MIN_UNITS = 5.0
BACKPASS_SENSITIVITY = (0.0, 5.0, 10.0)
HIGH_REGAIN_X = 80.0
HIGH_REGAIN_SENSITIVITY = (75.0, 80.0, 85.0)
POST_REGAIN_SECONDS = 10.0
POST_REGAIN_SENSITIVITY = (5.0, 10.0, 15.0)
PRESS_GRID_X_BINS = 12
PRESS_GRID_Y_BINS = 8
GEOMETRY_FEATURE_WEIGHT = 2.0
GEOMETRY_WEIGHT_SENSITIVITY = (1.0, 2.0, 4.0)
RESTART_ORIGIN_TOLERANCE_UNITS = 2.0
RESTART_ORIGIN_SENSITIVITY = (0.5, 1.0, 2.0)

# Stage 6: predeclared chronological repeatability checks, not outcome tuning.
STABILITY_MIN_HALF_MATCHES = 10
STABILITY_MIN_COMPARABLE_EVENTS = 20
STABILITY_PARTITION_ARI = 0.60
MANUAL_AUDIT_PER_FAMILY = 5
STABILITY_PRESS_METRICS = (
    "press_height",
    "pressure_share_attacking_third",
    "pressure_regain_5s",
    "intensity_outside_own_third",
)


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


BURST_SPAN_SENSITIVITY = (3.0, 5.0, 8.0)

# Results-only history: completed seasons ending 2016–2025, not fabricated event coverage.
RESULTS_START_YEARS = tuple(range(2015, 2025))
RESULTS_LAST_FIVE_START_YEAR = 2020
RESULTS_EXPECTED_FIXTURES = {
    "laliga": {year: 380 for year in RESULTS_START_YEARS},
    "ucl": {
        year: 119 if year == 2019 else 189 if year == 2024 else 125 for year in RESULTS_START_YEARS
    },
}
