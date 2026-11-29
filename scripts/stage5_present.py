"""Build source-backed A4 briefs and the local presentation manifest, without publication."""

import argparse
import hashlib
import json
import logging
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import pandas as pd
from threadpoolctl import threadpool_limits

from spm import config
from spm.data.provenance import AnalysisRun
from spm.report.brief import PresentationData, json_safe, overview_html, write_opposition_pdf
from spm.viz.theme import club_styles, dashboard_styles

LOGGER = logging.getLogger(__name__)


def source_paths(data: PresentationData) -> list[Path]:
    """Complete CSV and source-run dependencies used by the presentation layer."""
    paths = [data.derived / f"stage{stage}/{name}.csv" for stage, name in data.TABLES.values()] + [
        data.derived / "stage3/run.json",
        data.derived / "stage4/run.json",
        data.derived / "stage4/under_pressure_actions.csv",
    ]
    if data.validation is not None:
        paths += [
            data.derived / f"stage6/{name}"
            for name in ("run.json", "cluster_stability.csv", "press_stability.csv")
        ]
    return paths


def save_brief(data, run, team, match_id=None) -> dict:
    """Generate a factual brief, one-page PDF, rendered PNG, and exact evidence JSON."""
    brief = data.brief(team, match_id)
    pid = run.scope("brief", match_ids=brief["match_ids"])
    record = run.record(pid)
    folder = config.ROOT / "outputs" / run.stage
    folder.mkdir(exist_ok=True)
    stem = f"brief_{team}_{match_id if match_id is not None else 'season'}"
    pdf = folder / f"{stem}.pdf"
    write_opposition_pdf(data, brief, record, pdf)
    subprocess.run(
        ["pdftoppm", "-f", "1", "-singlefile", "-r", "144", "-png", str(pdf), str(folder / stem)],
        check=True,
        capture_output=True,
    )
    from pypdf import PdfReader

    reader = PdfReader(pdf)
    if len(reader.pages) != 1:
        raise AssertionError("Opposition brief must be a single A4 page")
    page = reader.pages[0]
    if (
        abs(float(page.mediabox.width) - 595.2756) > 1
        or abs(float(page.mediabox.height) - 841.8898) > 1
    ):
        raise AssertionError("Brief is not A4 portrait")
    body = page.extract_text()
    for mid in brief["match_ids"]:
        if str(mid) not in body:
            raise AssertionError("Real match ID omitted from printed provenance")
    evidence = {
        "brief": json_safe(brief),
        "provenance": record,
        "synthetic_analytical_rows": 0,
        "interval_scope": "ACTUAL_FOCAL_MATCH_BLOCKS_ONLY",
        "source_runs": {str(k): v["run_id"] for k, v in data.runs.items()},
    }
    path = folder / f"{stem}.evidence.json"
    path.write_text(json.dumps(evidence, indent=2, allow_nan=False) + "\n")
    html = folder / f"{stem}.html"
    html.write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta '
        'name="viewport" '
        'content="width=device-width,initial-scale=1">'
        f"<title>{brief['team']} - real-data review</title><style>"
        f"{dashboard_styles()}{club_styles(team)}body{{margin:0;background:#F3F6F9}}main{{max-width:1440px;margin:auto;padding:24px}}</style>"
        f""
        f""
        f""
        f"<main>{overview_html(data, brief, record)}</main></html>"
    )
    files = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (pdf, folder / f"{stem}.png", path, html)
    }
    return {
        "team_id": team,
        "match_id": match_id,
        "scope_reason": "ACTUAL_SINGLE_MATCH" if match_id else "ACTUAL_TEAM_SEASON",
        "match_ids": brief["match_ids"],
        "stem": stem,
        "provenance_id": pid,
        "files_sha256": files,
        "brief": brief,
    }


def main(team=None, match_id=None) -> None:
    """Generate all 20 season briefs, a real known-match example and dashboard lineage."""
    data = PresentationData()
    requested = team is not None
    stage = "stage5_requested" if requested else "stage5"
    run = AnalysisRun(
        stage,
        {
            "design": "coach-opposition-desk",
            "font": "DejaVu Sans",
            "brief_scope": "focal real match blocks",
            "analytical_code_commit": data.runs[4]["code_commit"],
            "bootstrap_replicates": config.BOOTSTRAP_REPLICATES,
            "interval_level": config.INTERVAL_LEVEL,
            "synthetic_observations": False,
            "requested_team": team,
            "requested_match": match_id,
        },
        source_paths(data),
    )
    records = {}
    briefs = []
    evidence = []
    teams = [team] if requested else sorted(data.team_names)
    with threadpool_limits(limits=1):
        for club in teams:
            info = save_brief(data, run, club, match_id if requested else None)
            briefs.append({k: v for k, v in info.items() if k != "brief"})
            records[str(club)] = run.record(run.scope("dashboard_plots", team_id=club))
            for section, key in [
                ("how_to_attack", "attack_claims"),
                ("their_attack", "their_attack_claims"),
            ]:
                for rank, claim in enumerate(info["brief"][key], 1):
                    evidence.append(
                        {
                            "team_id": club,
                            "match_id": match_id if requested else float("nan"),
                            "match_scope_reason": "ONE_ACTUAL_MATCH"
                            if match_id is not None
                            else "ACTUAL_TEAM_SEASON",
                            "section": section,
                            "rank": rank,
                            "statement": claim["statement"],
                            "n": claim["n"],
                            "confidence": claim["confidence"],
                            "event_ids": json.dumps(claim["event_ids"]),
                            "source_provenance_id": claim["source_provenance_id"],
                            "source_reason": "NO_ELIGIBLE_COHORT"
                            if claim["source_provenance_id"] is None
                            else "RECORDED_SOURCE_COHORT",
                            "provenance_id": info["provenance_id"],
                        }
                    )
            LOGGER.info("Generated real A4 brief: %s", data.team_names[club])
        if not requested:
            info = save_brief(data, run, config.FOCUS_TEAM_ID, config.KNOWN_MATCH_AUDIT_ID)
            briefs.append({k: v for k, v in info.items() if k != "brief"})
    comparison = run.record(run.scope("competition_comparison"))
    presentation = {
        "run_id": run.run_id,
        "render_identity": run.identity,
        "source_runs": {str(k): v["run_id"] for k, v in data.runs.items()},
        "analytical_code_commit": data.runs[4]["code_commit"],
        "team_records": records,
        "comparison_record": comparison,
        "briefs": briefs,
        "synthetic_analytical_rows": 0,
    }
    path = run.output / "presentation.json"
    path.write_text(json.dumps(presentation, indent=2) + "\n")
    run.artifacts["presentation"] = {
        "path": "presentation.json",
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    run.write_table("brief_claims", pd.DataFrame(evidence))
    run.metadata["brief_outputs"] = briefs
    run.complete(
        checks={
            "a4_single_page_verified": True,
            "full_match_ids_printed": True,
            "brief_count": len(briefs),
            "synthetic_analytical_rows": 0,
            "all_claims_numerically_templated": True,
        }
    )
    LOGGER.info("Stage 5 complete: %s actual-scope briefs", len(briefs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--team", type=int)
    parser.add_argument("--match-id", type=int)
    args = parser.parse_args()
    if args.match_id is not None and args.team is None:
        parser.error("--match-id requires --team")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main(args.team, args.match_id)
