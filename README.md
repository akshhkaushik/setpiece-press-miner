# setpiece-press-miner

A local football-analysis portfolio project for coaches and analysts: explainable
set-piece routines, defensive weaknesses, pressing and post-regain outcomes.

**Stage 5.** A local opposition-analysis desk and one-page A4 evidence briefs
now use the real 380-match La Liga 2015/16 analytical snapshot. Select any of the
20 clubs, compare delivery-family hypotheses and pressing metrics, inspect
match/event UUIDs and source JSON, and review coverage/missingness. PDF/PNG briefs
are generated for every club; actual match briefs can be requested on demand.
All claims use numerical templates, sample sizes, intervals/reasons and
confidence. Stage 6 stability/video validation and Stage 7 portfolio polish
remain pending. No synthetic football observations enter the analysis.

## Run locally

Python 3.11+ is required; the initial run uses Python 3.13.5 on macOS ARM64.

```sh
make setup
make test lint
make data
make features  # Stage 2 extraction and draft zone diagram
make mine      # Stages 3–4; requires clean committed code and real cache
make report    # Stage 5: 20 club A4 PDFs/PNGs + an actual one-match example
make dash      # local Streamlit desk at http://127.0.0.1:8501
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

`make mine` rebuilds Stage 3 and then Stage 4 from the existing real cache.
It verifies source UUIDs and upstream outcomes, records clean generating commits
and fails if analytical source changes during a run. Tables and review notes are
under data/derived/stage3/ and stage4/; three PNG/SVG examples per stage are under
outputs/stage3/ and stage4/. The SQLite provenance table resolves every scope.
`make report` builds the Stage 5 presentation manifest and actual-scope briefs.
`make dash` binds only to 127.0.0.1 and disables usage telemetry. It needs complete,
unchanged Stage 3–5 snapshots; no sample fallback. `all` remains gated for Stage 6.
Full clean-clone,
byte-identical analysis reproducibility is a Stage 6 deliverable.

## Outputs and verification

* `docs/DATA_SOURCES.md`: exact terms, live-layout findings and generated coverage.
* `data/derived/coverage.csv`, `team_coverage.csv`, `match_coverage.csv`,
  `field_coverage.csv`, `coverage.md`, `coverage_summary.json`.
* `data/derived/unlinked_event_coverage.csv` and `annotation_anomalies.csv`: explicit
  missing match-catalog linkage and invalid recorded durations.
* `data/derived/provenance.sqlite`: table `provenance`, referenced by every coverage row.
* `data/raw/manifest.json`: per-input SHA-256, Git blob, retrieval time and cache path.
* `make test`: original labelled synthetic software fixtures plus new real-cache integration checks.
  `SPM_REBUILD_REAL_ANALYSIS=1 make test` also runs the full real 380-match mining pipeline.
  Real-cache tests skip explicitly if unavailable; they never generate fallback football data.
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
the data and code have the same license. Stage 3–4 review graphics and worked observations are local generated outputs;
the later portfolio coaching workflow remains pending.

Stage 2 uses La Liga 2015/16 (11/27), Barcelona (217) as the historical focus.
Derived tables, sensitivity counts, missingness reasons and source event UUIDs
are in data/derived/stage2/. Default restart window is 15 seconds (10/15/20
sensitivity); default regain window is 5 seconds (3/5/8 sensitivity). Actor-relative
coordinates do not flip at half-time. Contact and target-player fields remain
explicit event proxies; missing evidence is not fabricated. See METHODS.

Pressing intensity is pressures outside the own third per event-estimated
opponent live minute, always Low confidence. Routes are observed pressure-flagged
progressive completions, not proved tactical escapes. Burst predecessors are
associations, not causes. No 360 exists for this season; true contact wins,
marking styles and total players at delivery remain unknown. Bootstrap weights
reuse actual matches and do not create synthetic football observations.

## Stage 5 visual desk

Use the Overview, Set pieces, Pressing, Match drill-down and Data quality tabs.
The competition/season controls enable only the analysed 11/27 scope. Every
retained family can be inspected under either method, with real arrows, count
tiles, frequency/outcome intervals and original event IDs. Comparison charts
retain the paired-season bootstrap; the A4 summary uses focal-club match blocks.
All fonts and attribution assets stay local. One-match CIs remain unavailable,
with Low confidence, and season family labels are explicitly labelled as such.

```
.venv/bin/python scripts/stage5_present.py --team 217 --match-id 3825660
```

The example IDs above belong to the actual known-match audit. Other requests
must use IDs from the verified catalog. On-demand files go to
outputs/stage5_requested/ without overwriting the season dashboard snapshot.
Full source/input/code hashes and actual match lists resolve through SQLite;
PDF footers print them and chart source footers expose them in HTML. Review
candidates are observational, not proof of causation or marking faults. Do not
publish derived data/analysis without the separate rights review described above.

## Club-colour web edition

The 2015/16 home-kit identity is implemented directly in CSS and scientific plots.
`src/spm/report/templates/club_palettes.json` records the actual digital reference
codes, sources and uncertainty. Barcelona: #004D98 / #A50044. Real Madrid: white /
silver-grey; neutral dark ink keeps charts legible. These are digital references,
not certified fabric specifications. The Data & colours tab explains exceptions.

After a clean local commit, run `make report`, then
`.venv/bin/python scripts/club_web.py`. The generated `outputs/club_web` folder is
the only Vercel upload target. It contains a static interactive dashboard of
research summaries and figures, all 20 A4 PDFs, and match aggregates. Raw events,
row exports, the source cache and the Python analyst runtime remain local.
The original `make dash` app still provides event-level analyst drill-down.

### Historical dashboard: 2015/16–2024/25

The public dashboard adds audited OpenFootball CC0 result censuses for all ten
seasons of La Liga and the Champions League main tournament (5,108 fixtures).
Use the competition and season selectors, the five/ten-season comparison, and
opponent/result filters. Player event contributions and fitted tactical charts
remain explicitly scoped to La Liga 2015/16. No synthetic observations are used.

With the pinned result cache and original verified public analytical assets present,
`make history` verifies their hashes and builds the static historical release.
It requires a clean committed source tree. Its audit files live under
`data/derived/season_web/`; the only deployable folder is `outputs/club_web/`.
Source pins and the 2024/25 export reconciliation are documented in
`docs/DATA_SOURCES.md`. No credentials or raw StatsBomb event exports enter this folder.
