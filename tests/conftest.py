"""Load labelled SYNTHETIC fixtures into isolated temporary caches."""

import gzip
import hashlib
import json
from pathlib import Path

import pytest

from spm.config import DATA_COMMIT
from spm.data.loader import EventLoader

SYNTHETIC_IDENTITY = {
    "code_commit": "SYNTHETIC_TEST_ONLY",
    "code_dirty": False,
    "code_tree_sha256": "SYNTHETIC_TEST_ONLY",
}


@pytest.fixture
def events():
    return json.loads((Path(__file__).parent / "fixtures/events.json").read_text())


@pytest.fixture
def cache(tmp_path, events):
    raw = tmp_path / "raw"
    raw.mkdir()
    payload = json.dumps(events).encode()
    (raw / "events.json.gz").write_bytes(gzip.compress(payload))
    matches = b'[{"match_id":1}]'
    (raw / "matches.json").write_bytes(matches)
    manifest = {
        "data_commit": DATA_COMMIT,
        "files": {
            "data/events/1.json": {
                "cache_path": "events.json.gz",
                "sha256": hashlib.sha256(payload).hexdigest(),
                "retrieved_at_utc": "2026-11-28T00:00:00+00:00",
            },
            "data/matches/1/1.json": {
                "cache_path": "matches.json",
                "sha256": hashlib.sha256(matches).hexdigest(),
            },
        },
    }
    (raw / "manifest.json").write_text(json.dumps(manifest))
    return EventLoader(raw, tmp_path / "provenance.sqlite", SYNTHETIC_IDENTITY)
