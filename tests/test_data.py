"""Test required loader guarantees using isolated SYNTHETIC inputs only."""

import gzip
import hashlib
import io
import json
import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from spm.config import RAW_BASE
from spm.data.loader import FIELDS, flatten_events
from spm.data.provenance import code_identity, record_provenance, utc_now
from spm.data.validate import SchemaError, decode_json, validate_events


def test_expected_columns_and_provenance(cache):
    frame = cache.load_events(1, 1, 1)
    assert set(FIELDS) <= set(frame.columns)
    assert len(frame) == 2
    assert frame.iloc[0].pass_type == "Corner"
    assert set(frame.match_id) == {1}
    assert frame.provenance_id.nunique() == 1
    with closing(sqlite3.connect(cache.database)) as conn:
        row = conn.execute(
            "SELECT source, match_ids, data_commit, retrieved_at_utc, "
            "code_commit, library_versions FROM provenance"
        ).fetchone()
    assert row[0] == "StatsBomb Open Data"
    assert json.loads(row[1]) == [1]
    assert len(row[2]) == 40
    assert row[3].endswith("+00:00")
    assert row[4] == "SYNTHETIC_TEST_ONLY"
    assert "pandas" in json.loads(row[5])


def test_missing_fields_stay_nan_with_reason(cache):
    frame = cache.load_events(1, 1, 1)
    assert pd.isna(frame.iloc[1].player_id)
    assert frame.iloc[1].player_id__reason == "NOT_RECORDED"
    assert pd.isna(frame.iloc[0].counterpress)
    assert frame.iloc[0].counterpress__reason == "NOT_RECORDED"
    assert pd.isna(frame.iloc[0].pass_outcome)
    assert frame.iloc[0].location_x__reason == "OBSERVED"


def test_explicit_null_reason(events):
    events[0]["minute"] = None
    assert flatten_events(events).iloc[0].minute__reason == "EXPLICIT_NULL"


@pytest.mark.parametrize("payload", [b"{bad", b"\xff", b'{"a":1,"a":2}', b"[NaN]", b"[Infinity]"])
def test_reject_malformed_json(payload):
    with pytest.raises(SchemaError):
        decode_json(payload)


@pytest.mark.parametrize("bad", [None, {}, [], [None]])
def test_reject_wrong_root(bad):
    with pytest.raises(SchemaError):
        validate_events(bad)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", None),
        ("index", 0),
        ("index", True),
        ("period", 7),
        ("period", True),
        ("timestamp", "00:99:00.000"),
        ("type", {}),
        ("team", []),
        ("player", {"id": "bad", "name": "SYNTHETIC"}),
        ("position", {"id": 1, "name": ""}),
        ("minute", -1),
        ("second", "1"),
        ("pass", []),
        ("shot", []),
        ("under_pressure", "yes"),
        ("counterpress", 1),
        ("duration", "invalid"),
        ("duration", float("inf")),
        ("location", [1]),
        ("location", [1, "bad"]),
        ("related_events", [1]),
        ("related_events", "bad"),
        ("shot", {"statsbomb_xg": 2}),
        ("shot", {"statsbomb_xg": "0.1"}),
        ("shot", {"freeze_frame": {}}),
        ("pass", {"type": {"id": 1}}),
        ("pass", {"end_location": [1, 2, 3]}),
    ],
)
def test_reject_schema_drift(events, field, value):
    events[0][field] = value
    with pytest.raises(SchemaError):
        validate_events(events)


def test_duplicate_ids(events):
    events[1]["id"] = events[0]["id"]
    with pytest.raises(SchemaError, match="duplicate"):
        validate_events(events)


def test_nonmonotonic_index(events):
    events[1]["index"] = 1
    with pytest.raises(SchemaError, match="indices"):
        validate_events(events)


def test_valid_optional_fields(events):
    events[0]["shot"] = {"statsbomb_xg": 0.2, "end_location": [120, 40, 1], "freeze_frame": []}
    assert validate_events(events) == events


def test_corrupt_cache_fails(cache):
    (cache.raw / "events.json.gz").write_bytes(gzip.compress(b"[]"))
    with pytest.raises(SchemaError, match="Checksum"):
        cache.load_events(1, 1, 1)


def test_corrupt_catalogue_fails(cache):
    (cache.raw / "matches.json").write_bytes(b"[]")
    with pytest.raises(SchemaError, match="catalogue checksum"):
        cache.load_events(1, 1, 1)


def test_wrong_scope_fails(cache):
    with pytest.raises(SchemaError, match="does not belong"):
        cache.load_events(2, 1, 1)


def test_wrong_pin_fails(cache):
    path = cache.raw / "manifest.json"
    value = json.loads(path.read_text())
    value["data_commit"] = "wrong"
    path.write_text(json.dumps(value))
    with pytest.raises(SchemaError, match="commit"):
        cache.load_events(1, 1, 1)


@pytest.mark.parametrize("match_id", [0, -1, "../1", True])
def test_invalid_match_id(cache, match_id):
    with pytest.raises(ValueError):
        cache.read_events(match_id)
    with pytest.raises(ValueError):
        cache.fetch_events(match_id, expected_size=0, expected_git_blob="")


def test_cache_never_downloads(cache, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Cache read attempted network")

    monkeypatch.setattr("urllib.request.urlopen", forbidden)
    assert cache.fetch_events(1, expected_size=0, expected_git_blob="").exists()


def test_fetch_validates_then_caches(cache, events, monkeypatch, caplog):
    payload = json.dumps(events).encode()
    blob = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
    calls = []

    def fetch(url, timeout):
        calls.append(url)
        return io.BytesIO(payload)

    monkeypatch.setattr("urllib.request.urlopen", fetch)
    with caplog.at_level("INFO"):
        path = cache.fetch_events(2, expected_size=len(payload), expected_git_blob=blob)
    assert gzip.decompress(path.read_bytes()) == payload
    assert calls == [f"{RAW_BASE}/data/events/2.json"]
    assert str(len(payload)) in caplog.text
    assert cache.read_events(2)[0] == events


def test_fetch_rejects_wrong_blob(cache, monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: io.BytesIO(b"[]"))
    with pytest.raises(SchemaError, match="blob"):
        cache.fetch_events(2, expected_size=2, expected_git_blob="wrong")
    assert not (cache.raw / "events/2.json.gz").exists()


def test_git_identity_and_default_provenance(cache):
    identity = code_identity()
    assert len(identity["code_commit"]) == 40
    assert len(identity["code_tree_sha256"]) == 64
    pid = record_provenance(
        cache.database,
        artifact="SYNTHETIC",
        competition_id=None,
        season_id=None,
        match_ids=[],
        retrieved_at_utc=utc_now(),
        source_url="SYNTHETIC",
        input_sha256="SYNTHETIC",
    )
    assert len(pid) == 36


def test_negative_duration_is_explicitly_invalid(events):
    events[1]["duration"] = -0.2
    assert validate_events(events) == events
    frame = flatten_events(events)
    assert pd.isna(frame.iloc[1].duration)
    assert frame.iloc[1].duration__reason == "INVALID_NEGATIVE_DURATION"
    assert events[1]["duration"] == -0.2  # Raw SYNTHETIC input is unchanged.
