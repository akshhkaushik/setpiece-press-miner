# Opposition Desk / setpiece-press-miner

[![Unit tests and code checks](https://github.com/akshhkaushik/setpiece-press-miner/actions/workflows/checks.yml/badge.svg)](https://github.com/akshhkaushik/setpiece-press-miner/actions/workflows/checks.yml)

Explainable football analysis for a coach preparing an opponent and an analyst
who needs to verify every claim. The project combines set-piece delivery-family
hypotheses, recorded pressing patterns, one-page opposition briefs and a ten-season
results archive. **Every football observation is real open data.**

[Public source](https://github.com/akshhkaushik/setpiece-press-miner) ·
[Live dashboard](https://setpiece-press-miner.vercel.app) ·
[Barcelona](https://setpiece-press-miner.vercel.app/?team=217) ·
[Real Madrid / Champions League](https://setpiece-press-miner.vercel.app/?team=220&competition=ucl)

## Evidence and scope

- Results: **2015/16–2024/25**, ten completed seasons of La Liga and the Champions
  League main tournament, excluding qualifiers. 5,108 actual fixtures and 117 clubs
  across the archive; last-five-season comparisons cover 2020/21–2024/25.
- Event models: all **380 La Liga 2015/16 fixtures**, twenty clubs, 39,641 restarts
  and 114,081 pressure events. Later partial event catalogs are visible as
  availability counts. Results never stand in for absent tactical events.
- Set pieces: declared KMeans selection, HDBSCAN comparison, source delivery
  examples, noise/rare groups, defensive destinations and conditional intervals.
- Pressing: location, height, third shares, known-window regains, estimated
  intensity, pre-burst associations, post-regain outcomes and progressive routes.
- Validation: first/last-19-match split-half checks, held-out delivery-codebook
  transfer, all pressing-metric comparisons and a traceable ten-pattern video-audit
  queue. Instability is displayed and confidence downgraded; no High labels.
- Outputs: interactive public results/research dashboard, local event-UUID analyst
  desk, twenty season A4 PDFs/PNGs, actual-match briefs on demand, a two-page local
  methods-note draft and complete source/rebuild manifests.

## A coach's Monday workflow

1. Choose the historical opponent, competition and season. Read coverage first.
2. Review the three main delivery candidates, defensive destinations and pressing
   summaries. Check support, unknown outcomes, intervals and Validation.
3. Open the match drill-down locally to verify event UUIDs, source JSON and clocks.
4. Use the flagged-event queue to inspect licensed video, then take the one-page
   brief into the meeting. Record disagreements; do not promote hypotheses into facts.

## Worked example: Barcelona

The complete 2015/16 league sample contains 4,659 recorded Barcelona pressures.
The five-second outcome is unknown for 693; the known-outcome denominator is 3,966.
The known-only regain rate rounds to 14.5%, while mean recorded pressure x rounds
to 57.9 on the 120-unit pitch. Those are historical event associations, not a
tracking-based defensive line or proof of a coordinated press. The dashboard
retains the actual intervals, source match IDs and validation results.

Switching to 2024/25 changes the evidence layer: Barcelona's recorded league
results are 28 wins, four draws and six losses, 102–39 goals and 88 points. The
2024/25 pressing tab explicitly shows the event-data gap. No 2015 players or
pressing charts are presented as 2025 evidence. The source dataset and code pins
are available in Sources & colours and the JSON provenance records.

## Screenshots

Club overview, using cited 2015/16 reference colours rather than a claim to
replicate every season's kit:

![Barcelona club overview](outputs/gallery/barcelona-dashboard.jpg)

Champions League results use listed-first/second splits because finals can be neutral:

![Real Madrid Champions League view](outputs/gallery/madrid-champions-league.jpg)

Phone selectors and readable evidence cards:

![Phone dashboard](outputs/gallery/phone-dashboard.jpg)

## Run and rebuild

Python 3.11+ and Poppler (`pdftoppm`) are required. The tested environment is
Python 3.13.5 / macOS ARM64; cross-platform binary identity is not asserted.

```sh
make setup          # portable, exact version pins
make sources-plan   # print exact pinned URLs and approximate sizes; no download
# Read docs/DATA_SOURCES.md before the explicit source acquisition step.
make fetch-sources  # only missing free source files; existing hashes are checked
# Commit any intentional source edits before producing auditable outputs.
make all            # offline complete pipeline, reports, static site and checks
make dash           # loopback-only Streamlit, telemetry disabled
make reproduce      # two independent clean local clones; compare result hashes
```

Already prepared caches avoid downloads. The pinned StatsBomb archive is about
1.68 GB; cached inputs and all derived outputs stay ignored. `make all` does not
publish anything. It runs data import/coverage, extraction, both model stages,
validation, PDF/PNG briefs, public static export, local portfolio draft, tests and
lint in sequence. Individual commands are `make data features mine validate report
web portfolio test lint`. `make history` refreshes the historical shell only when
its original analytical assets are intact.

`make reproduce` uses the exact cached source bytes and the locked existing Python
environment in two clean local Git clones. It compares every scientific CSV cell,
column and row order with only random audit foreign keys normalised to their verified source scopes. Audit UUIDs, timestamps,
SQLite files and rendered audit footers intentionally remain run-specific. Exact
per-file hashes are also recorded. See [reproduction details](docs/REPRODUCIBILITY.md).

## Honest limits

Software unit tests retain explicitly labelled `SYNTHETIC` fixtures under
`tests/fixtures/`; those fixtures never enter analytical tables, reports or the
public datasets.

No synthetic analytical observations, silently imputed outcomes, reconstructed
player positions, current squads, causal pressing claims, xG from scores, verified
marking styles or sub-second claims. No detected split-half shift is not proof of
equivalence; matching partitions do not validate an off-ball routine. The optional
video review has not been performed because no footage was supplied. Ten patterns
and fifty real UUID/time examples are ready for it.

The requested SportRxiv DOI could not be resolved during verification; it is not
misrepresented as a read paper. The timing review cites the primary paper
[Synchronization of passes in event and spatiotemporal soccer data](https://www.nature.com/articles/s41598-023-39616-2).

Champions League scores exclude shootout goals, include extra time where recorded,
and are not asserted to be verified 90-minute results. Recent event-data gaps,
unknown sub-scores, annotation anomalies and uncertain digital kit references are
visible. Full definitions are in [methods](docs/METHODS.md), the
[data dictionary](docs/DATA_DICTIONARY.md) and [limitations](docs/LIMITATIONS.md).

## Attribution and rights

![StatsBomb source attribution](https://raw.githubusercontent.com/statsbomb/open-data/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/img/SB%20-%20Icon%20Lockup%20-%20Colour%20positive.png)

Original code: **MIT**, approved by the owner. StatsBomb Open Data supplies event
observations, under its separate Public Data User Agreement, with source credit
and its logo in published analysis. OpenFootball supplies CC0 results. DejaVu Sans
and other dependencies retain their upstream notices. Neither the raw StatsBomb
cache, local UUID audit exports, source repository nor the draft methods note is
published. See [data sources](docs/DATA_SOURCES.md) and [licence notes](LICENSE_NOTES.md).

The Vercel publication is user-authorised independent non-commercial research.
The public source repository is owner-authorised. There is no paid data/API, tracking
service or AI image generator. GitHub Actions runs explicitly labelled unit/lint
checks without match downloads; full real-data acceptance remains the local
`make all` / two-clean-clone evidence, rather than a misleading unit-only coverage claim.
Hosted Ubuntu/Python 3.13 installation, 138 unit tests and lint/format also pass.
Full numerical reproducibility is verified separately on the stated macOS platform.
See the [validation receipt](docs/VALIDATION_REPORT.json) and
[completion](docs/COMPLETION.md) for acceptance evidence and scientific limits.
