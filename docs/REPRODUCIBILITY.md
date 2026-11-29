# Rebuilding and checking reproducibility

## Inputs and environment

`requirements.lock` uses portable exact package versions rather than local absolute
wheel paths. Run `make setup` on Python 3.11+. Poppler must provide `pdftoppm`.
The acceptance platform is Python 3.13.5 / macOS ARM64; a second interpreter or OS
has not been tested and is not claimed equivalent.

Run `make sources-plan` to see every exact URL and approximate size before any
network download. The committed `source-downloads.json` covers pinned StatsBomb
head/tree metadata, its approximately 1.68 GB archive, the attribution logo, and
all 25 OpenFootball source/licence files. `make fetch-sources` is the explicit
acquisition command. It does no scraping, paid API access, login or network write.
It verifies cached/downloaded SHA256 where declared, validates the JSON commit
pin and retains actual new retrieval times. The archive importer subsequently
checks every retained member's exact Git blob, size and SHA256 against the pinned
nontruncated Git tree. All source bodies stay in ignored `data/raw/`.

The three OpenFootball commit pins and per-file original byte checks are in
`results-sources.json`. The runtime manifest updates retrieval timestamps for
fresh downloads; it never silently reuses the date of an older transfer.

## Complete build

From a clean committed checkout with the environment and source inputs present:

```sh
make all
```

The ordered build verifies environment pins and clean source, imports the archive,
computes the complete downloaded corpus coverage, extracts the selected 380
fixtures, fits both model stages, runs split-half validation, writes all A4 briefs,
builds the complete static dashboard, writes the local two-page draft, and runs
all tests/lint. It never deploys or edits tracked documentation. The current full
coverage report is generated under `data/derived/coverage.md`; updating its
historical committed snapshot is a separate deliberate
`python scripts/coverage_report.py --update-docs` operation.

Source data, derived CSVs, PNGs/PDFs, SQLite and manifests are ignored. Each
analytical stage fails if source changes during its run or an upstream checksum
differs. Presentation applies split-half confidence guards only when the Stage 6
upstream hashes match. Rebuild `make validate report web` after changing source
models; stale diagnostics cannot be silently reused.

## Independent clean-checkout comparison

```sh
make reproduce
```

This creates two clean **local** clones of the exact committed source under
`../work/end-to-end/`, never a remote repository. Cached raw files are hard-linked
to conserve disk; atomic importer replacements leave the other clone's input
inodes unchanged. Both clones use the same locked existing Python environment.
Each runs the entire `make all` pipeline with no network download and its own
empty derived/output directories and provenance database.

Every scientific CSV table under `data/derived/` is then compared with SHA256 over
its exact column names and ordered string cell values, dropping only the
`provenance_id` foreign key. This includes event UUIDs, geometry, assignments,
counts, missing-value reasons, intervals, model diagnostics, sensitivity results,
split-half diagnostics and the seeded audit selection. No rounding tolerance or
numeric cells are discarded to force agreement.

Provenance foreign keys, creation timestamps, SQLite layout and rendered audit
footers legitimately vary per run. Consequently this is **exact analytical-result
reproducibility**, not a false claim that every PDF, PNG, SQLite database or footer
is byte-identical. Each build separately records its binary public asset hashes.
The comparison manifest lists the exclusions, platform, source checksums, table
hashes, row counts and any differences. Any difference fails the command.

Results: `data/derived/reproducibility/verification.json`. Each clone's full
build/test log is retained in the reported scratch directory. The final handover
copies this evidence to the user's outputs folder. A clean source Git history and
MIT licence do not relicense any source data.
