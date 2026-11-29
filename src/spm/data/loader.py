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


def result_score_pair(value: Any, field: str) -> list[int] | None:
    """Validate an explicitly recorded score pair; an absent pair stays unknown."""
    if value is None:
        return None
    if not isinstance(value, list) or len(value) != 2:
        raise SchemaError(f"Invalid {field} score pair")
    if any(type(v) is not int or v < 0 for v in value):
        raise SchemaError(f"Invalid {field} score values")
    if field == "p" and value[0] == value[1]:
        raise SchemaError("A completed penalty shootout cannot be tied")
    return value


def parse_results_json(payload: bytes) -> list[dict]:
    """Read actual OpenFootball rows, retaining FT/ET/shootout distinctions and missingness."""
    from datetime import date

    content = json.loads(payload)
    if not isinstance(content.get("matches"), list):
        raise SchemaError("Results source lacks a matches array")
    rows = []
    for i, match in enumerate(content["matches"]):
        date.fromisoformat(match["date"])
        if not match.get("team1") or not match.get("team2"):
            raise SchemaError("Result fixture lacks team names")
        score = {
            key: result_score_pair(match.get("score", {}).get(key), key)
            for key in ("ft", "ht", "et", "p")
        }
        reported = score["et"] if score["et"] is not None else score["ft"]
        rows.append(
            {
                "date": match["date"],
                "time": match.get("time"),
                "home_raw": match["team1"],
                "away_raw": match["team2"],
                "round": match.get("round"),
                "score": reported,
                "score_details": score,
                "score_basis": "PROVIDED_ET" if score["et"] is not None else "PROVIDER_FT",
                "missing": [key for key, value in score.items() if value is None],
                "missing_reason": "NOT_RECORDED_IN_SOURCE",
                "source_record": f"/matches/{i}",
            }
        )
    return rows


def parse_results_text(payload: bytes, season: str) -> list[dict]:
    """Parse the real Football.TXT format without mistaking penalty goals for match goals.

    Text records sometimes omit extra-time qualifiers. The leading match result
    is retained as the reported final score; unqualified text is not asserted to
    be a verified 90-minute score. Missing kick-off times are never inherited.
    """
    import re
    from datetime import date

    months = {
        name: i
        for i, name in enumerate(
            ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"), 1
        )
    }
    start_year = int(season[:4])
    current_date, stage = None, None
    rows = []
    fixture = re.compile(r"^\s*(?:(\d{2}:\d{2})\s+)?(.+?)\s+v\s+(.+?)\s+(\d+-\d+.*)$")
    day = re.compile(
        r"^(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+([A-Z][a-z]{2})\s+(\d{1,2})(?:\s+(\d{4}))?"
    )
    for number, raw in enumerate(payload.decode("utf-8").splitlines(), 1):
        line = raw.strip()
        if line.startswith("▪"):
            stage = line.lstrip("▪ ")
            continue
        found_date = day.match(line)
        if found_date:
            month = months[found_date.group(1)]
            year = int(found_date.group(3)) if found_date.group(3) else start_year + (month < 7)
            current_date = date(year, month, int(found_date.group(2))).isoformat()
            continue
        match = fixture.match(raw)
        if not match:
            if re.search(r"\s+v\s+", line):
                raise SchemaError(f"Unparsed result fixture on line {number}")
            continue
        if current_date is None or stage is None:
            raise SchemaError("Result fixture lacks a source date/stage context")
        time, team1, team2, tail = match.groups()
        pairs = [list(map(int, pair)) for pair in re.findall(r"(\d+)-(\d+)", tail)]
        penalties = pairs.pop(0) if "pen." in tail else None
        if penalties is not None:
            result_score_pair(penalties, "p")
        reported = pairs[0]
        has_et = "a.e.t." in tail
        ft = pairs[1] if has_et and len(pairs) > 1 else None
        ht = (
            pairs[2]
            if has_et and len(pairs) > 2
            else pairs[1]
            if not has_et and len(pairs) > 1
            else None
        )
        details = {"ft": ft, "ht": ht, "et": reported if has_et else None, "p": penalties}
        rows.append(
            {
                "date": current_date,
                "time": time,
                "home_raw": team1.strip(),
                "away_raw": team2.strip(),
                "round": stage,
                "score": reported,
                "score_details": details,
                "score_basis": "PROVIDED_ET" if has_et else "UNQUALIFIED_TEXT_RESULT",
                "missing": [key for key, value in details.items() if value is None],
                "missing_reason": "NOT_RECORDED_IN_SOURCE",
                "source_record": f"line:{number}",
            }
        )
    declared = re.search(r"^# Matches\s+(\d+)", payload.decode(), re.M)
    if declared and len(rows) != int(declared.group(1)):
        raise SchemaError("Parsed fixture count differs from the source header")
    return rows


