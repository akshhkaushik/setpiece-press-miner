"""Run the full pipeline in two clean local clones and compare exact scientific CSV content."""

import csv
import hashlib
import json
import os
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_COLUMNS = {"provenance_id"}


def analytical_hashes(root: Path) -> dict:
    """Hash every result cell and its order; exclude only the run-specific audit foreign key."""
    result = {}
    for path in sorted((root / "data/derived").rglob("*.csv")):
        if "test_" in str(path):
            continue
        with path.open(newline="") as stream:
            reader = csv.DictReader(stream)
            columns = [c for c in reader.fieldnames if c not in EXCLUDED_COLUMNS]
            digest = hashlib.sha256(json.dumps(columns, separators=(",", ":")).encode())
            rows = 0
            for row in reader:
                digest.update(
                    json.dumps(
                        [row[c] for c in columns], ensure_ascii=False, separators=(",", ":")
                    ).encode()
                    + b"\n"
                )
                rows += 1
        result[str(path.relative_to(root / "data/derived"))] = {
            "sha256": digest.hexdigest(),
            "rows": rows,
            "columns": columns,
        }
    return result


def main() -> None:
    """Use the exact pinned local source bytes and locked existing environment, without network."""
    if subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain"], text=True):
        raise SystemExit("Commit source before reproducibility validation")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    workspace = ROOT.parent / "work/end-to-end" / ("repro-" + stamp)
    workspace.mkdir(parents=True, exist_ok=False)
    hashes, releases = [], []
    for name in ("first", "second"):
        target = workspace / name
        subprocess.run(["git", "clone", "--no-local", str(ROOT), str(target)], check=True)
        # Hard-linked cached input bytes conserve disk. The importer writes new
        # files via atomic replacement; it cannot alter the other clone's inode.
        (target / "data").mkdir(exist_ok=True)
        shutil.copytree(ROOT / "data/raw", target / "data/raw", copy_function=os.link)
        (target / ".venv").symlink_to(ROOT / ".venv", target_is_directory=True)
        with (workspace / (name + ".log")).open("w") as log:
            process = subprocess.Popen(
                ["make", "all"], cwd=target, stdout=log, stderr=subprocess.STDOUT
            )
            print(f"Started {name} clean-clone rebuild; log={log.name}", flush=True)
            if process.wait():
                raise SystemExit(f"Clean-clone rebuild failed: {log.name}")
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
        "code_commit": subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True
        ).strip(),
        "clean_local_clones": 2,
        "network_downloads": False,
        "environment": (
            "Same locked Python environment; macOS ARM64. This is not a cross-platform claim."
        ),
        "comparison": (
            "Exact column and row-order scientific CSV cell hashes; only provenance_id excluded."
        ),
        "audit_metadata": (
            "UUIDs, creation timestamps, SQLite files, PDF/SVG audit footers and "
            "binary hashes remain run-specific and are not claimed byte-identical."
        ),
        "excluded_columns": sorted(EXCLUDED_COLUMNS),
        "different_tables": differences,
        "first": hashes[0],
        "second": hashes[1],
        "public_releases": releases,
        "logs": [str(workspace / (n + ".log")) for n in ("first", "second")],
        "source_manifest_sha256": hashlib.sha256(
            (ROOT / "data/raw/manifest.json").read_bytes()
        ).hexdigest(),
        "results_manifest_sha256": hashlib.sha256(
            (ROOT / "data/raw/results/manifest.json").read_bytes()
        ).hexdigest(),
    }
    (output / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
    print(
        json.dumps(
            {"status": report["status"], "tables": len(hashes[0]), "differences": differences},
            indent=2,
        )
    )
    if differences:
        raise SystemExit("Scientific result hashes differ; inspect the report")


if __name__ == "__main__":
    main()
