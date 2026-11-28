# Data sources, terms and coverage

## Source and permitted local scope

Primary source: [StatsBomb Open Data](https://github.com/statsbomb/open-data).
The URL redirects to `hudl/open-data`; the pinned objects use commit
`4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`.
No scraping or paid/login-only API is used. Public GitHub JSON and a pinned
repository archive are downloaded. Job adverts are manually reviewed through
web retrieval for documentation, never collected as an analysis dataset.

Pinned [README](https://github.com/statsbomb/open-data/blob/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/README.md)
asks: “please state the data source as StatsBomb and use our logo”.
The logo link is [StatsBomb Media Pack](https://statsbomb.com/media-pack/).
No publication is authorized and no logo has been downloaded yet.

Pinned [LICENSE.pdf](https://github.com/statsbomb/open-data/blob/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/LICENSE.pdf)
is the StatsBomb Public Data User Agreement, last updated 8 September 2023.
All five pages were text-extracted and reviewed; page 1 was also rendered and
visually inspected. Relevant exact extracts:

* 1.1: “to be used for analysis, research and to facilitate the shared ideas &
  understanding of the data”.
* 1.2.1 (the User may not): “edit, distort, distribute, reproduce, sell or in any
  way provide the data to any external or third party”.
* 1.2.2 (the User may not): “commercially exploit the data or any analysis derived
  from the use of the Service”.
* 1.4: “The User is required to accredit any publication of analysis formed from
  StatsBomb Data with the StatsBomb brand logo.”
* 2.2: “StatsBomb asks that all Users provide details of their personal
  information (name and email address only) before they access the Service”.

The PDF is stricter than the initial README summary. Clause 7 also reserves
ownership and restricts modification, transfer and distribution absent permission.
The research permission and modification wording merit careful review before
sharing derived datasets or using the tool commercially. No personal details
were submitted. Local research proceeds under the stated research purpose;
no promise is made about permission for future commercial or public uses.
This documents source wording and project scope, rather than providing legal advice.

## Live layout verification

The downloaded recursive Git tree is not truncated. It lists competition catalog,
match catalogs, events, lineups and selected 360 JSON files in the paths requested.
The importer verifies retained bytes against pinned Git blob IDs and sizes.
The coverage script reads the downloaded competition and match catalogs and
validates all match event payloads. No counts below are estimates from memory.

The field-coverage table checks observed `type`, `play_pattern`, `pass.type`,
locations/end locations, pass height/body part, `under_pressure`, `counterpress`,
possession IDs/teams, related events, shot freeze frames and pressure durations.
Pressure duration is top-level `duration`, not a nested `pressure.duration`.
360 file presence is measured from the pinned downloaded tree, not inferred
from the competition catalog's advertised availability or from event shot frames.

## Reproduction and interpretation

Run `make data` after obtaining the explicitly announced pinned archive and
inventory. See `scripts/import_archive.py` and `scripts/coverage_report.py`.
CSV tables and provenance are local/ignored; this document embeds the generated
Markdown coverage for code review. `make data` never silently initiates downloads.
These are descriptive counts over available open data. Confidence intervals
are `NaN`, reason `NOT_APPLICABLE_DESCRIPTIVE_CENSUS`; no pattern is being inferred.
Coverage gaps and low match volume remain explicit. All future tactical patterns
must report repeats and intervals; clustering will be described as a hypothesis.

<!-- GENERATED_COVERAGE -->

Coverage computation pending archive import.

Negative source durations are retained in raw JSON but are invalid for time-based
metrics. Flattened values are NaN with reason INVALID_NEGATIVE_DURATION.
`negative_duration_events` counts these events. `annotation_anomalies.csv` lists
competition_id, season_id, match_id, event_id, field, raw_value, reason and
provenance_id. No interpolation or sign correction is applied.
