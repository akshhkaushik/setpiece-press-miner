# setpiece-press-miner

A local football-analysis portfolio project for coaches and analysts: explainable
set-piece routines, defensive weaknesses, pressing and post-regain outcomes.

**Stage 1 only.** Coverage, a validated event loader and provenance are implemented.
Tactical extraction, models, plots, PDF briefs and the dashboard require approval
in subsequent stages. No tactical patterns or performance claims exist yet.

## Run locally

Python 3.11+ is required; the initial run uses Python 3.13.5 on macOS ARM64.

```sh
make setup
make test lint
make data
```

`make data` is offline: it imports an already downloaded pinned archive and builds
the coverage report. It fails with the URL and size estimate if the archive is
absent. Review the data terms before obtaining any data. No scraping, private
API, login, remote publishing or model service is used.

For a fresh local checkout, announce these URLs/sizes to the operator first:

* `https://api.github.com/repos/statsbomb/open-data/commits/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`
  (~10 KB), saved as `data/raw/source_metadata/head.json`.
* `https://api.github.com/repos/statsbomb/open-data/git/trees/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb?recursive=1`
  (~2.6 MB), saved as `data/raw/source_metadata/tree.json`.
* `https://codeload.github.com/statsbomb/open-data/tar.gz/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`
  (estimated 1–3 GB compressed), saved as `data/raw/source_metadata/open-data.tar.gz`.

Use an ordinary HTTP downloader for these exact resources. The archive importer
checks every retained file against the pinned Git blob hash and size, stores
events as lossless `.json.gz`, and retains matches, lineups and source terms.
360 frame files are counted from the Git inventory but not extracted in Stage 1.
The archive itself contains those files; there is no claim that they were absent
from the network transfer. Raw and derived data stay gitignored.

The requested Make targets exist. `features`, `mine`, `report`, `dash` and `all`
exit explicitly with a stage-gate message; they do not pretend to work.
Full clean-clone, byte-identical analysis reproducibility is a Stage 6 deliverable.

## Outputs and verification

* `docs/DATA_SOURCES.md`: exact terms, live-layout findings and generated coverage.
* `data/derived/coverage.csv`, `team_coverage.csv`, `match_coverage.csv`,
  `field_coverage.csv`, `coverage.md`, `coverage_summary.json`.
* `data/derived/unlinked_event_coverage.csv` and `annotation_anomalies.csv`: explicit
  missing match-catalog linkage and invalid recorded durations.
* `data/derived/provenance.sqlite`: table `provenance`, referenced by every coverage row.
* `data/raw/manifest.json`: per-input SHA-256, Git blob, retrieval time and cache path.
* `make test`: labelled synthetic unit fixtures only; terminal and XML test coverage.
* `make lint`: ruff lint and formatting checks, suitable for a local CI-style run.

To load an audited match:

```python
from spm.config import RAW, DERIVED
from spm.data.loader import EventLoader

# Supply IDs from match_coverage.csv, not invented IDs.
loader = EventLoader(RAW, DERIVED / "provenance.sqlite")
# frame = loader.load_events(match_id, competition_id, season_id)
```

Missing optional fields produce `NaN` and `__reason` columns. Raw event JSON is
the source of truth. Sparse boolean flags and missing pass outcomes are not
silently filled. Malformed present fields, duplicate event IDs and corrupt
cached inputs fail loudly.

## Limits and attribution

Source: **StatsBomb Open Data**. See [terms and coverage](docs/DATA_SOURCES.md),
[license notes](LICENSE_NOTES.md) and [limitations](docs/LIMITATIONS.md).
Open-data availability is selective and is not automatically a complete league
season. No tracking data is present. 360 coverage is partial and file presence
does not establish usable visibility for an individual event.

Published analysis requires StatsBomb source credit and logo. The data license
has additional redistribution and commercial-use restrictions. This local code
has no chosen open-source license until the owner confirms one. Do not assume
the data and code have the same license. Screenshots, worked tactical examples
and the Monday coaching workflow will be added only after approved analysis.
