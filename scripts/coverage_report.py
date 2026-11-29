"""Rebuild complete coverage from verified downloaded JSON, never memory."""

import csv
import hashlib
import json
import logging
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from spm.config import (  # noqa: E402
    DATA_COMMIT,
    DERIVED,
    LOG_EVERY_MATCHES,
    RAW,
    RAW_BASE,
    ROOT,
    SMALL_MATCH_SAMPLE,
)
from spm.data.loader import EventLoader  # noqa: E402
from spm.data.provenance import code_identity, record_provenance  # noqa: E402
from spm.data.validate import SchemaError, decode_json  # noqa: E402

LOGGER = logging.getLogger(__name__)
COUNT_COLUMNS = (
    "events",
    "corners",
    "free_kick_passes",
    "direct_free_kick_shots",
    "free_kicks",
    "throw_ins",
    "goal_kicks",
    "pressures",
    "negative_duration_events",
)


def event_counts(events: list[dict]) -> Counter:
    """Count observed restart types, including directly taken free-kick shots."""
    counts = Counter({key: 0 for key in COUNT_COLUMNS})
    for event in events:
        counts["events"] += 1
        if "duration" in event and event["duration"] < 0:
            counts["negative_duration_events"] += 1
        kind = event["type"]["name"]
        if kind == "Pressure":
            counts["pressures"] += 1
        if kind == "Pass":
            pass_type = event.get("pass", {}).get("type", {}).get("name")
            column = {
                "Corner": "corners",
                "Free Kick": "free_kick_passes",
                "Throw-in": "throw_ins",
                "Goal Kick": "goal_kicks",
            }.get(pass_type)
            if column:
                counts[column] += 1
        if kind == "Shot" and event.get("shot", {}).get("type", {}).get("name") == "Free Kick":
            counts["direct_free_kick_shots"] += 1
    counts["free_kicks"] = counts["free_kick_passes"] + counts["direct_free_kick_shots"]
    return counts


