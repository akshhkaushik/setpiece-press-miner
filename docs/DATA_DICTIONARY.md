# Data dictionary — Stage 1

## Flattened event table (returned in memory)

All rows represent one raw event. Numeric missing values are NaN. Every source
column below has a companion `<column>__reason` column: OBSERVED, NOT_RECORDED,
or EXPLICIT_NULL. These reasons are stored explicitly; there is no imputation.

| Column | Raw JSON path | Meaning/type |
|---|---|---|
| event_id | `id` | source UUID string |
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

## Stage 2 extraction tables

All CSV files below live under `data/derived/stage2/` (gitignored). Numeric
and boolean missing values are exported as literal NaN. Source categories may
also be unknown with an explicit reason. Every row has a provenance_id.
IDs are source IDs, not invented labels; event UUIDs are strings.

### setpieces.csv

| Column | Definition |
|---|---|
| competition_id | StatsBomb competition ID; scope is 11 for the selected catalog. |
| season_id | StatsBomb season ID; scope is 27 for the selected catalog. |
| match_id | Source match ID, resolved in provenance. |
| provenance_id | UUID foreign reference to the SQLite provenance table. |
| restart_event_id | Source UUID of the actual restart pass or direct free-kick shot. |
| event_index | Original source-order event index. |
| team_id | Event actor team ID. |
| team | Source event actor team name. |
| period | Source period (1/2 regulation, 3/4 extra time, 5 shootout). |
| timestamp | Unmodified period-relative source timestamp. |
| start_seconds | Period-relative seconds parsed from timestamp; no cross-period offset. |
| setpiece_type | Corner, Free Kick (including direct shot), Throw-in or Goal Kick. |
| taker_id | Restart actor player ID. |
| taker | Restart actor player name. |
| taker_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| side | top/bottom/central in the actor attack frame; unknown if location missing. |
| delivery_type | inswinger/outswinger/straight from source curve evidence, otherwise unknown. |
| delivery_type_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| body_part | Recorded delivery body part. |
| body_part_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| start_x | Source restart x in own attack frame. |
| start_y | Source restart y in own attack frame. |
| location_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| end_x | Recorded pass/shot endpoint x in own attack frame. |
| end_y | Recorded pass/shot endpoint y in own attack frame. |
| end_location_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| canonical_start_x | Start x after optional bottom-corner lateral mirror. |
| canonical_start_y | Start y after optional bottom-corner lateral mirror. |
| canonical_end_x | End x after optional bottom-corner lateral mirror. |
| canonical_end_y | End y after optional bottom-corner lateral mirror. |
| height | Recorded pass height; not guessed for direct shots. |
| height_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| possession | Source possession ID; never invented. |
| possession_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| window_seconds | Configured restart window, default 15, inclusive cutoff. |
| end_reason | First observed sequence boundary or explicit data-quality truncation reason. |
| sequence_complete | False on missing ownership, backwards clock or colliding restart; true for the defined bounded window. |
| sequence_event_ids | JSON list of all retained source event UUIDs, anchor included. |
| sequence_event_count | Integer count of retained source event IDs. |
| last_observed_seconds | Clock of last retained event; not the exact unobserved end of possession. |
| first_subsequent_event_id | Literal next retained event, even if off-ball or administrative. |
| first_subsequent_event_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| first_contact_event_id | Next eligible ball-action UUID; proxy only, not verified touch. |
| first_contact_team_id | Actor ID of ball-action proxy, not a claim that this team won possession. |
| first_contact_type | Source type of next eligible ball-action proxy. |
| first_contact_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| first_contact_x | Proxy location x in taking-team frame, with opponent event rotated. |
| first_contact_y | Proxy location y in taking-team frame; not lateral-canonicalised. |
| first_contact_location_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| shot_event_ids | JSON list of all taking-team shot UUIDs inside the bounded chain. |
| shot_xg_values | JSON list of event_id/xg/reason objects; missing xG is null plus NOT_RECORDED. |
| shot_count | Number of taking-team shots actually observed in retained chain. |
| shot_flag | True if a shot is observed; false only if complete defined chain; otherwise NaN. |
| shot_flag_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| shot_xg | First observed shot xG only; NaN if no shot or xG absent. |
| shot_xg_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| goal_flag | Observed goal benefiting the taker team, including opponent own goal; incomplete negative outcomes remain NaN. |
| goal_flag_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |

### pressures.csv

