"""SQLite audit table shared by loads and coverage artifacts."""

import hashlib
import importlib.metadata
import json
import platform
import sqlite3
import subprocess
import uuid
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from spm.config import DATA_COMMIT, ROOT, SOURCE


def utc_now() -> str:
    """Return an explicit UTC timestamp."""
    return datetime.now(UTC).isoformat()


def code_identity(root: Path = ROOT) -> dict[str, Any]:
    """Capture commit, dirty state and a digest of analytical source files."""

    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

    digest = hashlib.sha256()
    paths = sorted(
        [
            *root.glob("src/**/*.py"),
            *root.glob("scripts/*.py"),
            root / "pyproject.toml",
            root / "requirements.lock",
        ]
    )
    for path in paths:
        digest.update(str(path.relative_to(root)).encode())
        digest.update(path.read_bytes())
    return {
        "code_commit": git("rev-parse", "HEAD"),
        "code_dirty": bool(git("status", "--porcelain")),
        "code_tree_sha256": digest.hexdigest(),
    }


def record_provenance(
    database: Path,
    *,
    artifact: str,
    competition_id: int | None,
    season_id: int | None,
    match_ids: list[int],
    retrieved_at_utc: str,
    source_url: str,
    input_sha256: str,
    identity: dict | None = None,
) -> str:
    """Persist one auditable input/artifact scope and return its unique key."""
    database.parent.mkdir(parents=True, exist_ok=True)
    identity = identity or code_identity()
    row = {
        "provenance_id": str(uuid.uuid4()),
        "artifact": artifact,
        "source": SOURCE,
        "competition_id": competition_id,
        "season_id": season_id,
        "match_ids": json.dumps(sorted(match_ids)),
        "data_commit": DATA_COMMIT,
        "retrieved_at_utc": retrieved_at_utc,
        "generated_at_utc": utc_now(),
        **identity,
        "source_url": source_url,
        "input_sha256": input_sha256,
        "library_versions": json.dumps(
            {
                "python": platform.python_version(),
                **{
                    distribution.metadata["Name"]: distribution.version
                    for distribution in importlib.metadata.distributions()
                },
            },
            sort_keys=True,
        ),
    }
    with closing(sqlite3.connect(database)) as connection, connection:
        columns = ", ".join(f"{key} {'INTEGER' if key == 'code_dirty' else 'TEXT'}" for key in row)
        connection.execute(
            f"CREATE TABLE IF NOT EXISTS provenance ({columns}, PRIMARY KEY (provenance_id))"
        )
        names = ", ".join(row)
        placeholders = ", ".join("?" for _ in row)
        connection.execute(
            f"INSERT INTO provenance ({names}) VALUES ({placeholders})", tuple(row.values())
        )
    return row["provenance_id"]
