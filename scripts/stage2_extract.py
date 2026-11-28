"""Build auditable Stage 2 tables and sensitivity counts, offline and without modelling."""

import hashlib
import json
import logging
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from spm.config import (  # noqa: E402
    COMPETITION_ID,
    DATA_COMMIT,
    DERIVED,
    EXTRA_TIME_AUDIT_SCOPE,
    FOCUS_TEAM_ID,
    KNOWN_MATCH_AUDIT_ID,
    RAW,
    RAW_BASE,
    REGAIN_SENSITIVITY_SECONDS,
    REGAIN_WINDOW_SECONDS,
    SEASON_ID,
    SETPIECE_SENSITIVITY_SECONDS,
    SETPIECE_WINDOW_SECONDS,
    MatchContext,
)
from spm.data.loader import EventIndex, EventLoader  # noqa: E402
from spm.data.provenance import code_identity, record_provenance  # noqa: E402
from spm.data.validate import SchemaError  # noqa: E402
from spm.pressing.extract import extract_pressures  # noqa: E402
from spm.setpieces.extract import extract_setpieces  # noqa: E402

LOGGER = logging.getLogger(__name__)


def main() -> None:
    """Extract the full selected catalog, check Stage 1 counts, and write review tables."""
    output = DERIVED / "stage2"
    output.mkdir(exist_ok=True)
    manifest = json.loads((RAW / "manifest.json").read_text())
    identity = code_identity()
    loader = EventLoader(RAW, DERIVED / "provenance.sqlite", identity)
    relative = f"data/matches/{COMPETITION_ID}/{SEASON_ID}.json"
    info = manifest["files"][relative]
    payload = (RAW / info["cache_path"]).read_bytes()
    if hashlib.sha256(payload).hexdigest() != info["sha256"]:
        raise SchemaError("Match catalog checksum mismatch")
    matches = sorted(json.loads(payload), key=lambda row: row["match_id"])
    match_ids = [match["match_id"] for match in matches]
    focus_matches = [
        match["match_id"]
        for match in matches
        if FOCUS_TEAM_ID in (match["home_team"]["home_team_id"], match["away_team"]["away_team_id"])
    ]
    if not focus_matches:
        raise SchemaError("Focus team has no matches in selected competition/season")
    restart_rows: list[dict] = []
    pressure_rows: list[dict] = []
    sensitivity = {window: [] for window in SETPIECE_SENSITIVITY_SECONDS}
    orientation_rows: list[dict] = []
    for number, match in enumerate(matches, 1):
        mid = match["match_id"]
        events, info = loader.read_events(mid)
        index = EventIndex(events)
        pid = record_provenance(
            DERIVED / "provenance.sqlite",
            artifact="stage2_match_extraction",
            competition_id=COMPETITION_ID,
            season_id=SEASON_ID,
            match_ids=[mid],
            retrieved_at_utc=info["retrieved_at_utc"],
            source_url=f"{RAW_BASE}/data/events/{mid}.json",
            input_sha256=info["sha256"],
            identity=identity,
        )
        context = MatchContext(COMPETITION_ID, SEASON_ID, mid, pid)
        for window in SETPIECE_SENSITIVITY_SECONDS:
            rows = extract_setpieces(index, context, window_seconds=window)
            # Sensitivity stores only counted outcomes, not three copies of the full payload table.
            sensitivity[window].extend(
                {
                    key: row[key]
                    for key in (
                        "team_id",
                        "setpiece_type",
                        "shot_flag",
                        "goal_flag",
                        "sequence_complete",
                        "first_contact_event_id",
                    )
                }
                for row in rows
            )
            if window == SETPIECE_WINDOW_SECONDS:
                restart_rows.extend(rows)
        pressure_rows.extend(extract_pressures(index, context))
        for event in events:
            kind = event.get("pass", {}).get("type", {}).get("name")
            if kind in {"Corner", "Goal Kick"}:
                orientation_rows.append(
                    {
                        **context.columns(),
                        "event_id": event["id"],
                        "team_id": event["team"]["id"],
                        "period": event["period"],
                        "type": kind,
                        "raw_x": event.get("location", [math.nan])[0],
                        "reason": "RAW_ACTOR_FRAME_SANITY_NOT_DIRECTION_INFERENCE",
                    }
                )
        if number % 25 == 0:
            LOGGER.info("Extracted %s / %s matches", number, len(matches))

    audit_cid, audit_sid, audit_mid = EXTRA_TIME_AUDIT_SCOPE
    audit_events, audit_info = loader.read_events(audit_mid)
    audit_pid = record_provenance(
        DERIVED / "provenance.sqlite",
        artifact="stage2_extra_time_orientation_audit",
        competition_id=audit_cid,
        season_id=audit_sid,
        match_ids=[audit_mid],
        retrieved_at_utc=audit_info["retrieved_at_utc"],
        source_url=f"{RAW_BASE}/data/events/{audit_mid}.json",
        input_sha256=audit_info["sha256"],
        identity=identity,
    )
    for event in audit_events:
        if event.get("pass", {}).get("type", {}).get("name") == "Corner":
            orientation_rows.append(
                {
                    "competition_id": audit_cid,
                    "season_id": audit_sid,
                    "match_id": audit_mid,
                    "provenance_id": audit_pid,
                    "event_id": event["id"],
                    "team_id": event["team"]["id"],
                    "period": event["period"],
                    "type": "Corner",
                    "raw_x": event.get("location", [math.nan])[0],
                    "reason": "EXTRA_TIME_ACTOR_FRAME_SANITY",
                }
            )

    known_corners = [
        row
        for row in restart_rows
        if row["match_id"] == KNOWN_MATCH_AUDIT_ID and row["setpiece_type"] == "Corner"
    ]
    (output / "known_match_audit.json").write_text(
        json.dumps(
            {
                "match_id": KNOWN_MATCH_AUDIT_ID,
                "corners": len(known_corners),
                "focus_corners": sum(row["team_id"] == FOCUS_TEAM_ID for row in known_corners),
                "event_ids": [row["restart_event_id"] for row in known_corners],
                "provenance_id": known_corners[0]["provenance_id"],
                "reference": "Manual JSON audit: METHODS.md / test_known_match.py; not video",
            },
            indent=2,
        )
        + "\n"
    )

    def scope_provenance(scope_ids: list[int], artifact: str) -> str:
        paths = [relative, *[f"data/events/{mid}.json" for mid in scope_ids]]
        digest = hashlib.sha256(
            json.dumps(
                {path: manifest["files"][path]["sha256"] for path in paths}, sort_keys=True
            ).encode()
        ).hexdigest()
        return record_provenance(
            DERIVED / "provenance.sqlite",
            artifact=artifact,
            competition_id=COMPETITION_ID,
            season_id=SEASON_ID,
            match_ids=scope_ids,
            retrieved_at_utc=manifest["retrieved_at_utc"],
            source_url=f"{RAW_BASE}/data/",
            input_sha256=digest,
            identity=identity,
        )

    global_pid = scope_provenance(match_ids, "stage2_competition_summary")
    focus_pid = scope_provenance(focus_matches, "stage2_focus_summary")
    count_rows, setpiece_sensitivity, pressure_sensitivity = [], [], []
    for scope, team_filter, mids, pid in (
        ("competition_all_teams", None, match_ids, global_pid),
        ("focus_team", FOCUS_TEAM_ID, focus_matches, focus_pid),
    ):
        base = {
            "scope": scope,
            "competition_id": COMPETITION_ID,
            "season_id": SEASON_ID,
            "team_id": team_filter if team_filter is not None else math.nan,
            "team_id_reason": "FOCUS_TEAM" if team_filter is not None else "MULTIPLE_TEAMS",
            "matches": len(mids),
            "provenance_id": pid,
            "uncertainty": "DESCRIPTIVE_CENSUS_NO_PATTERN_INFERENCE",
            "interval": math.nan,
            "interval_reason": "NOT_APPLICABLE_DESCRIPTIVE_COUNTS",
        }
        selected = [
            row for row in restart_rows if team_filter is None or row["team_id"] == team_filter
        ]
        selected_pressures = [
            row for row in pressure_rows if team_filter is None or row["team_id"] == team_filter
        ]
        for kind in ("Corner", "Free Kick", "Throw-in", "Goal Kick"):
            filtered = [row for row in selected if row["setpiece_type"] == kind]
            count_rows.append(
                {
                    **base,
                    "extractor": kind,
                    "window_seconds": SETPIECE_WINDOW_SECONDS,
                    "events": len(filtered),
                    "incomplete_sequences": sum(not row["sequence_complete"] for row in filtered),
                }
            )
        count_rows.append(
            {
                **base,
                "extractor": "Pressure",
                "window_seconds": REGAIN_WINDOW_SECONDS,
                "events": len(selected_pressures),
                "incomplete_sequences": sum(
                    math.isnan(row["regain_flag"]) for row in selected_pressures
                ),
            }
        )
        for window, all_rows in sensitivity.items():
            selected_rows = [
                row for row in all_rows if team_filter is None or row["team_id"] == team_filter
            ]
            for kind in ("Corner", "Free Kick", "Throw-in", "Goal Kick"):
                filtered = [row for row in selected_rows if row["setpiece_type"] == kind]
                setpiece_sensitivity.append(
                    {
                        **base,
                        "setpiece_type": kind,
                        "window_seconds": window,
                        "sequences": len(filtered),
                        "shot_sequences": sum(row["shot_flag"] is True for row in filtered),
                        "goal_sequences": sum(row["goal_flag"] is True for row in filtered),
                        "incomplete_sequences": sum(
                            not row["sequence_complete"] for row in filtered
                        ),
                        "contact_proxy_known": sum(
                            isinstance(row["first_contact_event_id"], str) for row in filtered
                        ),
                    }
                )
        for window in REGAIN_SENSITIVITY_SECONDS:
            column = f"regain_within_{window:g}s"
            pressure_sensitivity.append(
                {
                    **base,
                    "window_seconds": window,
                    "pressures": len(selected_pressures),
                    "regain_yes": sum(row[column] is True for row in selected_pressures),
                    "regain_no": sum(row[column] is False for row in selected_pressures),
                    "regain_unknown": sum(math.isnan(row[column]) for row in selected_pressures),
                    "target_position_known": sum(
                        isinstance(row["pressed_position"], str) for row in selected_pressures
                    ),
                }
            )

    # An independent Stage 1 count table is the integration oracle for event inclusion.
    stage1 = pd.read_csv(DERIVED / "coverage.csv")
    expected = stage1.loc[
        (stage1.competition_id == COMPETITION_ID) & (stage1.season_id == SEASON_ID)
    ].iloc[0]
    column_map = {
        "Corner": "corners",
        "Free Kick": "free_kicks",
        "Throw-in": "throw_ins",
        "Goal Kick": "goal_kicks",
        "Pressure": "pressures",
    }
    for row in count_rows:
        if row["scope"] == "competition_all_teams" and row["events"] != int(
            expected[column_map[row["extractor"]]]
        ):
            raise AssertionError(f"Stage 1/2 event count mismatch: {row}")
    for name, rows in (
        ("setpieces", restart_rows),
        ("pressures", pressure_rows),
        ("counts", count_rows),
        ("setpiece_sensitivity", setpiece_sensitivity),
        ("pressure_sensitivity", pressure_sensitivity),
        ("orientation_audit", orientation_rows),
    ):
        pd.DataFrame(rows).to_csv(output / f"{name}.csv", index=False, na_rep="NaN")
    quality_rows = []
    for name, rows in (("setpieces", restart_rows), ("pressures", pressure_rows)):
        reason_keys = [key for key in rows[0] if key.endswith("reason") or key.endswith("__reason")]
        for key in reason_keys:
            for reason, count in sorted(Counter(str(row[key]) for row in rows).items()):
                quality_rows.append(
                    {
                        "table": name,
                        "field": key,
                        "reason": reason,
                        "events": count,
                        "provenance_id": global_pid,
                    }
                )
    pd.DataFrame(quality_rows).to_csv(output / "data_quality.csv", index=False)
    summary = {
        "source": "StatsBomb Open Data",
        "competition_id": COMPETITION_ID,
        "season_id": SEASON_ID,
        "focus_team_id": FOCUS_TEAM_ID,
        "matches": match_ids,
        "focus_match_ids": focus_matches,
        "setpiece_window_seconds": SETPIECE_WINDOW_SECONDS,
        "setpiece_sensitivity_seconds": SETPIECE_SENSITIVITY_SECONDS,
        "regain_window_seconds": REGAIN_WINDOW_SECONDS,
        "regain_sensitivity_seconds": REGAIN_SENSITIVITY_SECONDS,
        "data_commit": DATA_COMMIT,
        "retrieved_at_utc": manifest["retrieved_at_utc"],
        **identity,
        "provenance_id": global_pid,
        "focus_provenance_id": focus_pid,
        "stage1_count_reconciliation": "PASS",
        "setpiece_rows": len(restart_rows),
        "pressure_rows": len(pressure_rows),
        "warning": "Extraction only. Contact and target identities are event proxies. "
        "No tactical patterns inferred.",
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    lines = [
        "# Stage 2 extraction review",
        "",
        "Source: StatsBomb Open Data. Descriptive counts only; no pattern confidence inferred.",
        "",
        "| Scope | Extractor | Matches | Events | Incomplete / unknown windows | Provenance |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in count_rows:
        lines.append(
            f"| {row['scope']} | {row['extractor']} | {row['matches']} | {row['events']} | "
            f"{row['incomplete_sequences']} | {row['provenance_id']} |"
        )
    lines += [
        "",
        "See the sensitivity CSVs for all 10/15/20-second restart and 3/5/8-second regain counts.",
        "Missing values remain NaN with reasons. First contact is a ball-action proxy, "
        "not verified physical touch.",
        "Pressed-player position requires an unambiguous overlapping related event. "
        "Regains are observed associations, not causal press success.",
        "",
        f"Data commit: `{DATA_COMMIT}`. Retrieved UTC: {manifest['retrieved_at_utc']}.",
        f"Code commit: `{identity['code_commit']}`. Dirty: {identity['code_dirty']}. "
        f"Analytical source SHA-256: `{identity['code_tree_sha256']}`.",
        "All match IDs resolve through the provenance table and summary.json. "
        "Confidence intervals are not applicable to exact census counts.",
        "",
    ]
    (output / "report.md").write_text("\n".join(lines))
    LOGGER.info(
        "Stage 2 completed: %s set pieces; %s pressures; all Stage 1 counts agree",
        len(restart_rows),
        len(pressure_rows),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
