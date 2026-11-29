"""Extend the verified static research site with real, pinned ten-season result censuses."""

import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from spm import config
from spm.data.loader import read_results_archive, result_club_name_key
from spm.data.provenance import code_identity, record_provenance, utc_now
from spm.report.brief import PresentationData
from spm.report.history import player_census, season_census, source_reconciliation


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")


def main():
    identity = code_identity()
    if identity["code_dirty"]:
        raise RuntimeError("Commit source before producing reviewable results")
    out = config.ROOT / "outputs/club_web"
    templates = config.ROOT / "src/spm/report/templates"
    inherited = json.loads((config.DERIVED / "club_web/public_assets.json").read_text())
    for name, asset in inherited.items():
        if name.startswith("results/") or name in {
            "index.html",
            "site.js",
            "site.css",
            "data/history-index.json",
            "data/actors-2015-16.json",
            "data/reconciliation.json",
            "data/validation.json",
        }:
            continue
        if sha(out / name) != asset["sha256"]:
            raise ValueError("Original analytical asset changed: " + name)
    origin = json.loads((config.DERIVED / "club_web/run.json").read_text())
    registry = json.loads((templates / "history_clubs.json").read_text())
    clubs = registry["clubs"]
    raw = config.RAW / "results"
    datasets, manifest = read_results_archive(raw)
    index = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        **identity,
        "clubs": list(clubs.values()),
        "seasons": [],
        "synthetic_observations": False,
        "window": "2015/16–2024/25",
        "last_five": "2020/21–2024/25",
        "score_definition": (
            "Reported final match score before penalties. Extra time included where provided. "
            "Text qualifiers can be incomplete; not a verified 90-minute score census."
        ),
        "ci_unavailable_reason": "NOT_APPLICABLE_DESCRIPTIVE_CENSUS",
        "analytical_figure_code": origin["code_commit"],
        "analytical_data_commit": config.DATA_COMMIT,
        "event_coverage": [],
    }
    for dataset in datasets:
        source = dataset["source"]
        matches, totals = season_census(dataset, clubs)
        pid = record_provenance(
            config.DERIVED / "provenance.sqlite",
            artifact=f"results:{dataset['competition']}:{dataset['season']}",
            competition_id=None,
            season_id=None,
            match_ids=[m["ref"] for m in matches],
            retrieved_at_utc=source["retrieved_at_utc"],
            source_url=source["url"],
            input_sha256=source["sha256"],
            identity=identity,
            source="OpenFootball CC0 results (" + source["repo"] + ")",
            data_commit=source["commit"],
        )
        meta = {
            "competition": dataset["competition"],
            "season": dataset["season"],
            "matches": len(matches),
            "totals": totals,
            "file": f"results/{dataset['competition']}-{dataset['season']}.json",
            "source": {
                key: source[key]
                for key in (
                    "repo",
                    "commit",
                    "path",
                    "url",
                    "retrieved_at_utc",
                    "sha256",
                    "git_blob",
                )
            },
            "provenance_id": pid,
        }
        index["seasons"].append(meta)
        write(out / meta["file"], {"matches": matches, "provenance_id": pid})
    # Verify each cached event catalog against its original source manifest. These
    # are availability counts, never new pressing/set-piece estimates.
    sb_manifest = json.loads((config.RAW / "manifest.json").read_text())
    names = {result_club_name_key(c["name"]): str(c["id"]) for c in clubs.values()}
    for c in clubs.values():
        for alias in c["aliases"]:
            names[result_club_name_key(alias)] = str(c["id"])
    for comp in json.loads((config.RAW / "competitions.json").read_text()):
        if comp["competition_id"] not in (11, 16) or "/" not in comp["season_name"]:
            continue
        year = int(comp["season_name"].split("/")[0])
        if not 2015 <= year <= 2024:
            continue
        rel = f"data/matches/{comp['competition_id']}/{comp['season_id']}.json"
        info = sb_manifest["files"][rel]
        path = config.RAW / info["cache_path"]
        if sha(path) != info["sha256"]:
            raise ValueError("Event catalog checksum mismatch")
        rows = json.loads(path.read_text())
        counts = {}
        for row in rows:
            for side in ("home", "away"):
                key = result_club_name_key(row[f"{side}_team"][f"{side}_team_name"])
                if key in names:
                    counts[names[key]] = counts.get(names[key], 0) + 1
        index["event_coverage"].append(
            {
                "competition": "laliga" if comp["competition_id"] == 11 else "ucl",
                "season": f"{year}-{str(year + 1)[2:]}",
                "catalog_matches": len(rows),
                "by_club": counts,
                "source_url": config.RAW_BASE + "/" + rel,
                "data_commit": config.DATA_COMMIT,
                "sha256": info["sha256"],
                "retrieved_at_utc": info["retrieved_at_utc"],
                "pattern_confidence": "NOT_ESTIMATED_AVAILABILITY_ONLY",
            }
        )
    data = PresentationData()
    if data.validation is None:
        raise ValueError("Build Stage 6 validation before the completed public release")
    import sqlite3
    from contextlib import closing

    from spm.report.brief import json_safe

    validation_run = json.loads((config.DERIVED / "stage6/run.json").read_text())
    public_validation = {
        "scope": "La Liga 2015/16 only",
        "code_commit": validation_run["code_commit"],
        "data_commit": config.DATA_COMMIT,
        "summary": json.loads((config.DERIVED / "stage6/summary.json").read_text()),
        "clusters": json_safe(data.validation["cluster_stability"].to_dict("records")),
        "press": json_safe(data.validation["press_stability"].to_dict("records")),
        "records": {},
    }
    pids = set(data.validation["cluster_stability"].provenance_id)
    pids |= set(data.validation["press_stability"].provenance_id)
    with closing(sqlite3.connect(config.DERIVED / "provenance.sqlite")) as connection:
        connection.row_factory = sqlite3.Row
        for pid in sorted(pids):
            record = dict(
                connection.execute(
                    "SELECT * FROM provenance WHERE provenance_id=?", (pid,)
                ).fetchone()
            )
            public_validation["records"][pid] = {
                k: record[k]
                for k in (
                    "source",
                    "competition_id",
                    "season_id",
                    "match_ids",
                    "data_commit",
                    "retrieved_at_utc",
                    "code_commit",
                    "provenance_id",
                    "input_sha256",
                )
            }
    write(out / "data/validation.json", public_validation)
    index["validation"] = {"file": "data/validation.json", "run_id": validation_run["run_id"]}
    actors = {str(team): player_census(data, team) for team in data.team_names}
    catalog = sb_manifest["files"]["data/matches/11/27.json"]
    actor_provenance = {}
    for team in data.team_names:
        match_ids = sorted(data.scope_matches(team))
        pid = record_provenance(
            config.DERIVED / "provenance.sqlite",
            artifact=f"recorded_player_counts:laliga:2015-16:{team}",
            competition_id=11,
            season_id=27,
            match_ids=match_ids,
            retrieved_at_utc=catalog["retrieved_at_utc"],
            source_url=config.RAW_BASE + "/data/matches/11/27.json",
            input_sha256=catalog["sha256"],
            identity=identity,
        )
        actor_provenance[str(team)] = {"provenance_id": pid, "match_ids": match_ids}
    write(
        out / "data/actors-2015-16.json",
        {
            "competition": "laliga",
            "season": "2015-16",
            "clubs": actors,
            "provenance": actor_provenance,
            **identity,
            "data_commit": config.DATA_COMMIT,
            "retrieved_at_utc": catalog["retrieved_at_utc"],
            "upstream_sha256": {
                f"stage{stage}/{name}.csv": sha(config.DERIVED / f"stage{stage}/{name}.csv")
                for stage, name in (data.TABLES["pressures"], data.TABLES["features"])
            },
            "upstream_runs": {str(k): v["run_id"] for k, v in data.runs.items()},
            "measure": (
                "Recorded event volume; no minutes adjustment, player ability "
                "or current squad claim"
            ),
            "ci_unavailable_reason": "NOT_APPLICABLE_DESCRIPTIVE_CENSUS",
        },
    )
    reconciliation = source_reconciliation(datasets, raw, manifest)
    write(out / "data/reconciliation.json", reconciliation)
    write(out / "data/history-index.json", index)
    for source, dest in [
        ("club_web.html", "index.html"),
        ("club_web.css", "site.css"),
        ("club_web.js", "site.js"),
    ]:
        shutil.copy2(templates / source, out / dest)
    assets = {
        str(p.relative_to(out)): {"sha256": sha(p), "bytes": p.stat().st_size}
        for p in sorted(out.rglob("*"))
        if p.is_file() and ".vercel" not in p.parts
    }
    derived = config.DERIVED / "season_web"
    write(derived / "public_assets.json", assets)
    release = {
        "status": "COMPLETE",
        **identity,
        "generated_at_utc": utc_now(),
        "results_matches": sum(d["matches"] for d in index["seasons"]),
        "result_datasets": len(datasets),
        "clubs": len(clubs),
        "source_files": len(manifest["files"]),
        "reconciled_export_records": len(reconciliation),
        "analytical_figure_code": origin["code_commit"],
        "public_files": len(assets),
        "public_bytes": sum(a["bytes"] for a in assets.values()),
        "source_manifest_sha256": sha(raw / "manifest.json"),
        "public_manifest_sha256": sha(derived / "public_assets.json"),
        "synthetic_observations": False,
    }
    write(derived / "release.json", release)
    print(json.dumps(release, indent=2))


if __name__ == "__main__":
    main()