def read_results_archive(root: Path) -> tuple[list[dict], dict]:
    """Verify every immutable source byte, then read selected real result datasets offline."""
    manifest = json.loads((root / "manifest.json").read_text())
    datasets = []
    for source in manifest["files"]:
        payload = (root / source["cache_path"]).read_bytes()
        blob = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
        if (
            len(payload) != source["bytes"]
            or blob != source["git_blob"]
            or hashlib.sha256(payload).hexdigest() != source["sha256"]
        ):
            raise SchemaError("Results source checksum mismatch: " + source["path"])
        if not source["selected_for_analysis"] or source["path"] == "LICENSE.md":
            continue
        season = source["path"].split("/")[0]
        competition = "laliga" if source["path"].endswith(("es.1.json", "1-liga.txt")) else "ucl"
        rows = (
            parse_results_json(payload)
            if source["path"].endswith(".json")
            else parse_results_text(payload, season)
        )
        from spm.config import RESULTS_EXPECTED_FIXTURES

        expected = RESULTS_EXPECTED_FIXTURES[competition][int(season[:4])]
        if len(rows) != expected:
            raise SchemaError(f"Unexpected {competition} {season} fixture count: {len(rows)}")
        keys = [(m["date"], m["home_raw"], m["away_raw"]) for m in rows]
        if len(keys) != len(set(keys)):
            raise SchemaError("Duplicate source fixtures")
        datasets.append(
            {
                "competition": competition,
                "season": season,
                "matches": rows,
                "source": source,
                "expected_matches": expected,
            }
        )
    if len(datasets) != 20 or len({(d["competition"], d["season"]) for d in datasets}) != 20:
        raise SchemaError("Expected ten real seasons in each of two competitions")
    return sorted(datasets, key=lambda d: (d["competition"], d["season"])), manifest


# Explicit cross-source aliases; no fuzzy name joins.
RESULT_CLUB_ALIASES = {
    "athleticclub": "athleticbilbao",
    "clubatleticodemadrid": "atleticomadrid",
    "deportivolacoruna": "deportivo",
    "rcdeportivolacoruna": "deportivo",
    "rcdespanyoldebarcelona": "espanyol",
    "espanyolbarcelona": "espanyol",
    "rcdespanyol": "espanyol",
    "rccelta": "celtavigo",
    "rcceltadevigo": "celtavigo",
    "celtadevigo": "celtavigo",
    "realbetisbalompie": "realbetis",
    "realsociedaddefutbol": "realsociedad",
    "rayovallecanodemadrid": "rayovallecano",
    "cdalaves": "alaves",
    "deportivoalaves": "alaves",
    "caosasuna": "osasuna",
    "rcdmallorca": "mallorca",
    "udlaspalmas": "laspalmas",
    "sdhuesca": "huesca",
    "udeibar": "eibar",
    "sdeibar": "eibar",
    "udalmeria": "almeria",
    "cdleganes": "leganes",
    "malagaclubdefutbol": "malaga",
    "fcrbsalzburg": "salzburg",
    "redbullsalzburg": "salzburg",
    "rbsalzburg": "salzburg",
    "gnkdinamozagreb": "dinamozagreb",
    "apoelnikosia": "apoel",
    "apoelnicosia": "apoel",
    "borussiamonchengladbach": "monchengladbach",
    "bormonchengladbach": "monchengladbach",
    "bayer04leverkusen": "bayerleverkusen",
    "sslazio": "lazio",
    "lazioroma": "lazio",
    "internazionalemilano": "inter",
    "atalantabc": "atalanta",
    "feyenoordrotterdam": "feyenoord",
    "psveindhoven": "psv",
    "sportlisboaebenfica": "benfica",
    "slbenfica": "benfica",
    "sportingclubedeportugal": "sporting",
    "sportingcp": "sporting",
    "fkcrvenazvezda": "crvenazvezda",
    "fkshakhtardonetsk": "shakhtardonetsk",
    "galatasaraysk": "galatasaray",
    "asmonaco": "monaco",
    "bayernmunich": "bayernmunchen",
    "ajaxamsterdam": "ajax",
}


def result_club_name_key(raw: str) -> str:
    """Produce a declared name key for cross-source identity and palette lookups."""
    import re
    import unicodedata

    display = re.sub(r"\s*\([A-Z]{3}\)$", "", raw).strip()
    folded = unicodedata.normalize("NFKD", display).encode("ascii", "ignore").decode().lower()
    tokens = re.sub(r"[^a-z0-9 ]", "", folded).split()
    # Prefix/suffix abbreviations identify the legal club entity, not a different football team.
    while tokens and tokens[0] in ("fc", "cf", "afc"):
        tokens.pop(0)
    while tokens and tokens[-1] in ("fc", "cf", "afc"):
        tokens.pop()
    key = "".join(tokens)
    key = RESULT_CLUB_ALIASES.get(key, key)
    return key


def result_club_identity(raw: str, competition: str) -> dict:
    """Canonicalise only declared aliases and common legal affixes; retain every raw name."""
    import re

    country_match = re.search(r"\s*\(([A-Z]{3})\)$", raw)
    country = (
        country_match.group(1) if country_match else "ESP" if competition == "laliga" else None
    )
    display = re.sub(r"\s*\([A-Z]{3}\)$", "", raw).strip()
    key = result_club_name_key(raw)
    if key == "monaco":
        country = "MCO"  # The pinned files alternate FRA association and MCO location tags.
    if not key or country is None:
        raise SchemaError("Club identity lacks an unambiguous source context: " + raw)
    return {
        "key": f"{country.lower()}:{key}",
        "name": display,
        "country": country,
        "raw": raw,
    }
