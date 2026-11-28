"""Load verified cached events; download only through an explicit fetch call."""

import gzip
import hashlib
import json
import logging
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from spm.config import DATA_COMMIT, NETWORK_TIMEOUT_SECONDS, RAW_BASE
from spm.data.provenance import record_provenance, utc_now
from spm.data.validate import SchemaError, decode_json, validate_events

LOGGER = logging.getLogger(__name__)
FIELDS = {
    "event_id": "id",
    "index": "index",
    "period": "period",
    "timestamp": "timestamp",
    "minute": "minute",
    "second": "second",
    "type_id": "type.id",
    "type_name": "type.name",
    "team_id": "team.id",
    "team_name": "team.name",
    "player_id": "player.id",
    "player_name": "player.name",
    "position_name": "position.name",
    "possession": "possession",
    "possession_team_id": "possession_team.id",
    "play_pattern": "play_pattern.name",
    "location_x": "location.0",
    "location_y": "location.1",
    "pass_type": "pass.type.name",
    "pass_end_x": "pass.end_location.0",
    "pass_end_y": "pass.end_location.1",
    "pass_height": "pass.height.name",
    "pass_body_part": "pass.body_part.name",
    "pass_outcome": "pass.outcome.name",
    "duration": "duration",
    "under_pressure": "under_pressure",
    "counterpress": "counterpress",
    "related_events": "related_events",
    "shot_xg": "shot.statsbomb_xg",
    "shot_freeze_frame": "shot.freeze_frame",
}


def _lookup(event: dict, path: str) -> tuple[Any, str]:
    value: Any = event
    for part in path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return np.nan, "NOT_RECORDED"
        if value is None:
            return np.nan, "EXPLICIT_NULL"
    return value, "OBSERVED"


def flatten_events(events: list[dict]) -> pd.DataFrame:
    """Produce stable columns and a missingness reason for every source field.

    Absence of a sparse flag is not silently interpreted as False. Absence of
    pass.outcome is retained, although StatsBomb convention often means success.
    """
    rows = []
    for event in events:
        row = {}
        for column, path in FIELDS.items():
            row[column], row[f"{column}__reason"] = _lookup(event, path)
        if "duration" in event and event["duration"] < 0:
            row["duration"] = np.nan
            row["duration__reason"] = "INVALID_NEGATIVE_DURATION"
        rows.append(row)
    return pd.DataFrame(rows)


class EventLoader:
    """Read a pinned local cache, detect tampering, and capture provenance."""

    def __init__(self, raw: Path, database: Path, identity: dict | None = None) -> None:
        self.raw = raw
        self.database = database
        self.identity = identity
        self._cached_manifest: dict | None = None
        self._manifest_mtime: int | None = None

    def _manifest(self) -> dict:
        path = self.raw / "manifest.json"
        mtime = path.stat().st_mtime_ns
        if self._cached_manifest is not None and self._manifest_mtime == mtime:
            return self._cached_manifest
        manifest = decode_json(path.read_bytes())
        if manifest.get("data_commit") != DATA_COMMIT:
            raise SchemaError("Cache data commit differs from configured pin")
        self._cached_manifest, self._manifest_mtime = manifest, mtime
        return manifest

    def read_events(self, match_id: int) -> tuple[list[dict], dict]:
        """Validate checksum and event schema, returning rows and source metadata."""
        if type(match_id) is not int or match_id <= 0:
            raise ValueError("match_id must be a positive integer")
        manifest = self._manifest()
        relative = f"data/events/{match_id}.json"
        info = manifest["files"][relative]
        path = self.raw / info["cache_path"]
        with gzip.open(path, "rb") as stream:
            payload = stream.read()
        if hashlib.sha256(payload).hexdigest() != info["sha256"]:
            raise SchemaError(f"Checksum mismatch: {relative}")
        return validate_events(decode_json(payload)), info

    def load_events(self, match_id: int, competition_id: int, season_id: int) -> pd.DataFrame:
        """Load one match with explicit missingness and a provenance reference."""
        manifest = self._manifest()
        matches_path = f"data/matches/{competition_id}/{season_id}.json"
        info = manifest["files"][matches_path]
        payload = (self.raw / info["cache_path"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != info["sha256"]:
            raise SchemaError("Match catalogue checksum mismatch")
        catalogue = decode_json(payload)
        if match_id not in [row["match_id"] for row in catalogue]:
            raise SchemaError("Match does not belong to the supplied competition/season")
        events, info = self.read_events(match_id)
        frame = flatten_events(events)
        provenance_id = record_provenance(
            self.database,
            artifact=f"events:{match_id}",
            competition_id=competition_id,
            season_id=season_id,
            match_ids=[match_id],
            retrieved_at_utc=info["retrieved_at_utc"],
            source_url=f"{RAW_BASE}/data/events/{match_id}.json",
            input_sha256=info["sha256"],
            identity=self.identity,
        )
        frame["match_id"] = match_id
        frame["competition_id"] = competition_id
        frame["season_id"] = season_id
        frame["provenance_id"] = provenance_id
        return frame

    def fetch_events(self, match_id: int, *, expected_size: int, expected_git_blob: str) -> Path:
        """Explicitly download one uncached event file after logging URL and size.

        Valid cached files avoid the network. Network failures propagate; corrupt
        responses are never installed. Callers must announce download plans.
        """
        if type(match_id) is not int or match_id <= 0:
            raise ValueError("match_id must be a positive integer")
        manifest = self._manifest()
        relative = f"data/events/{match_id}.json"
        if relative in manifest["files"]:
            _, info = self.read_events(match_id)
            return self.raw / info["cache_path"]
        url = f"{RAW_BASE}/{relative}"
        LOGGER.info("Download %s; approximately %s bytes", url, expected_size)
        with urllib.request.urlopen(url, timeout=NETWORK_TIMEOUT_SECONDS) as response:
            payload = response.read()
        blob = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
        if len(payload) != expected_size or blob != expected_git_blob:
            raise SchemaError("Downloaded size/blob differs from pinned inventory")
        validate_events(decode_json(payload))
        target = self.raw / f"events/{match_id}.json.gz"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(gzip.compress(payload, compresslevel=1, mtime=0))
        manifest["files"][relative] = {
            "cache_path": str(target.relative_to(self.raw)),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "git_blob": blob,
            "retrieved_at_utc": utc_now(),
            "bytes": len(payload),
        }
        temporary = self.raw / "manifest.json.tmp"
        temporary.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        temporary.replace(self.raw / "manifest.json")
        return target


def event_seconds(event: dict) -> float:
    """Read the period-relative clock; never join periods using minute offsets."""
    hour, minute, second = event["timestamp"].split(":")
    return int(hour) * 3600 + int(minute) * 60 + float(second)


class EventIndex:
    """Index validated source order, links and period-relative event clocks."""

    def __init__(self, events: list[dict]) -> None:
        self.events = events
        self.by_id = {event["id"]: event for event in events}
        self.positions = {event["id"]: i for i, event in enumerate(events)}
        self.times = [event_seconds(event) for event in events]
        self.period_ends: dict[int, float] = {}
        for event, clock in zip(events, self.times, strict=True):
            self.period_ends[event["period"]] = clock
