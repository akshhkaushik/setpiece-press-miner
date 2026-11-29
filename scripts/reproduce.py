"""Rebuild two frozen local checkouts and compare all scientific CSV cells and source scopes."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT_COLUMNS = {"provenance_id", "source_provenance_id"}


def sha(path: Path) -> str:
    """Hash exact bytes for the immutable build/checkpoint ledger."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(root: Path, *args: str) -> str:
    """Read local Git state without invoking a shell or contacting a remote."""
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def provenance_keys(root: Path) -> dict[str, str]:
    """Normalise random foreign keys to their actual source, match, code and software scope.

    Run IDs and generated times are not scientific data. Input file byte hashes
    remain separately audited: derived CSV byte hashes include those random IDs.
    Actual event UUIDs, fixture IDs, numbers, reasons and row order are untouched.
    """
    database = root / "data/derived/provenance.sqlite"
    fields = (
        "artifact",
        "source",
        "competition_id",
        "season_id",
        "match_ids",
        "data_commit",
        "retrieved_at_utc",
        "code_commit",
        "code_tree_sha256",
        "source_url",
        "library_versions",
    )
    result = {}
    with closing(sqlite3.connect(f"file:{database}?mode=ro", uri=True)) as connection:
        for row in connection.execute(
            "SELECT provenance_id," + ",".join(fields) + " FROM provenance"
        ):
            record = dict(zip(fields, row[1:], strict=True))
            record["artifact"] = record["artifact"].split(":run=", 1)[0]
            for key in ("match_ids", "library_versions"):
                record[key] = json.loads(record[key])
            result[row[0]] = hashlib.sha256(
                json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
    return result


def analytical_hashes(root: Path) -> dict:
    """Hash ordered result cells; compare audit keys by scope, never truncate long UUID cohorts."""
    csv.field_size_limit(sys.maxsize)
    scopes = provenance_keys(root)
    result = {}
    for path in sorted((root / "data/derived").rglob("*.csv")):
        with path.open(newline="") as stream:
            reader = csv.DictReader(stream)
            columns = reader.fieldnames
            digest = hashlib.sha256(json.dumps(columns, separators=(",", ":")).encode())
            rows = 0
            for row in reader:
                values = []
                for column in columns:
                    value = row[column]
                    if column in AUDIT_COLUMNS and value not in ("", "NaN"):
                        if value not in scopes:
                            raise ValueError(f"Unresolved audit foreign key in {path}: {column}")
                        value = "SOURCE_SCOPE_SHA256:" + scopes[value]
                    values.append(value)
                digest.update(
                    json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode() + b"\n"
                )
                rows += 1
        result[str(path.relative_to(root / "data/derived"))] = {
            "sha256": digest.hexdigest(),
            "rows": rows,
            "columns": columns,
        }
    return result


def main() -> None:
    """Freeze the tested commit and resume only verified completed build checkpoints."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume-workspace", type=Path)
    parser.add_argument("--commit", help="Explicit committed pipeline snapshot; defaults to HEAD")
    args = parser.parse_args()
    if git(ROOT, "status", "--porcelain"):
        raise SystemExit("Commit source before reproducibility validation")
    commit = git(ROOT, "rev-parse", (args.commit or "HEAD") + "^{commit}")
    driver_commit = git(ROOT, "rev-parse", "HEAD")
    workspace = args.resume_workspace
    if workspace is None:
        workspace = (
            ROOT.parent
            / "work/end-to-end"
            / ("repro-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ"))
        )
        workspace.mkdir(parents=True, exist_ok=False)
    else:
        workspace = workspace.resolve(strict=True)
    hashes, releases = [], []
    for name in ("first", "second"):
        target, log_path, receipt = (
            workspace / name,
            workspace / (name + ".log"),
            workspace / (name + "-build.json"),
        )
        if target.exists():
            if not receipt.exists():
                raise SystemExit(
                    "Existing checkout has no verified successful-build receipt: " + str(target)
                )
            saved = json.loads(receipt.read_text())
            if (
                saved["pipeline_exit_code"] != 0
                or saved["code_commit"] != commit
                or saved["log_sha256"] != sha(log_path)
            ):
                raise SystemExit("Build checkpoint does not match the requested immutable snapshot")
            if git(target, "rev-parse", "HEAD") != commit or git(target, "status", "--porcelain"):
                raise SystemExit("Completed checkout has changed")
            if (
                sha(target / "data/derived/season_web/public_assets.json")
                != saved["public_manifest_sha256"]
            ):
                raise SystemExit("Completed publication manifest has changed")
            print(f"Resuming verified {name} build at {commit}", flush=True)
        else:
            subprocess.run(["git", "clone", "--no-local", str(ROOT), str(target)], check=True)
            subprocess.run(["git", "-C", str(target), "checkout", "--detach", commit], check=True)
            (target / "data").mkdir(exist_ok=True)
            shutil.copytree(ROOT / "data/raw", target / "data/raw", copy_function=os.link)
            (target / ".venv").symlink_to(ROOT / ".venv", target_is_directory=True)
            with log_path.open("w") as log:
                process = subprocess.Popen(
                    ["make", "all"], cwd=target, stdout=log, stderr=subprocess.STDOUT
                )
                print(f"Started {name} clean-clone rebuild; log={log.name}", flush=True)
                exit_code = process.wait()
            if exit_code:
                raise SystemExit("Clean-clone rebuild failed: " + str(log_path))
            receipt.write_text(
                json.dumps(
                    {
                        "pipeline_exit_code": 0,
                        "code_commit": commit,
                        "log_sha256": sha(log_path),
                        "public_manifest_sha256": sha(
                            target / "data/derived/season_web/public_assets.json"
                        ),
                    },
                    indent=2,
                )
                + "\n"
            )
        hashes.append(analytical_hashes(target))
        releases.append(json.loads((target / "data/derived/season_web/release.json").read_text()))
    differences = sorted(
        k for k in set(hashes[0]) | set(hashes[1]) if hashes[0].get(k) != hashes[1].get(k)
    )
    output = ROOT / "data/derived/reproducibility"
    output.mkdir(exist_ok=True)
    report = {
        "status": "PASS" if not differences else "FAIL",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "code_commit": commit,
        "comparison_driver_commit": driver_commit,
        "comparison_driver_sha256": sha(Path(__file__)),
        "clean_local_clones": 2,
        "network_downloads": False,
        "environment": (
            "Same locked existing Python environment, macOS ARM64; no cross-platform claim."
        ),
        "comparison": (
            "Exact scientific CSV columns and ordered cells; random "
            "audit foreign keys normalised to verified source/match/code/software "
            "scopes."
        ),
        "normalised_audit_columns": sorted(AUDIT_COLUMNS),
        "excluded_columns": [],
        "audit_metadata": (
            "Audit UUIDs, generated times, SQLite layout and "
            "printed provenance footers remain run-specific; binary identity is not "
            "claimed."
        ),
        "different_tables": differences,
        "first": hashes[0],
        "second": hashes[1],
        "public_releases": releases,
        "logs": [str(workspace / (name + ".log")) for name in ("first", "second")],
        "source_manifest_sha256": sha(ROOT / "data/raw/manifest.json"),
        "results_manifest_sha256": sha(ROOT / "data/raw/results/manifest.json"),
    }
    (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {"status": report["status"], "tables": len(hashes[0]), "differences": differences},
            indent=2,
        )
    )
    if differences:
        raise SystemExit("Scientific result or source-scope hashes differ; inspect the report")


if __name__ == "__main__":
    main()
