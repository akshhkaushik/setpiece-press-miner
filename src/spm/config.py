"""Central configuration; future analysis thresholds remain unimplemented."""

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