| Column | Definition |
|---|---|
| competition_id | StatsBomb competition ID; scope is 11 for the selected catalog. |
| season_id | StatsBomb season ID; scope is 27 for the selected catalog. |
| match_id | Source match ID, resolved in provenance. |
| provenance_id | UUID foreign reference to the SQLite provenance table. |
| pressure_event_id | Source UUID of Pressure event. |
| event_index | Original source-order event index. |
| team_id | Event actor team ID. |
| team | Source event actor team name. |
| period | Source period (1/2 regulation, 3/4 extra time, 5 shootout). |
| timestamp | Unmodified period-relative source timestamp. |
| start_seconds | Period-relative seconds parsed from timestamp; no cross-period offset. |
| player_id | Pressure actor ID, not the pressed player. |
| player | Pressure actor name, not the pressed player. |
| player_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| x | Actor-frame pressure x, already left-to-right. |
| y | Actor-frame pressure y; y increases down. |
| location_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| duration | Observed pressure duration; NaN if missing or negative. |
| duration_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| counterpress | Raw sparse boolean; missing remains NaN. |
| counterpress_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| opponent_team_id | Source possession_team ID; may be invalid context, see window_status. |
| opponent_team_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| possession | Source possession ID; never invented. |
| possession_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| regain_window_seconds | Default regain cutoff, 5 seconds. |
| window_status | OBSERVED or missing/invalid context such as backwards clock or own-team possession. |
| observed_horizon_seconds | Observed look-ahead until regain, cutoff, stoppage or censoring; not pressure duration. |
| closed_reason | Stoppage/period boundary label, or NOT_CLOSED. |
| regain_event_id | Earliest eligible controlled new-possession action within max sensitivity window (8 s), not necessarily default-window success. |
| regain_event_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| regain_delay_seconds | Raw event-clock difference for max-window regain evidence; not true sub-second timing. |
| regain_delay_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| regain_x | Regain proxy actor-frame x. |
| regain_y | Regain proxy actor-frame y. |
| regain_location_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| pressed_player_id | Unambiguous related opposing on-ball player ID; never nearest-player inference. |
| pressed_player | Name associated with the unambiguous opposing on-ball actor. |
| pressed_position | Position from linked opposing event; not the pressing actor position. |
| pressed_player_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| pressed_position_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| pressed_linked_event_ids | JSON UUID list of eligible overlapping linked opposing events. |
| regain_within_3s | Inclusive post-pressure regain association at the named seconds; NaN if invalid/censored; not causation. |
| regain_within_3s__reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| regain_within_5s | Inclusive post-pressure regain association at the named seconds; NaN if invalid/censored; not causation. |
| regain_within_5s__reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| regain_within_8s | Inclusive post-pressure regain association at the named seconds; NaN if invalid/censored; not causation. |
| regain_within_8s__reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| regain_flag | Default 5-second association flag; NaN if context invalid or right-censored. |
| regain_flag_reason | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |

### Review and diagnostic tables

`counts.csv` columns: scope (competition_all_teams/focus_team), competition_id,
season_id, team_id (NaN for multiple teams), team_id_reason, matches (scope match
count), provenance_id, uncertainty (DESCRIPTIVE_CENSUS_NO_PATTERN_INFERENCE),
interval (NaN), interval_reason (NOT_APPLICABLE_DESCRIPTIVE_COUNTS), extractor
(restart type or Pressure), window_seconds, events (included event count),
incomplete_sequences (incomplete restart chains or unknown default regain windows).

`setpiece_sensitivity.csv` uses the same scope/uncertainty columns plus
setpiece_type, window_seconds (10/15/20), sequences, shot_sequences (positive
observed chains), goal_sequences (positive observed chains), incomplete_sequences,
contact_proxy_known (number with a recorded eligible ball-action UUID).

`pressure_sensitivity.csv` uses those scope/uncertainty columns plus
window_seconds (3/5/8), pressures, regain_yes, regain_no, regain_unknown (mutually
exclusive counts), target_position_known (unambiguous linked position count).

`orientation_audit.csv`: competition_id, season_id, match_id, provenance_id,
event_id, team_id, period, type (Corner/Goal Kick), raw_x (unmodified actor-frame
origin), reason (selected-catalog or extra-time diagnostic scope). The extra-time
diagnostic match belongs to 55/43 and is not included in 11/27 feature summaries.

`data_quality.csv`: table, field (reason-column name), reason (recorded category),
events (integer occurrences), provenance_id (complete selected competition scope).

`summary.json`: source; competition_id; season_id; focus_team_id; matches and
focus_match_ids (full lists); setpiece_window_seconds; setpiece_sensitivity_seconds;
regain_window_seconds; regain_sensitivity_seconds; data_commit; retrieved_at_utc;
code_commit; code_dirty; code_tree_sha256; provenance_id; focus_provenance_id;
stage1_count_reconciliation; setpiece_rows; pressure_rows; warning.

`known_match_audit.json`: match_id, corners, focus_corners, event_ids, provenance_id,
reference. Manual reference is documented in METHODS; no video claim.

Zone PNG/SVG and alt text are under outputs/. Their provenance JSON gives
provenance_id, zone_schema, match_ids=[] (geometry only), competition_id, season_id,
data_commit, retrieved_at_utc, code_commit, code_dirty, code_tree_sha256, kind
(GEOMETRY_NOT_EMPIRICAL_PATTERN) and zone_regions (named coordinate bounds).

`consistency_audit.json`: status; checks (counts of independently checked row
provenance, bounded restart chains, pressure windows/links and complete match-ID
sets); known_match; extra_time_orientation; window_specific_censoring_reasons;
geometry_provenance; source; data_commit; code_commit; retrieved_at_utc;
provenance_id; focus_provenance_id. It reports validation results, not tactical metrics.
