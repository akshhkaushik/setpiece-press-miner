"""Fail before a long rebuild if the local locked software or source prerequisites differ."""

import importlib.metadata
import json
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]


def main() -> None:
    """Verify portable exact version pins, clean source and an available PDF renderer."""
    if sys.version_info < (3, 11):  # noqa: UP036 - explicit runtime prerequisite
        raise SystemExit("Python 3.11+ is required")
    for line in (root / "requirements.lock").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, version = line.split("==")
        if importlib.metadata.version(name) != version:
            raise SystemExit(f"Locked dependency mismatch: {name}; run make setup")
    if not shutil.which("pdftoppm"):
        raise SystemExit("Install Poppler (pdftoppm); see README. No silent image fallback.")
    if subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True):
        raise SystemExit("Commit source before make all")
    needed = [
        "source_metadata/open-data.tar.gz",
        "source_metadata/head.json",
        "source_metadata/tree.json",
        "results/manifest.json",
    ]
    for name in needed:
        if not (root / "data/raw" / name).is_file():
            raise SystemExit(
                "Missing approved offline source: " + name + "; see docs/REPRODUCIBILITY.md"
            )
    print(
        json.dumps(
            {
                "locked_environment": "PASS",
                "python": sys.version.split()[0],
                "source_tree": "CLEAN",
                "network_downloads": False,
            }
        )
    )


if __name__ == "__main__":
    main()
