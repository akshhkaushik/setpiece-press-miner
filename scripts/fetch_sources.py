"""Print the complete pinned download plan; fetch only when explicitly invoked with --download."""

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from spm import config
from spm.data.provenance import utc_now


def main() -> None:
    """Acquire free source files without scraping, credentials or implicit background requests."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    plan = json.loads((config.ROOT / "docs/source-downloads.json").read_text())
    if not args.download:
        print(json.dumps(plan, indent=2))
        print("Read docs/DATA_SOURCES.md first. Then explicitly run make fetch-sources.")
        return
    retrieved = {}
    for entry in plan["files"]:
        path = config.RAW / entry["cache_path"]
        if path.exists():
            if (
                entry.get("sha256")
                and hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]
            ):
                raise ValueError("Cached source hash mismatch: " + str(path))
            continue
        print(
            f"Download {entry['url']} ; approximately {entry['approximate_bytes']} bytes",
            flush=True,
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".download")
        digest = hashlib.sha256()
        with (
            urllib.request.urlopen(entry["url"], timeout=120) as response,
            temporary.open("wb") as output,
        ):
            while chunk := response.read(1024 * 1024):
                digest.update(chunk)
                output.write(chunk)
        if entry.get("sha256") and digest.hexdigest() != entry["sha256"]:
            raise ValueError("Downloaded source hash mismatch: " + entry["url"])
        temporary.replace(path)
        retrieved[entry["cache_path"]] = utc_now()
    for name in ("head.json", "tree.json"):
        content = json.loads((config.RAW / "source_metadata" / name).read_text())
        if content["sha"] != config.DATA_COMMIT or content.get("truncated", False):
            raise ValueError("Source inventory commit mismatch or truncation")
    path = config.RAW / "results/manifest.json"
    manifest = (
        json.loads(path.read_text())
        if path.exists()
        else json.loads((config.ROOT / "docs/results-sources.json").read_text())
    )
    for entry in manifest["files"]:
        key = "results/" + entry["cache_path"]
        if key in retrieved:
            entry["retrieved_at_utc"] = retrieved[key]
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(
        "Pinned source inputs are present. Run make all; the importer verifies "
        "every retained Git blob."
    )


if __name__ == "__main__":
    main()
