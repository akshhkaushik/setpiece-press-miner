"""Import only approved Stage 1 files from an already downloaded pinned archive."""

import gzip
import hashlib
import json
import logging
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from spm.config import ARCHIVE_URL, DATA_COMMIT, RAW  # noqa: E402
from spm.data.validate import SchemaError, decode_json  # noqa: E402

LOGGER = logging.getLogger(__name__)


def main() -> None:
    """Stream safe archive members and verify Git blobs against pinned inventory."""
    archive = RAW / "source_metadata/open-data.tar.gz"
    if not archive.exists():
        raise SystemExit(
            f"Download required first: {ARCHIVE_URL} (estimated 1-3 GB). "
            f"Save to {archive}; see README. No automatic network access."
        )
    tree = decode_json((RAW / "source_metadata/tree.json").read_bytes())
    head = decode_json((RAW / "source_metadata/head.json").read_bytes())
    if tree["truncated"] or tree["sha"] != DATA_COMMIT or head["sha"] != DATA_COMMIT:
        raise SchemaError("Inventory is truncated or not at the pinned commit")
    inventory = {row["path"]: row for row in tree["tree"] if row["type"] == "blob"}
    selected = {
        path
        for path in inventory
        if (
            path == "data/competitions.json"
            or path.startswith("data/matches/")
            or path.startswith("data/events/")
            or path.startswith("data/lineups/")
            or path in ("README.md", "LICENSE.pdf")
        )
    }
    stamp = datetime.fromtimestamp(archive.stat().st_mtime, UTC).isoformat()
    manifest = {
        "data_commit": DATA_COMMIT,
        "archive_url": ARCHIVE_URL,
        "retrieved_at_utc": stamp,
        "archive_bytes": archive.stat().st_size,
        "files": {},
    }
    prefix = f"open-data-{DATA_COMMIT}/"
    with tarfile.open(archive, "r|gz") as stream:
        for member in stream:
            if not member.isfile() or not member.name.startswith(prefix):
                continue
            relative = member.name[len(prefix) :]
            if relative not in selected:
                continue
            payload = stream.extractfile(member).read()
            info = inventory[relative]
            blob = hashlib.sha1(f"blob {len(payload)}\0".encode() + payload).hexdigest()
            if blob != info["sha"] or len(payload) != info["size"]:
                raise SchemaError(f"Archive member mismatch: {relative}")
            if relative.startswith("data/events/"):
                cache_path = relative.removeprefix("data/") + ".gz"
                stored = gzip.compress(payload, compresslevel=1, mtime=0)
            elif relative.startswith("data/"):
                cache_path = relative.removeprefix("data/")
                stored = payload
            else:
                cache_path = f"source_metadata/{relative}"
                stored = payload
            target = RAW / cache_path
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(target.suffix + ".tmp")
            temporary.write_bytes(stored)
            temporary.replace(target)
            manifest["files"][relative] = {
                "cache_path": cache_path,
                "bytes": len(payload),
                "git_blob": blob,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "retrieved_at_utc": stamp,
            }
            if len(manifest["files"]) % 500 == 0:
                LOGGER.info("Imported and verified %s files", len(manifest["files"]))
    if set(manifest["files"]) != selected:
        raise SchemaError("Archive missing expected files")
    temporary = RAW / "manifest.json.tmp"
    temporary.write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    temporary.replace(RAW / "manifest.json")
    LOGGER.info("Verified and installed %s files; 360 frames not extracted", len(selected))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
