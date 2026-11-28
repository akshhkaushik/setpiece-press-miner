# Data dictionary — Stage 1

## Flattened event table (returned in memory)

All rows represent one raw event. Numeric missing values are NaN. Every source
column below has a companion `<column>__reason` column: OBSERVED, NOT_RECORDED,
or EXPLICIT_NULL. These reasons are stored explicitly; there is no imputation.

| Column | Raw JSON path | Meaning/type |
|---|---|---|
| event_id | `id` | numeric ID/measurement |
| index | `index` | numeric ID/measurement |
| period | `period` | numeric ID/measurement |
| timestamp | `timestamp` | string/category |
| minute | `minute` | numeric ID/measurement |
| second | `second` | numeric ID/measurement |
| type_id | `type.id` | numeric ID/measurement |
| type_name | `type.name` | string/category |
| team_id | `team.id` | numeric ID/measurement |
| team_name | `team.name` | string/category |
| player_id | `player.id` | numeric ID/measurement |
| player_name | `player.name` | string/category |
| position_name | `position.name` | string/category |
| possession | `possession` | numeric ID/measurement |
| possession_team_id | `possession_team.id` | numeric ID/measurement |
| play_pattern | `play_pattern.name` | string/category |
| location_x | `location.0` | numeric ID/measurement |
| location_y | `location.1` | numeric ID/measurement |
| pass_type | `pass.type.name` | string/category |
| pass_end_x | `pass.end_location.0` | numeric ID/measurement |
| pass_end_y | `pass.end_location.1` | numeric ID/measurement |
| pass_height | `pass.height.name` | string/category |
| pass_body_part | `pass.body_part.name` | string/category |
| pass_outcome | `pass.outcome.name` | string/category |
| duration | `duration` | numeric ID/measurement |
| under_pressure | `under_pressure` | boolean when observed, otherwise NaN |
| counterpress | `counterpress` | boolean when observed, otherwise NaN |
| related_events | `related_events` | list when observed, otherwise NaN; raw contents retained |
| shot_xg | `shot.statsbomb_xg` | numeric ID/measurement |
| shot_freeze_frame | `shot.freeze_frame` | list when observed, otherwise NaN; raw contents retained |

`duration` is the raw event duration; for Pressure rows it is pressure duration.
No direction normalization or tactical feature is applied in Stage 1.

Additional columns: `match_id`, `competition_id`, `season_id` (catalog scope,
integers), and `provenance_id` (SQLite foreign reference, UUID string).

## Coverage tables

`coverage.csv`: one row per competition/season; `team_coverage.csv`: one row per
team within that scope; `match_coverage.csv`: one row per match within that scope.
`field_coverage.csv`: one raw-presence observation per field/scope. All rows have
a `provenance_id`. Team/match/field rows inherit all source versions from that key.

| Column(s) | Definition |
|---|---|
| source | StatsBomb Open Data |
| competition_id, season_id | Numeric source catalog IDs |
| competition, season, gender | Source catalog names/categories |
| matches | Actual number of catalog match IDs (team table: matches involving that team) |
| matches_downloaded | Matches with validated downloaded event files |
| matches_with_360_file | Match IDs with a 360 JSON entry in the pinned Git tree |
| events | Total event rows, unique inside each match |
| corners | Pass events with pass.type Corner |
| free_kick_passes | Pass events with pass.type Free Kick |
| direct_free_kick_shots | Shot events with shot.type Free Kick |
| free_kicks | Sum of the two explicitly recorded free-kick types |
| throw_ins | Pass events with pass.type Throw-in |
| goal_kicks | Pass events with pass.type Goal Kick |
| pressures | Pressure event count |
| data_commit | Full pinned source Git commit SHA |
| retrieved_at_utc | Completed archive retrieval, ISO UTC |
| code_commit | Actual generating code Git commit SHA |
| code_dirty | Whether tracked/untracked nonignored local files differed at generation |
| code_tree_sha256 | Digest of analytical source/config/lock files |
| uncertainty | CENSUS_NO_INFERENCE: exact downloaded counts, no tactical generalisation |
| interval, interval_reason | NaN; NOT_APPLICABLE_DESCRIPTIVE_CENSUS |
| provenance_id | UUID referencing provenance.sqlite |
| team_id, team | Source team ID/name (team table only) |
| match_ids | Sorted JSON list of team match IDs (team table) |
| sample_label | LOW_MATCH_SAMPLE below 10 matches; otherwise VOLUME_ONLY_NOT_PATTERN_CONFIDENCE |
| match_id | Source match ID (match table) |
| has_360_file | Boolean file-presence indicator (match table) |
| field, count | Presence measure name and integer number observed (field table) |

Field measures: `all_events`, `passes`, `shots`, `pressures` are denominators.
`location_recorded`, `player_recorded`, `under_pressure_recorded`,
`counterpress_recorded`, `possession_recorded`, `possession_team_recorded`,
`related_events_recorded`, `play_pattern_recorded` use all_events.
`pass_type_recorded`, `pass_end_location_recorded`, `pass_height_recorded`,
`pass_body_part_recorded` use passes. `shot_statsbomb_xg_recorded`,
`shot_freeze_frame_recorded` use shots. `pressure_duration_recorded` uses pressures.
These are presence counts, not probabilities, and not annotation-quality estimates.

## SQLite provenance table

| Column | Definition |
|---|---|
| provenance_id | Primary key, UUID text |
| artifact | events:<match_id> or coverage |
| source | StatsBomb Open Data |
| competition_id, season_id | Scope IDs, stored as SQLite TEXT; null only for noncompetition scopes |
| match_ids | Sorted JSON array resolving all match membership |
| data_commit | Pinned source SHA |
| retrieved_at_utc | Original input retrieval UTC |
| generated_at_utc | Audit-row creation UTC |
| code_commit, code_dirty, code_tree_sha256 | Generating commit, dirty integer and analytical source digest |
| source_url | Exact pinned source file/base URL |
| input_sha256 | Raw payload digest for events, sorted input-path/digest-map hash for coverage |
| library_versions | JSON map: Python and all installed package versions |

## Supporting artifacts

`coverage_summary.json`: competition_seasons, competitions, unique_matches,
unique_matches_with_360_file, unique_event_counts (same count definitions),
data_commit, retrieved_at_utc, code_commit, code_dirty, code_tree_sha256 and
coverage_provenance_ids. Summary counts deduplicate across match catalogs.

`data/raw/manifest.json`: data_commit, archive_url, retrieved_at_utc, archive_bytes;
files maps source paths to cache_path, bytes (uncompressed), git_blob, sha256 and
retrieved_at_utc. The raw tree is downloaded Git inventory, not a derived table.

`coverage.md` and the generated block in DATA_SOURCES render coverage rows and
rank candidate team volumes. No tactical estimates or plots exist in Stage 1.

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
