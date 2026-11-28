# Methods — Stage 1

## Data import

Pin all inputs to one immutable repository commit. The importer streams a local
tar.gz, accepts only known inventory paths, rejects byte-count or Git-blob
mismatches, stores losslessly compressed events, and records per-file SHA-256.
No archive path is passed to `extractall`; links and unselected members are skipped.
The raw archive is retained so its modification time records completed retrieval
in UTC. This is a retrieval observation, not the match date or data release date.

## Validation and loading

JSON must be standard: malformed encodings, duplicate keys, NaN and Infinity
tokens are rejected. Required event IDs, ordering, period, timestamp, type and
team are structurally checked. Present optional locations, named objects,
durations, flags and xG are checked. New optional keys remain available in raw
JSON. These structural checks cannot establish annotation accuracy, tactical
completeness or correctness of every nested freeze-frame record.

The loader cross-checks match membership in the competition/season catalog,
verifies catalog/event SHA-256, flattens stable fields, and writes a provenance
row. It never downloads on read. `fetch_events` is a separate explicit operation
that logs the exact pinned URL and expected size before fetching, verifies the
Git blob, and reuses a verified existing cache without network access.

## Coverage counts

One row per competition/season, not a hidden aggregate across seasons. Corners,
throw-ins and goal kicks count Pass events with the corresponding `pass.type`.
Free kicks count those passes plus Shot events explicitly typed `Free Kick`.
Both free-kick components are exported. `play_pattern` describes possession
context and is not counted as a new restart for each event in that context.
Pressures count `type.name == Pressure`. Missing sparse flags stay missing.
Counts identify observed typed events, not a claim of perfect restart annotation.

The summary deduplicates matches across catalog entries. Team counts are
computed from observed event team IDs and actual home/away match membership.
A team with fewer than `SMALL_MATCH_SAMPLE=10` matches gets LOW_MATCH_SAMPLE.
This provisional volume warning is not a confidence classification of tactics;
no patterns are inferred in Stage 1. Intervals are not applicable to exact counts
of the downloaded census. Sampling uncertainty for later generalisations remains.
Pressure counts of zero do not establish that a team never presses.

360 coverage means existence of a match file in the pinned downloaded Git tree;
event coverage inside that file and visible player completeness are not validated.
Field coverage reports raw presence with denominators all_events/passes/shots/
pressures as appropriate. Sparse flags' absence cannot measure annotation error.

## Provenance and reproducibility

All CSV rows have a `provenance_id`. The SQLite table resolves source name,
competition/season, sorted match IDs, source commit, retrieval/generation UTC,
code commit/dirty state, analytical source digest, library versions, input hash
and source URL. For a coverage row, input hash is the SHA-256 of the sorted JSON
mapping from input path to per-input SHA-256. Individual hashes are in the raw
manifest. The source digest hashes sorted source/script/config/lock paths and
bytes. Reports record the code commit that actually generated them, even when
documentation is committed later. Random provenance UUIDs and audit timestamps
are intentionally run-specific; byte-identical analytic outputs are Stage 6 work.

## Deferred choices

Recommend Streamlit for the later local dashboard because its simple selectors,
tabs and data tables suit analyst drill-down with little UI machinery. It has not
been installed or implemented. Bind only to loopback when Stage 5 is approved.
Pitch direction, zone geometry, sequence windows, sensitivity runs, clustering,
bootstrap intervals and press metric formulas await their approved stages.
StatsBomb coordinates are 120 x 80; do not infer physical stadium dimensions.

Negative source durations are retained in raw JSON but are invalid for time-based
metrics. Flattened values are NaN with reason INVALID_NEGATIVE_DURATION.
`negative_duration_events` counts these events. `annotation_anomalies.csv` lists
competition_id, season_id, match_id, event_id, field, raw_value, reason and
provenance_id. No interpolation or sign correction is applied.

The pinned source also contains event files absent from every downloaded match
catalog. `unlinked_event_coverage.csv` validates/counts each separately: match_id,
competition_id/season_id = NaN, missing_scope_reason = MATCH_NOT_IN_CATALOG,
the standard event-count columns, has_360_file and provenance_id. No competition
assignment is inferred. Summary fields unlinked_event_files/unlinked_event_counts
and all_downloaded_event_files/all_downloaded_event_counts distinguish catalog
coverage from the entire downloaded event corpus; all_downloaded_matches_with_360_file
counts 360 file presence for the latter. These files are not team/league-baseline inputs.
