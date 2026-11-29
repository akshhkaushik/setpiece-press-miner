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
            *root.glob("src/**/*.css"),
            *root.glob("src/**/*.html"),
            *root.glob("src/**/*.js"),
            *root.glob("src/**/*.json"),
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
    match_ids: list[int | str],
    retrieved_at_utc: str,
    source_url: str,
    input_sha256: str,
    identity: dict | None = None,
    source: str = SOURCE,
    data_commit: str = DATA_COMMIT,
) -> str:
    """Persist one auditable input/artifact scope and return its unique key."""
    database.parent.mkdir(parents=True, exist_ok=True)
    identity = identity or code_identity()
    row = {
        "provenance_id": str(uuid.uuid4()),
        "artifact": artifact,
        "source": source,
        "competition_id": competition_id,
        "season_id": season_id,
        "match_ids": json.dumps(sorted(match_ids)),
        "data_commit": data_commit,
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


class AnalysisRun:
    """Audit a clean-code analysis run and its real source-file dependencies."""

    def __init__(self, stage: str, parameters: dict, upstream: list[Path]) -> None:
        from spm.config import COMPETITION_ID, DERIVED, FOCUS_TEAM_ID, RAW, RAW_BASE, SEASON_ID

        self.stage, self.parameters = stage, parameters
        self.identity = code_identity()
        if self.identity["code_dirty"]:
            raise RuntimeError("Commit the analytical code before producing reviewable outputs")
        self.database = DERIVED / "provenance.sqlite"
        self.output = DERIVED / stage
        self.output.mkdir(exist_ok=True)
        self.manifest = json.loads((RAW / "manifest.json").read_text())
        if self.manifest["data_commit"] != DATA_COMMIT:
            raise ValueError("Source data pin differs from the configured commit")
        self.catalog_path = f"data/matches/{COMPETITION_ID}/{SEASON_ID}.json"
        info = self.manifest["files"][self.catalog_path]
        payload = (RAW / info["cache_path"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != info["sha256"]:
            raise ValueError("Source match catalog checksum mismatch")
        self.matches = sorted(json.loads(payload), key=lambda row: row["match_id"])
        self.match_ids = [match["match_id"] for match in self.matches]
        self.team_matches: dict[int, list[int]] = {}
        self.team_names: dict[int, str] = {}
        self.opponents: dict[tuple[int, int], int] = {}
        for match in self.matches:
            sides = [match[side] for side in ("home_team", "away_team")]
            ids = [sides[i][f"{side}_id"] for i, side in enumerate(("home_team", "away_team"))]
            for i, side in enumerate(("home_team", "away_team")):
                self.team_matches.setdefault(ids[i], []).append(match["match_id"])
                self.team_names[ids[i]] = sides[i][f"{side}_name"]
                self.opponents[(match["match_id"], ids[i])] = ids[1 - i]
        self.focus_team_id = FOCUS_TEAM_ID
        self.competition_id, self.season_id, self.source_url = COMPETITION_ID, SEASON_ID, RAW_BASE
        self.upstream = {
            str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in upstream
        }
        self.run_id = str(uuid.uuid4())
        self.scopes: dict[tuple, str] = {}
        self.artifacts: dict[str, dict] = {}
        self.metadata = {
            "run_id": self.run_id,
            "stage": stage,
            "status": "RUNNING",
            "source": SOURCE,
            "data_commit": DATA_COMMIT,
            "retrieved_at_utc": self.manifest["retrieved_at_utc"],
            **self.identity,
            "parameters": parameters,
            "upstream_sha256": self.upstream,
            "synthetic_analytical_rows": 0,
            "match_ids": self.match_ids,
            "focus_match_ids": self.team_matches[FOCUS_TEAM_ID],
        }
        self._save_metadata()

    def _save_metadata(self) -> None:
        (self.output / "run.json").write_text(json.dumps(self.metadata, indent=2) + "\n")
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS analysis_runs "
                "(run_id TEXT PRIMARY KEY, stage TEXT, metadata_json TEXT)"
            )
            connection.execute(
                "INSERT OR REPLACE INTO analysis_runs VALUES (?, ?, ?)",
                (self.run_id, self.stage, json.dumps(self.metadata, sort_keys=True)),
            )

    def scope(
        self, artifact: str, *, team_id: int | None = None, match_ids: list[int] | None = None
    ) -> str:
        """Resolve a complete analytical scope without inventing match membership."""
        mids = sorted(
            match_ids
            if match_ids is not None
            else self.team_matches[team_id]
            if team_id is not None
            else self.match_ids
        )
        key = (artifact, tuple(mids))
        if key not in self.scopes:
            hashes = {
                self.catalog_path: self.manifest["files"][self.catalog_path]["sha256"],
                **{
                    f"data/events/{mid}.json": self.manifest["files"][f"data/events/{mid}.json"][
                        "sha256"
                    ]
                    for mid in mids
                },
                **self.upstream,
            }
            self.scopes[key] = record_provenance(
                self.database,
                artifact=f"{self.stage}:{artifact}:run={self.run_id}",
                competition_id=self.competition_id,
                season_id=self.season_id,
                match_ids=mids,
                retrieved_at_utc=self.manifest["retrieved_at_utc"],
                source_url=f"{self.source_url}/data/",
                input_sha256=hashlib.sha256(
                    json.dumps(hashes, sort_keys=True).encode()
                ).hexdigest(),
                identity=self.identity,
            )
        return self.scopes[key]

    def record(self, provenance_id: str) -> dict:
        """Read the exact footer/source record for an artifact."""
        with closing(sqlite3.connect(self.database)) as connection:
            connection.row_factory = sqlite3.Row
            return dict(
                connection.execute(
                    "SELECT * FROM provenance WHERE provenance_id=?", (provenance_id,)
                ).fetchone()
            )

    def write_table(self, name: str, frame: Any) -> None:
        """Write a derived table with explicit missing values and provenance keys."""
        if "provenance_id" not in frame.columns:
            raise ValueError(f"{name} has no provenance references")
        path = self.output / f"{name}.csv"
        frame.to_csv(path, index=False, na_rep="NaN")
        self.artifacts[name] = {
            "rows": len(frame),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }

    def complete(self, *, checks: dict) -> None:
        """Mark complete only after all required tables, checks and plots succeed."""
        if code_identity()["code_tree_sha256"] != self.identity["code_tree_sha256"]:
            raise RuntimeError("Analytical source changed during this run; outputs need rebuilding")
        self.metadata.update(
            status="COMPLETE",
            artifacts=self.artifacts,
            checks=checks,
            provenance_ids=list(self.scopes.values()),
            completed_at_utc=utc_now(),
        )
        self._save_metadata()