def write_csv(path: Path, rows: list[dict]) -> None:
    """Write deterministic row/column order; NaNs carry separate reason codes."""
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    """Validate every event file, then produce audit-linked CSV and Markdown."""
    DERIVED.mkdir(parents=True, exist_ok=True)
    manifest = decode_json((RAW / "manifest.json").read_bytes())
    if manifest["data_commit"] != DATA_COMMIT:
        raise SchemaError("Wrong source commit")
    tree = decode_json((RAW / "source_metadata/tree.json").read_bytes())
    if tree["sha"] != DATA_COMMIT or tree["truncated"]:
        raise SchemaError("Wrong or truncated inventory")
    frames = {
        int(Path(row["path"]).stem)
        for row in tree["tree"]
        if row["type"] == "blob" and row["path"].startswith("data/three-sixty/")
    }
    files = manifest["files"]

    def read(relative: str) -> list[dict]:
        info = files[relative]
        payload = (RAW / info["cache_path"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != info["sha256"]:
            raise SchemaError(f"Checksum mismatch: {relative}")
        rows = decode_json(payload)
        if not isinstance(rows, list) or not rows:
            raise SchemaError(f"Expected nonempty catalog: {relative}")
        return rows

    competitions = read("data/competitions.json")
    pairs = [(row["competition_id"], row["season_id"]) for row in competitions]
    if len(pairs) != len(set(pairs)):
        raise SchemaError("Duplicate competition/season")
    identity = code_identity()
    database = DERIVED / "provenance.sqlite"
    loader = EventLoader(RAW, database, identity)
    report_rows, team_rows, match_rows, quality_rows = [], [], [], []
    anomaly_rows: list[dict] = []
    unique_matches: set[int] = set()
    all_counts = Counter()
    for competition in sorted(
        competitions, key=lambda row: (row["competition_id"], row["season_id"])
    ):
        cid, sid = competition["competition_id"], competition["season_id"]
        matches = read(f"data/matches/{cid}/{sid}.json")
        match_ids = sorted(row["match_id"] for row in matches)
        if len(match_ids) != len(set(match_ids)):
            raise SchemaError("Duplicate match in competition/season")
        scope_files = ["data/competitions.json", f"data/matches/{cid}/{sid}.json"]
        scope_files += [f"data/events/{mid}.json" for mid in match_ids]
        input_hash = hashlib.sha256(
            json.dumps(
                {name: files[name]["sha256"] for name in scope_files}, sort_keys=True
            ).encode()
        ).hexdigest()
        pid = record_provenance(
            database,
            artifact="coverage",
            competition_id=cid,
            season_id=sid,
            match_ids=match_ids,
            retrieved_at_utc=manifest["retrieved_at_utc"],
            source_url=f"{RAW_BASE}/data/",
            input_sha256=input_hash,
            identity=identity,
        )
        totals = Counter({key: 0 for key in COUNT_COLUMNS})
        teams: dict = defaultdict(lambda: {"matches": set(), "counts": Counter(), "name": ""})
        quality: Counter = Counter()
        for match in sorted(matches, key=lambda row: row["match_id"]):
            mid = match["match_id"]
            if (match["competition"]["competition_id"], match["season"]["season_id"]) != (cid, sid):
                raise SchemaError(f"Match {mid}: inconsistent competition/season")
            try:
                events, _ = loader.read_events(mid)
            except SchemaError as exc:
                raise SchemaError(f"Match {mid}: {exc}") from exc
            counts = event_counts(events)
            totals.update(counts)
            if mid not in unique_matches:
                all_counts.update(counts)
                unique_matches.add(mid)
                if len(unique_matches) % LOG_EVERY_MATCHES == 0:
                    LOGGER.info("Validated %s unique matches", len(unique_matches))
            match_rows.append(
                {
                    "competition_id": cid,
                    "season_id": sid,
                    "match_id": mid,
                    **dict(counts),
                    "has_360_file": mid in frames,
                    "provenance_id": pid,
                }
            )
            for side in ("home_team", "away_team"):
                team = match[side]
                tid = team[f"{side}_id"]
                teams[tid]["matches"].add(mid)
                teams[tid]["name"] = team[f"{side}_name"]
            grouped: dict = defaultdict(list)
            for event in events:
                grouped[event["team"]["id"]].append(event)
                quality["all_events"] += 1
                if "duration" in event and event["duration"] < 0:
                    anomaly_rows.append(
                        {
                            "competition_id": cid,
                            "season_id": sid,
                            "match_id": mid,
                            "event_id": event["id"],
                            "field": "duration",
                            "raw_value": event["duration"],
                            "reason": "INVALID_NEGATIVE_DURATION",
                            "provenance_id": pid,
                        }
                    )
                for field in (
                    "location",
                    "player",
                    "under_pressure",
                    "counterpress",
                    "possession",
                    "possession_team",
                    "related_events",
                    "play_pattern",
                ):
                    quality[f"{field}_recorded"] += int(field in event)
                kind = event["type"]["name"]
                if kind == "Pass":
                    quality["passes"] += 1
                    for key in ("type", "end_location", "height", "body_part"):
                        quality[f"pass_{key}_recorded"] += int(key in event.get("pass", {}))
                if kind == "Shot":
                    quality["shots"] += 1
                    for key in ("statsbomb_xg", "freeze_frame"):
                        quality[f"shot_{key}_recorded"] += int(key in event.get("shot", {}))
                if kind == "Pressure":
                    quality["pressures"] += 1
                    quality["pressure_duration_recorded"] += int("duration" in event)
            if set(grouped) - set(teams):
                raise SchemaError(f"Unexpected event team in {mid}")
            for tid, team_events in grouped.items():
                teams[tid]["counts"].update(event_counts(team_events))
        report_rows.append(
            {
                "source": "StatsBomb Open Data",
                "competition_id": cid,
                "season_id": sid,
                "competition": competition["competition_name"],
                "season": competition["season_name"],
                "gender": competition["competition_gender"],
                "matches": len(matches),
                "matches_downloaded": len(matches),
                "matches_with_360_file": len(set(match_ids) & frames),
                **dict(totals),
                "data_commit": DATA_COMMIT,
                "retrieved_at_utc": manifest["retrieved_at_utc"],
                **identity,
                "uncertainty": "CENSUS_NO_INFERENCE",
                "interval": "NaN",
                "interval_reason": "NOT_APPLICABLE_DESCRIPTIVE_CENSUS",
                "provenance_id": pid,
            }
        )
        for tid, team in sorted(teams.items()):
            team_rows.append(
                {
                    "competition_id": cid,
                    "season_id": sid,
                    "team_id": tid,
                    "team": team["name"],
                    "matches": len(team["matches"]),
                    "match_ids": json.dumps(sorted(team["matches"])),
                    **{key: team["counts"][key] for key in COUNT_COLUMNS},
                    "sample_label": "LOW_MATCH_SAMPLE"
                    if len(team["matches"]) < SMALL_MATCH_SAMPLE
                    else "VOLUME_ONLY_NOT_PATTERN_CONFIDENCE",
                    "provenance_id": pid,
                }
            )
        for field, value in sorted(quality.items()):
            quality_rows.append(
                {
                    "competition_id": cid,
                    "season_id": sid,
                    "field": field,
                    "count": value,
                    "provenance_id": pid,
                }
            )
    for name, rows in (
        ("coverage", report_rows),
        ("team_coverage", team_rows),
        ("match_coverage", match_rows),
        ("field_coverage", quality_rows),
    ):
        write_csv(DERIVED / f"{name}.csv", rows)
    inventory_match_ids = {
        int(Path(name).stem) for name in files if name.startswith("data/events/")
    }
    unlinked_rows: list[dict] = []
    unlinked_counts = Counter({key: 0 for key in COUNT_COLUMNS})
    for mid in sorted(inventory_match_ids - unique_matches):
        events, info = loader.read_events(mid)
        counts = event_counts(events)
        unlinked_counts.update(counts)
        pid = record_provenance(
            database,
            artifact="unlinked_event_coverage",
            competition_id=None,
            season_id=None,
            match_ids=[mid],
            retrieved_at_utc=info["retrieved_at_utc"],
            source_url=f"{RAW_BASE}/data/events/{mid}.json",
            input_sha256=info["sha256"],
            identity=identity,
        )
        unlinked_rows.append(
            {
                "competition_id": "NaN",
                "season_id": "NaN",
                "match_id": mid,
                "missing_scope_reason": "MATCH_NOT_IN_CATALOG",
                **dict(counts),
                "has_360_file": mid in frames,
                "provenance_id": pid,
            }
        )
        for event in events:
            if "duration" in event and event["duration"] < 0:
                anomaly_rows.append(
                    {
                        "competition_id": "NaN",
                        "season_id": "NaN",
                        "match_id": mid,
                        "event_id": event["id"],
                        "field": "duration",
                        "raw_value": event["duration"],
                        "reason": "INVALID_NEGATIVE_DURATION",
                        "provenance_id": pid,
                    }
                )
    if unlinked_rows:
        write_csv(DERIVED / "unlinked_event_coverage.csv", unlinked_rows)
    if anomaly_rows:
        write_csv(DERIVED / "annotation_anomalies.csv", anomaly_rows)
    summary = {
        "competition_seasons": len(report_rows),
        "competitions": len({row["competition_id"] for row in report_rows}),
        "unique_matches": len(unique_matches),
        "unique_matches_with_360_file": len(unique_matches & frames),
        "unique_event_counts": dict(all_counts),
        "unlinked_event_files": len(unlinked_rows),
        "unlinked_event_counts": dict(unlinked_counts),
        "all_downloaded_event_files": len(inventory_match_ids),
        "all_downloaded_event_counts": dict(all_counts + unlinked_counts),
        "all_downloaded_matches_with_360_file": len(inventory_match_ids & frames),
        "data_commit": DATA_COMMIT,
        "retrieved_at_utc": manifest["retrieved_at_utc"],
        **identity,
        "coverage_provenance_ids": [row["provenance_id"] for row in report_rows],
    }
    (DERIVED / "coverage_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    lines = [
        "# Downloaded data coverage",
        "",
        "Source: StatsBomb Open Data. Exact descriptive counts; no tactical inference or "
        "sampling intervals. A complete open-data census is not full league coverage.",
        "",
        f"Data commit: `{DATA_COMMIT}`. Retrieved (UTC): {manifest['retrieved_at_utc']}.",
        f"Code commit: `{identity['code_commit']}`; dirty: {identity['code_dirty']}; "
        f"source digest: `{identity['code_tree_sha256']}`.",
        "",
        f"{summary['competitions']} competitions; {len(report_rows)} competition/seasons; "
        f"{len(unique_matches)} unique matches; {len(unique_matches & frames)} have a 360 file.",
        "360 counts mean file presence in the downloaded pinned Git tree; frame contents "
        "were not extracted or validated. Event data for every listed match was validated.",
        f"Additionally, {len(unlinked_rows)} event files lack match-catalog entries. "
        "They are validated and counted separately in unlinked_event_coverage.csv with "
        "NaN competition/season and MATCH_NOT_IN_CATALOG, never guessed into a league. "
        f"Total event files validated: {len(inventory_match_ids)}.",
        "",
        "Free kicks = explicitly typed free-kick passes + direct free-kick shots. "
        "Counts do not count every event in a From Free Kick possession as a restart.",
        "",
        "| Competition (ID) | Season (ID) | Matches | 360 files | Corners | FK passes | "
        "Direct FK shots | Throw-ins | Goal kicks | Pressures | Provenance |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in report_rows:
        lines.append(
            f"| {row['competition']} ({row['competition_id']}) | "
            f"{row['season']} ({row['season_id']}) | {row['matches']} | "
            f"{row['matches_with_360_file']} | {row['corners']} | {row['free_kick_passes']} | "
            f"{row['direct_free_kick_shots']} | {row['throw_ins']} | {row['goal_kicks']} | "
            f"{row['pressures']} | {row['provenance_id']} |"
        )
    lines += [
        "",
        "Negative durations are invalid measurements: raw values are retained, loaders return "
        "NaN + INVALID_NEGATIVE_DURATION, and annotation_anomalies.csv lists event IDs.",
        "",
        "## Candidate datasets by team volume",
        "",
        "Candidates below have recorded pressure events. Selection needs user approval. "
        "A high match count alone says nothing about routine stability.",
        "",
        "| Team | Competition / season IDs | Matches | Corners | Pressures | Provenance |",
        "|---|---|---:|---:|---:|---|",
    ]
    candidates = sorted(
        (row for row in team_rows if row["pressures"] > 0),
        key=lambda row: (-row["matches"], -row["corners"], row["team_id"]),
    )[:12]
    for row in candidates:
        lines.append(
            f"| {row['team']} | {row['competition_id']} / {row['season_id']} | "
            f"{row['matches']} | {row['corners']} | {row['pressures']} | "
            f"{row['provenance_id']} |"
        )
    lines += [
        "",
        "Companion tables: `data/derived/{coverage,team_coverage,match_coverage,"
        "field_coverage}.csv`. Match membership and all source/code versions are in "
        "the SQLite `provenance` table. Raw SHA-256 / Git blob hashes are in "
        "`data/raw/manifest.json`. Counts sharing a match across catalogs must not "
        "be summed without deduplication; summary totals above deduplicate match IDs.",
        "",
    ]
    markdown = "\n".join(lines)
    (DERIVED / "coverage.md").write_text(markdown)
    # A rebuild must not mutate committed documentation and make later clean-code
    # stages fail. The current full report always lives in data/derived/coverage.md.
    if "--update-docs" in sys.argv:
        source_doc = ROOT / "docs/DATA_SOURCES.md"
        existing = source_doc.read_text().split("<!-- GENERATED_COVERAGE -->")[0]
        source_doc.write_text(existing.rstrip() + "\n\n<!-- GENERATED_COVERAGE -->\n\n" + markdown)
    LOGGER.info("Summary: %s", json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
