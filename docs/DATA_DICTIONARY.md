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

## Stages 3–4 analytical tables

These schemas enumerate every saved CSV column. Shared definitions below apply
to every named occurrence; Stage 2 source fields retain the definitions above.
No raw absence is replaced. Nullable measurements are NaN plus explicit reason
fields; heterogeneous sensitivity fields outside their named family are
structurally NOT_APPLICABLE under row_schema_reason. Descriptive counts are a
census of recorded observations, not inferred pattern rates.

### Table grains

Stage 3: features_and_assignments is one row per actual source restart.
model_selection is one row per local team/type model and common type reference;
k_candidates is one row per candidate fit. Size and geometry sensitivity rows
vary one declared definition. actual_examples selects actual UUIDs, not centroids.
routine_statistics is one row per team/type/method/family/metric. Defensive rows
are defending-team/type/target-zone/metric; contact_actor_proxies measures only
the first recorded subsequent actor share. League comparisons are team/type/
shared-reference-family-or-outcome metrics against the other clubs. Origin and
short-length tables contain descriptive sensitivity counts; source_validation
is per actually rebuilt match.

Stage 4: pressures is per actual source Pressure. under_pressure_actions is
per actually flagged on-ball event; analysis_team_id is the opposing pressing
club. build_up_episodes is per actor/source possession with a flagged own-third
action. possession_changes retains first controlled new-owner/restart proxies,
including ineligible episodes. post_regain repeats the same real regain at
5/10/15-second sensitivity windows; default_window marks the 10-second version.
counterpress_losses groups actual annotations by team/period/opponent possession.
bursts is per actual nonoverlapping recorded pressure burst. burst_variations
reuses real first-pressure UUIDs across one-factor definitions, not new events.
possession_intervals is per positive adjacent same-period source-clock pair;
exposure_summary is per actual team/match/gap allowance. clock_anomalies is per
actual backwards timestamp pair; no repair. source_validation is per match.
metric_match_contributions is per actual team/match/metric (760 pairs per
metric); zero no-event counts are explicit structural counts, not imputed
outcomes. league_metrics is per team/metric vs other 19 clubs. escape_routes is
per pressing team/opponent own-third channel/height/pass mode; pressure_zone_
regain_rates is per team/3×3 start cell; first_recorded_pressers is per team/
recorded first-burst actor. metric_sensitivity varies pass thresholds and route
support; definition_sensitivity covers burst definitions, post-regain windows/
height and estimated-exposure gaps. All rate rows carry sample, interval/reason
and confidence. A burst share has n=all observed bursts; nonzero_n is the actual
category count used by its extra repeat-support guard.

### Complete CSV schemas

`stage3/actual_examples.csv`: `team_id`, `setpiece_type`, `kmeans_cluster`, `actual_example_event_id`, `example_reason`, `provenance_id`.

`stage3/cluster_size_sensitivity.csv`: `team_id`, `team`, `setpiece_type`, `scope`, `provenance_id`, `minimum_size`, `kmeans_assigned`, `kmeans_families`, `hdbscan_assigned`, `hdbscan_families`.

`stage3/contact_actor_proxies.csv`: `team_id`, `team`, `setpiece_type`, `target_zone`, `deliveries`, `n_matches_observed`, `missing_outcomes`, `provenance_id`, `event_ids`, `marking_style`, `marking_style_reason`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`, `metric`, `unknown_contact_events`, `true_first_contact_win_rate`, `true_first_contact_win_rate_reason`, `proxy_reason`.

`stage3/defensive_outcomes.csv`: `team_id`, `team`, `setpiece_type`, `target_zone`, `deliveries`, `n_matches_observed`, `missing_outcomes`, `provenance_id`, `event_ids`, `marking_style`, `marking_style_reason`, `metric`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`.

`stage3/features_and_assignments.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `restart_event_id`, `event_index`, `team_id`, `team`, `period`, `timestamp`, `start_seconds`, `setpiece_type`, `taker_id`, `taker`, `taker_reason`, `side`, `delivery_type`, `delivery_type_reason`, `body_part`, `body_part_reason`, `start_x`, `start_y`, `location_reason`, `end_x`, `end_y`, `end_location_reason`, `canonical_start_x`, `canonical_start_y`, `canonical_end_x`, `canonical_end_y`, `height`, `height_reason`, `possession`, `possession_reason`, `window_seconds`, `end_reason`, `sequence_complete`, `sequence_event_ids`, `sequence_event_count`, `last_observed_seconds`, `first_subsequent_event_id`, `first_subsequent_event_reason`, `first_contact_event_id`, `first_contact_team_id`, `first_contact_type`, `first_contact_reason`, `first_contact_x`, `first_contact_y`, `first_contact_location_reason`, `shot_event_ids`, `shot_xg_values`, `shot_count`, `shot_flag`, `shot_flag_reason`, `shot_xg`, `shot_xg_reason`, `goal_flag`, `goal_flag_reason`, `sequence_xg`, `sequence_xg_reason`, `outcome_eligible`, `outcome_eligibility_reason`, `delivery_length`, `delivery_length_reason`, `start_zone`, `target_zone`, `first_contact_zone`, `zone_reference_reason`, `first_contact_zone_reason`, `restart_action`, `model_height`, `model_height_reason`, `attackers_in_box`, `attackers_in_box_reason`, `visible_teammates_in_box_at_anchor`, `visible_teammates_reason`, `short_delivery`, `short_delivery_reason`, `short_at_10_units`, `short_at_15_units`, `short_at_20_units`, `origin_distance_to_legal_area`, `origin_distance_reason`, `origin_eligible`, `origin_eligibility_reason`, `cluster_eligible`, `cluster_eligibility_reason`, `kmeans_cluster`, `hdbscan_cluster`, `reference_cluster`, `kmeans_assignment_reason`, `hdbscan_assignment_reason`, `reference_assignment_reason`.

`stage3/geometry_weight_sensitivity.csv`: `team_id`, `team`, `setpiece_type`, `scope`, `provenance_id`, `geometry_weight`, `selected_k`, `silhouette`, `ari_vs_default_kmeans`, `ari_between_methods`, `reason`.

`stage3/k_candidates.csv`: `team_id`, `team`, `setpiece_type`, `scope`, `provenance_id`, `k`, `silhouette`, `silhouette_n`, `min_cluster_n`, `all_clusters_meet_minimum`, `silhouette_sample_event_ids`, `silhouette_sampling`, `inertia`, `iterations`.

`stage3/league_comparisons.csv`: `team_id`, `team`, `setpiece_type`, `metric`, `reference_cluster`, `comparison_family`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `baseline`, `baseline_low`, `baseline_high`, `baseline_n`, `baseline_matches`, `difference`, `difference_low`, `difference_high`, `difference_reason`, `bootstrap_p`, `confidence`, `nominal_interval_excludes_zero`, `baseline_definition`, `provenance_id`, `bootstrap_q`, `unusual_exploratory`, `multiple_comparison_reason`.

`stage3/model_selection.csv`: `team_id`, `team`, `setpiece_type`, `scope`, `provenance_id`, `k`, `selection_reason`, `k_at_search_cap`, `k_search_cap_reason`, `silhouette`, `silhouette_reason`, `eligible_n`, `total_n`, `missing_core_n`, `atypical_origin_n`, `adjusted_rand_all`, `adjusted_rand_common`, `agreement_reason`, `common_assigned_n`, `hdbscan_noise_n`, `hdbscan_families`, `density_method_status`, `matrix_features`, `geometry_weight`, `geometry_scaling`, `status`.

`stage3/origin_tolerance_sensitivity.csv`: `setpiece_type`, `tolerance_units`, `typed_source_restarts`, `plausible_origin_rows`, `flagged_origin_rows`, `provenance_id`.

`stage3/routine_statistics.csv`: `team_id`, `team`, `setpiece_type`, `method`, `cluster`, `n_deliveries`, `n_type_total`, `n_cluster_matches`, `hypothesis_status`, `event_ids`, `adjusted_rand_all`, `selected_k`, `selection_reason`, `provenance_id`, `metric`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`, `confidence_reason`, `geometry_min_ari`, `geometry_stability_reason`.

`stage3/short_length_sensitivity.csv`: `team_id`, `setpiece_type`, `threshold_units`, `observed_lengths`, `short_count`, `unknown_length_count`, `provenance_id`.

`stage3/source_validation.csv`: `match_id`, `restart_rows`, `source_id_set_matches`, `shot_xg_values_verified`, `synthetic_rows`, `provenance_id`.

`stage4/build_up_episodes.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `period`, `possession`, `actor_team_id`, `analysis_team_id`, `flagged_action_event_ids`, `first_event_id`, `last_event_id`, `next_possession_event_id`, `next_event_reason`, `reached_shot`, `loss_before_shot`, `loss_reason`.

`stage4/burst_variations.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `team_id`, `family`, `parameter`, `first_pressure_event_id`, `trigger_label`.

`stage4/bursts.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `team_id`, `period`, `possession`, `first_pressure_event_id`, `pressure_event_ids`, `pressures`, `start_seconds`, `end_seconds`, `first_x`, `first_y`, `location_reason`, `first_player_id`, `first_player`, `first_player_reason`, `observed_pressing_player_ids`, `unknown_player_events`, `minimum_pressures`, `gap_seconds`, `span_seconds`, `lookback_seconds`, `backpass_threshold_units`, `preceding_event_id`, `preceding_player_id`, `preceding_player`, `preceding_gap_seconds`, `trigger_label`, `trigger_reason`, `interpretation`.

`stage4/clock_anomalies.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `event_id`, `next_event_id`, `period`, `event_seconds`, `next_event_seconds`, `reason`.

`stage4/counterpress_losses.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `team_id`, `period`, `opponent_possession`, `counterpress_event_ids`, `loss_proxy_event_id`, `loss_seconds`, `loss_link_reason`, `regain_event_id`, `regain_within_5s`, `regain_reason`, `linked_loss`, `annotated_counterpress_events`.

`stage4/definition_sensitivity.csv`: `team_id`, `family`, `parameter`, `measure`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`, `provenance_id`, `high_regain_x`, `unknown_n`, `unknown_seconds`, `row_schema_reason`.

`stage4/escape_routes.csv`: `team_id`, `start_zone`, `height`, `pass_mode`, `category_reason`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`, `unknown_n`, `meets_minimum`, `event_ids`, `provenance_id`.

`stage4/exposure_summary.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `team_id`, `gap_threshold_seconds`, `opponent_live_seconds`, `unknown_live_seconds`, `interval_count`, `unknown_intervals`, `exposure_reason`.

`stage4/first_recorded_pressers.csv`: `team_id`, `first_recorded_player`, `player_reason`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`, `first_pressure_event_ids`, `provenance_id`.

`stage4/league_metrics.csv`: `team_id`, `team`, `metric`, `unit`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `baseline`, `baseline_low`, `baseline_high`, `baseline_n`, `baseline_matches`, `difference`, `difference_low`, `difference_high`, `difference_reason`, `bootstrap_p`, `confidence`, `nominal_interval_excludes_zero`, `unknown_n`, `nonzero_matches`, `nonzero_n`, `comparison_family`, `interpretation`, `provenance_id`, `bootstrap_q`, `unusual_exploratory`, `multiple_comparison_reason`.

`stage4/metric_match_contributions.csv`: `match_id`, `team_id`, `numerator`, `denominator`, `unknown_n`, `support_n`, `nonzero_n`, `aggregation_reason`, `metric`, `unit`, `provenance_id`, `opponent_live_seconds`, `unknown_live_seconds`, `exposure_fields_reason`.

`stage4/metric_sensitivity.csv`: `team_id`, `family`, `parameter`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`, `provenance_id`, `supported_route_count`, `row_schema_reason`.

`stage4/possession_changes.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `regain_event_id`, `event_index`, `period`, `possession`, `team_id`, `lost_team_id`, `boundary_event_id`, `boundary_seconds`, `regain_seconds`, `x`, `y`, `location_reason`, `episode_eligible`, `episode_reason`, `high_regain`, `high_regain_reason`.

`stage4/possession_intervals.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `start_event_id`, `end_event_id`, `period`, `possession`, `possession_reason`, `possession_team_id`, `owner_reason`, `start_seconds`, `end_seconds`, `interval_seconds`, `assigned_live_seconds`, `unknown_live_seconds`, `exposure_reason`, `gap_threshold_seconds`.

`stage4/post_regain.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `regain_event_id`, `event_index`, `period`, `possession`, `team_id`, `lost_team_id`, `boundary_event_id`, `boundary_seconds`, `regain_seconds`, `x`, `y`, `location_reason`, `episode_eligible`, `episode_reason`, `high_regain`, `high_regain_reason`, `window_seconds`, `post_sequence_complete`, `post_sequence_reason`, `shot_count`, `shot_flag`, `shot_flag_reason`, `sequence_xg`, `xg_reason`, `shot_event_ids`, `sequence_event_ids`, `default_window`.

`stage4/pressure_zone_regain_rates.csv`: `team_id`, `zone`, `estimate`, `ci_low`, `ci_high`, `ci_reason`, `n`, `n_matches`, `numerator`, `denominator`, `valid_bootstrap`, `confidence`, `unknown_n`, `pressure_event_ids`, `provenance_id`.

`stage4/pressures.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `pressure_event_id`, `event_index`, `team_id`, `team`, `period`, `timestamp`, `start_seconds`, `player_id`, `player`, `player_reason`, `x`, `y`, `location_reason`, `duration`, `duration_reason`, `counterpress`, `counterpress_reason`, `opponent_team_id`, `opponent_team_reason`, `possession`, `possession_reason`, `regain_window_seconds`, `window_status`, `observed_horizon_seconds`, `closed_reason`, `regain_event_id`, `regain_event_reason`, `regain_delay_seconds`, `regain_delay_reason`, `regain_x`, `regain_y`, `regain_location_reason`, `pressed_player_id`, `pressed_player`, `pressed_position`, `pressed_player_reason`, `pressed_position_reason`, `pressed_linked_event_ids`, `regain_within_3s`, `regain_within_3s__reason`, `regain_within_5s`, `regain_within_5s__reason`, `regain_flag`, `regain_flag_reason`, `regain_within_8s`, `regain_within_8s__reason`.

`stage4/source_validation.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `raw_event_count`, `raw_pressure_count`, `all_pressure_ids_match_stage2`, `all_regain_window_flags_match_stage2`, `synthetic_rows`.

`stage4/under_pressure_actions.csv`: `competition_id`, `season_id`, `match_id`, `provenance_id`, `event_id`, `event_index`, `actor_team_id`, `analysis_team_id`, `event_type`, `period`, `start_seconds`, `possession`, `possession_reason`, `source_owner_id`, `owner_reason`, `ownership_context_valid`, `ownership_context_reason`, `x`, `y`, `location_reason`, `start_zone`, `zone_reason`, `in_build_up_zone`, `build_up_reason`, `pass_completed`, `completion_reason`, `raw_pass_outcome`, `raw_pass_outcome_reason`, `end_x`, `end_y`, `end_location_reason`, `raw_pass_length`, `raw_pass_length_reason`, `delivery_length`, `length_reason`, `progress_units`, `progress_reason`, `height`, `height_reason`, `raw_pass_type`, `raw_pass_type_reason`, `pass_mode`, `long_ball`, `long_ball_reason`, `escape_proxy`, `escape_proxy_reason`, `long_at_25`, `long_at_30`, `long_at_35`, `escape_at_5`, `escape_at_10`, `escape_at_15`.

### Shared analytical column definitions

| Column | Meaning / units / missingness |
|---|---|
| `actor_team_id` | Club of the observed on-ball actor; source coordinates use this club's attack frame. |
| `actual_example_event_id` | UUID of an actual observed representative delivery nearest its fitted family centre; never a centroid plotted as an event. |
| `adjusted_rand_all` | KMeans/HDBSCAN adjusted Rand agreement across all eligible events including noise, where nontrivial. |
| `adjusted_rand_common` | Agreement among commonly assigned actual rows when both partitions are nontrivial. |
| `aggregation_reason` | Why no qualifying observed events can contribute structural count zero while missing measurements remain unknown. |
| `agreement_reason` | Partition-comparability or unavailable-agreement explanation; trivial partitions are not perfect agreement. |
| `all_clusters_meet_minimum` | Whether every candidate cluster has at least the declared retained-family minimum. |
| `all_pressure_ids_match_stage2` | Whether raw/rebuilt pressure UUIDs exactly match upstream Stage 2. |
| `all_regain_window_flags_match_stage2` | Whether every rebuilt 3/5/8-second pressure flag equals upstream Stage 2, including unknowns. |
| `analysis_team_id` | Opposing/pressing club used to attribute an actor's explicitly pressure-flagged action; not the actor club. |
| `annotated_counterpress_events` | Count of actual true-flag Pressure events in this grouped annotated-loss episode. |
| `ari_between_methods` | Adjusted Rand index between sensitivity KMeans and HDBSCAN partitions, including noise where defined. |
| `ari_vs_default_kmeans` | Adjusted Rand index between this sensitivity partition and default KMeans on the same actual rows. |
| `assigned_live_seconds` | Estimated observed-source-owner live exposure for this interval; NaN if unresolved; zero only for documented pause/stoppage. |
| `attackers_in_box` | Always NaN for this season: total teammates at delivery cannot be identified without appropriate complete contemporaneous visibility. |
| `attackers_in_box_reason` | Explicit no-360/no-complete-delivery-frame reason; no later shot-frame substitution. |
| `atypical_origin_n` | Rows retained descriptively but excluded from fitting because typed restart origin is atypical. |
| `backpass_threshold_units` | Declared minimum backwards x displacement to label a preceding pass; default 5 units. |
| `baseline` | Pooled corresponding metric for the other 19 clubs, excluding the focal club. |
| `baseline_definition` | Explicit pooled other-club cohort rule; focal club excluded. |
| `baseline_high` | Upper 90% paired-match-bootstrap bound for the other-club baseline. |
| `baseline_low` | Lower 90% paired-match-bootstrap bound for the other-club baseline. |
| `baseline_matches` | Distinct matches contributing eligible baseline observations. |
| `baseline_n` | Actual supporting other-club trials/events, not aggregated rows. |
| `body_part` | Recorded delivery body part. |
| `body_part_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `bootstrap_p` | Approximate two-sided centred-bootstrap p-value with finite-replicate correction; not an exact confirmatory test. |
| `bootstrap_q` | Benjamini–Hochberg adjusted approximate p-value within comparison_family. |
| `boundary_event_id` | Actual first event UUID of the new source possession; may precede the first controlled action. |
| `boundary_seconds` | Raw period-relative clock at the source-possession boundary event. |
| `build_up_reason` | Explicit actor own-third definition or missing-location reason. |
| `canonical_end_x` | End x after optional bottom-corner lateral mirror. |
| `canonical_end_y` | End y after optional bottom-corner lateral mirror. |
| `canonical_start_x` | Start x after optional bottom-corner lateral mirror. |
| `canonical_start_y` | Start y after optional bottom-corner lateral mirror. |
| `category_reason` | Recorded height/pass-mode category interpretation or explicitly retained unknown height. |
| `ci_high` | Upper 90% actual-match block bootstrap percentile; NaN with ci_reason when unsupported. |
| `ci_low` | Lower 90% actual-match block bootstrap percentile; NaN with ci_reason when unsupported. |
| `ci_reason` | Interval eligibility, degeneracy or conditional bootstrap reason; a degenerate interval cannot bound unseen events. |
| `closed_reason` | Stoppage/period boundary label, or NOT_CLOSED. |
| `cluster` | Local retained family integer, or -1 rare/unclassified. |
| `cluster_eligibility_reason` | Known core input, missing core or atypical source-origin exclusion. |
| `cluster_eligible` | Known core numerical geometry and acceptable typed origin, allowing fitting without imputation. |
| `common_assigned_n` | Number of real rows assigned by both methods in the common-assignment agreement calculation. |
| `comparison_family` | Declared multiplicity family used for the BH adjustment. |
| `competition_id` | StatsBomb competition ID; scope is 11 for the selected catalog. |
| `completion_reason` | Schema-defined absent-outcome completion, recorded failure, unknown outcome, or NOT_A_PASS. |
| `confidence` | Low or conditional Medium after sample/match/nonzero-support and method guards; no High; Stage 6 may downgrade presentation confidence. |
| `confidence_reason` | Explicit sample/method guards; Stage 6 separately supplies repeatability diagnostics. |
| `counterpress` | Raw sparse boolean; missing remains NaN. |
| `counterpress_event_ids` | JSON list of actual Pressure UUIDs explicitly annotated counterpress=true; absent flags are never added. |
| `counterpress_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `default_window` | Whether this row uses the declared default 10-second post-regain window; other windows are sensitivity versions of the same real regain. |
| `deliveries` | Number of source deliveries into this defensive target-zone cohort, including missing outcomes. |
| `delivery_length` | Euclidean length from actually observed start/end coordinates in StatsBomb units; NaN if either endpoint is missing. |
| `delivery_length_reason` | Observed-endpoint derivation or missing-core reason; never imputed. |
| `delivery_type` | inswinger/outswinger/straight from source curve evidence, otherwise unknown. |
| `delivery_type_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `denominator` | Eligible observed trials, live minutes, or actual match count, as identified by metric/unit. |
| `density_method_status` | Whether HDBSCAN was fitted or explicitly not run for this reference model. |
| `difference` | Observed focal-club estimate minus the other-club baseline, in the same units. |
| `difference_high` | Upper 90% bound for the paired actual-match bootstrap difference. |
| `difference_low` | Lower 90% bound for the paired actual-match bootstrap difference. |
| `difference_reason` | Eligibility/reason for the paired difference interval; comparisons are exploratory. |
| `duration` | Observed pressure duration; NaN if missing or negative. |
| `duration_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `eligible_n` | Actual rows meeting core-geometry/origin eligibility for this fit. |
| `end_event_id` | Actual next source UUID at the end of that interval; both remain in original source order. |
| `end_location_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `end_reason` | First observed sequence boundary or explicit data-quality truncation reason. |
| `end_seconds` | Raw period-relative next-event or final-burst clock; see table grain. |
| `end_x` | Recorded pass/shot endpoint x in own attack frame. |
| `end_y` | Recorded pass/shot endpoint y in own attack frame. |
| `episode_eligible` | Whether ownership change qualifies as a live controlled regain proxy under timeline/restart/context guards. |
| `episode_reason` | Live-regain-proxy rule or explicit restart/context/timeline/noncontiguous exclusion. |
| `escape_at_10` | Known completion and observed x progress at or above the named source-unit threshold; NaN with escape_proxy_reason when not estimable. |
| `escape_at_15` | Known completion and observed x progress at or above the named source-unit threshold; NaN with escape_proxy_reason when not estimable. |
| `escape_at_5` | Known completion and observed x progress at or above the named source-unit threshold; NaN with escape_proxy_reason when not estimable. |
| `escape_proxy` | Known completion AND observed x advance>=10 units for an actually pressure-flagged pass; not a verified tactical escape. |
| `escape_proxy_reason` | Explicit progressive pressure-flagged completion interpretation or unknown completion/geometry reason. |
| `estimate` | Observed numerator / eligible denominator; NaN when no eligible denominator. |
| `event_id` | `id` |
| `event_ids` | JSON list of all actual source event UUIDs in this delivery/route cohort. |
| `event_index` | Original source-order event index. |
| `event_seconds` | Unmodified period-relative clock of the clock-anomaly event. |
| `event_type` | Actual source on-ball event type. |
| `example_reason` | Actual-observation selection rule for the representative UUID. |
| `exposure_fields_reason` | Whether opponent/unknown exposure columns apply to intensity or are structurally not applicable to a non-exposure metric. |
| `exposure_reason` | Live estimate, documented pause, stopping flight, long gap, clock overlap or missing context/owner reason. |
| `family` | Named one-factor sensitivity definition, or crossed post-regain height/window family; not an independent new football observation. |
| `first_contact_event_id` | Next eligible ball-action UUID; proxy only, not verified touch. |
| `first_contact_location_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `first_contact_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `first_contact_team_id` | Actor ID of ball-action proxy, not a claim that this team won possession. |
| `first_contact_type` | Source type of next eligible ball-action proxy. |
| `first_contact_x` | Proxy location x in taking-team frame, with opponent event rotated. |
| `first_contact_y` | Proxy location y in taking-team frame; not lateral-canonicalised. |
| `first_contact_zone` | Grid cell of the first eligible subsequent ball-action proxy, in the delivery team's frame. |
| `first_contact_zone_reason` | Recorded ball-action proxy location or explicit missing-geometry reason. |
| `first_event_id` | Actual first source event UUID in the selected source-possession build-up episode. |
| `first_player` | Actually recorded first burst pressure actor name; NaN if absent. |
| `first_player_id` | Actually recorded first burst pressure actor ID; NaN if absent; not tactical leadership. |
| `first_player_reason` | Source actor availability or explicit missingness reason. |
| `first_pressure_event_id` | Actual first recorded Pressure UUID of the source-order burst; analytical key, not a generated football event. |
| `first_pressure_event_ids` | JSON list of actual first-pressure UUIDs supporting this player's recorded-burst share. |
| `first_recorded_player` | Source name of the first recorded burst presser; NaN if absent; never inferred initiation/leadership. |
| `first_subsequent_event_id` | Literal next retained event, even if off-ball or administrative. |
| `first_subsequent_event_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `first_x` | Source location x of the first recorded burst pressure, not a mean/centroid. |
| `first_y` | Source location y of the first recorded burst pressure, not a mean/centroid. |
| `flagged_action_event_ids` | JSON UUIDs of the actual flagged own-third actions qualifying this build-up possession. |
| `flagged_origin_rows` | Actual typed anchors outside this tolerance; retained with exclusion reasons. |
| `gap_seconds` | Declared maximum consecutive pressure-clock gap, seconds; default 2. |
| `gap_threshold_seconds` | Maximum unobserved live gap allowed by the event-clock exposure estimate; default 30, sensitivity 15/30/60. |
| `geometry_min_ari` | Lowest KMeans adjusted Rand agreement with the default across declared geometry weights 1/2/4 on the same actual team/type rows; instability below 0.60 forces local-family confidence Low. |
| `geometry_scaling` | Fixed x/120, y/80 and length/pitch-diagonal scaling rule, without group variance amplification. |
| `geometry_stability_reason` | Whether the same actual local partition agrees across declared geometry weights at the 0.60 agreement guard, or is unstable/not comparable; unstable local family summaries are Low. |
| `geometry_weight` | Multiplier for fixed pitch-scaled numerical geometry relative to categorical one-hot features; default 2, sensitivity 1/2/4. |
| `goal_flag` | Observed goal benefiting the taker team, including opponent own goal; incomplete negative outcomes remain NaN. |
| `goal_flag_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `hdbscan_assigned` | Number of actual rows assigned to retained HDBSCAN families; excludes noise/small groups. |
| `hdbscan_assignment_reason` | Reason retained density family or noise/unclassified assignment is permitted. |
| `hdbscan_cluster` | Canonical local HDBSCAN family integer; -1 includes noise and unclassified rows. |
| `hdbscan_families` | Number of retained HDBSCAN delivery-family hypotheses. |
| `hdbscan_noise_n` | Number of actual eligible rows classified as density noise/unretained. |
| `height` | Recorded pass height; not guessed for direct shots. |
| `height_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `high_regain` | Eligible live regain proxy has known actor-frame x>=80; NaN for ineligible/missing location. |
| `high_regain_reason` | Attacking-third controlled-possession proxy or ineligible/missing-location reason. |
| `high_regain_x` | Declared minimum observed actor-frame regain x for this sensitivity cohort (75/80/85). |
| `hypothesis_status` | DELIVERY_FAMILY_HYPOTHESIS_NOT_COMPLETE_ROUTINE or rare/unclassified, not a confirmed team habit. |
| `in_build_up_zone` | Whether located actor's start x<=40; NaN if location unavailable. |
| `inertia` | KMeans sum of squared distance in the declared engineered feature space. |
| `interpretation` | Explicit observational association/proxy limitation, not a causal or intent claim. |
| `interval_count` | Count of positive adjacent same-period source-clock intervals in the match. |
| `interval_seconds` | Positive raw next clock minus current clock in the same period; no timeline interpolation. |
| `iterations` | Solver iterations for this fitted KMeans candidate. |
| `k` | Candidate or selected KMeans count; see table grain; declared maximum 8. |
| `k_at_search_cap` | True when selected k reaches declared maximum 8; the search has a boundary. |
| `k_search_cap_reason` | Warns that a boundary candidate choice is not a global optimum or true-routine count. |
| `kmeans_assigned` | Number of actual eligible rows assigned to retained KMeans families in that sensitivity fit. |
| `kmeans_assignment_reason` | Reason retained family or unclassified assignment is permitted. |
| `kmeans_cluster` | Canonical local KMeans family integer; -1 means rare/unclassified. |
| `kmeans_families` | Number of retained KMeans delivery-family hypotheses in that fit. |
| `last_event_id` | Actual final source event UUID in the selected source-possession build-up episode. |
| `last_observed_seconds` | Clock of last retained event; not the exact unobserved end of possession. |
| `length_reason` | Observed-endpoint derivation or missing endpoint/non-pass reason. |
| `linked_loss` | Whether an actual eligible opposing ownership-change proxy is linked to this annotated counterpress episode; does not imply a known outcome. |
| `location_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `long_at_25` | Observed pressure-flagged pass endpoint length at or above the named source-unit threshold; NaN with length_reason when unavailable. |
| `long_at_30` | Observed pressure-flagged pass endpoint length at or above the named source-unit threshold; NaN with length_reason when unavailable. |
| `long_at_35` | Observed pressure-flagged pass endpoint length at or above the named source-unit threshold; NaN with length_reason when unavailable. |
| `long_ball` | Observed endpoint distance>=30 units, NaN if geometry unavailable. |
| `long_ball_reason` | Declared endpoint-length threshold or not-estimable reason. |
| `lookback_seconds` | Declared pre-burst search window in seconds; default 5. |
| `loss_before_shot` | Observed next source owner differs before an own shot; includes dead-ball changes; NaN for ambiguous/censored episodes. |
| `loss_link_reason` | Explicit live controlled-opponent-ownership association or unknown loss context. |
| `loss_proxy_event_id` | Actual controlled opposing-ownership UUID used as a loss proxy; NaN when unlinked. |
| `loss_reason` | Known source-possession outcome or noncontiguous/backwards-clock/censoring reason; not causal pass turnover. |
| `loss_seconds` | Raw period-relative event clock of the linked loss proxy; NaN when unlinked. |
| `lost_team_id` | Previous recorded source possession owner, before the observed new owner's control proxy. |
| `marking_style` | Always NaN here: zonal/man marking is not determinable from these event snapshots. |
| `marking_style_reason` | Explicit reason marking assignments cannot be determined. |
| `match_id` | Source match ID, resolved in provenance. |
| `matrix_features` | JSON list of the actual engineered numerical/categorical matrix columns; excludes all outcome/contact-response variables. |
| `measure` | Named sensitivity outcome/predecessor category, distinguishing shot flag, xG, intensity or association share. |
| `meets_minimum` | Route has >=20 known passes and >=10 contributing matches; confidence additionally checks positive-match/interval support. |
| `method` | Clustering algorithm producing the local hypothesis: kmeans or hdbscan. |
| `metric` | Named rate, mean or share; its cohort and units are defined in METHODS and the table grain below. |
| `min_cluster_n` | Smallest actual fitted candidate cluster size. |
| `minimum_pressures` | Declared minimum observed burst membership; default 3. |
| `minimum_size` | Retained-family minimum event count used for this sensitivity fit (3/5/10). |
| `missing_core_n` | Rows excluded because required numerical geometry is missing; no imputation. |
| `missing_outcomes` | Number of incomplete/ineligible defensive sequences excluded from outcome estimates. |
| `model_height` | Separate categorical model feature preserving distinction between recorded height, missing height and structural NOT_A_PASS. |
| `model_height_reason` | Source/structural category interpretation; raw height remains unchanged. |
| `multiple_comparison_reason` | Explicit exploratory BH procedure label. |
| `n` | Actual supporting known observations/episodes, or category events for frequency shares; not the count of aggregated match rows. |
| `n_cluster_matches` | Distinct actual matches with at least one member of this family. |
| `n_deliveries` | Actual observed members of this local family/unclassified cohort. |
| `n_matches` | Distinct actual matches supporting the named observation/category cohort. |
| `n_matches_observed` | Distinct actual matches represented by the descriptive delivery cohort, not necessarily every outcome's denominator. |
| `n_type_total` | All actual club/type restarts, used as the frequency-share denominator including unclassified. |
| `next_event_id` | Actual UUID following a clock-anomaly event in source order. |
| `next_event_reason` | Observed next possession or period/unobserved censoring reason. |
| `next_event_seconds` | Unmodified period-relative clock of its following source event, smaller than event_seconds for recorded reversals. |
| `next_possession_event_id` | First observed event UUID of the next same-period source possession; NaN when censored. |
| `nominal_interval_excludes_zero` | Whether the 90% difference interval excludes zero, before multiplicity/sample guards. |
| `nonzero_matches` | Actual focal-club matches with nonzero eligible numerator contribution; at least five required for Medium. |
| `nonzero_n` | Count of actual known trials with nonzero numerator contribution; burst predecessor categories additionally need twenty occurrences and ten positive matches for Medium. |
| `numerator` | Sum of observed eligible metric contributions; units depend on metric. |
| `observed_horizon_seconds` | Observed look-ahead until regain, cutoff, stoppage or censoring; not pressure duration. |
| `observed_lengths` | Source deliveries with both endpoints available for actual length derivation. |
| `observed_pressing_player_ids` | JSON sorted unique actually recorded burst presser IDs, excluding unknown identities. |
| `opponent_live_seconds` | Assigned event-estimated live source-possession seconds owned by the opposing club; not exact tracking-derived time. |
| `opponent_possession` | Actual source opponent-possession ID grouping recorded counterpress annotations. |
| `opponent_team_id` | Source possession_team ID; may be invalid context, see window_status. |
| `opponent_team_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `origin_distance_reason` | Typed-origin geometry check, unrestricted restart, or missing-origin reason. |
| `origin_distance_to_legal_area` | Euclidean distance from typed Corner/Throw-in/Goal Kick origin to its declared legal origin area; NaN for unrestricted free kicks/missing geometry. |
| `origin_eligibility_reason` | Recorded plausible origin or flagged source-origin anomaly; no snapping/correction. |
| `origin_eligible` | Whether the source anchor lies within declared 2-unit tolerance of the legal area; free kicks are not constrained to one area. |
| `outcome_eligibility_reason` | Explicit eligibility or incomplete/missing source-outcome reason. |
| `outcome_eligible` | Complete recorded sequence with required known shot/goal outcomes; source-origin anomalies excluded in Stage 3 comparisons. |
| `owner_reason` | Raw possession-owner availability or explicit missingness reason. |
| `ownership_context_reason` | Actor/source-owner agreement or ambiguous ownership reason. |
| `ownership_context_valid` | Whether on-ball actor is the source possession owner for build-up cohort eligibility. |
| `parameter` | Declared varied threshold value; seconds/source units/event minimum as identified by family. |
| `pass_completed` | Separate derived completion status decoded under the explicit source sparse-outcome convention; unknown named outcomes remain NaN. |
| `pass_mode` | Separate interpreted source pass-type category; absent pass type explicitly ordinary_untyped_pass, non-pass NOT_A_PASS; raw type remains NaN. |
| `period` | Source period (1/2 regulation, 3/4 extra time, 5 shootout). |
| `plausible_origin_rows` | Actual typed anchors within this tolerance of the declared origin area. |
| `player` | Pressure actor name, not the pressed player. |
| `player_id` | Pressure actor ID, not the pressed player. |
| `player_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `possession` | Source possession ID; never invented. |
| `possession_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `possession_team_id` | `possession_team.id` |
| `post_sequence_complete` | Whether the bounded post-regain chain has no internal observed clock reversal. |
| `post_sequence_reason` | Same-period/possession/time/stoppage bound, or incomplete-clock reason. |
| `preceding_event_id` | Actual nearest qualifying previous opposing Pass/Miscontrol UUID, NaN if unidentified. |
| `preceding_gap_seconds` | Raw first-pressure clock minus preceding-event clock, subject to nonnegative lookback guard; not a sub-second causal claim. |
| `preceding_player` | Recorded actor name of qualifying preceding action, NaN if unavailable. |
| `preceding_player_id` | Recorded actor ID of the qualifying preceding action, NaN if unavailable. |
| `pressed_linked_event_ids` | JSON UUID list of eligible overlapping linked opposing events. |
| `pressed_player` | Name associated with the unambiguous opposing on-ball actor. |
| `pressed_player_id` | Unambiguous related opposing on-ball player ID; never nearest-player inference. |
| `pressed_player_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `pressed_position` | Position from linked opposing event; not the pressing actor position. |
| `pressed_position_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `pressure_event_id` | Source UUID of Pressure event. |
| `pressure_event_ids` | JSON list of actual Pressure UUIDs in a burst or zone cohort; no invented observations. |
| `pressures` | Actual recorded Pressure event count in the bounded burst. |
| `progress_reason` | Observed coordinate-difference derivation or missing geometry/non-pass reason. |
| `progress_units` | Observed pass end_x minus start_x in actor attack frame, in StatsBomb units. |
| `provenance_id` | UUID foreign reference to the SQLite provenance table. |
| `proxy_reason` | Limitation of the reported event-order actor share; not a verified contact win. |
| `raw_event_count` | Number of actual raw source events verified in the match. |
| `raw_pass_length` | Unmodified source pass.length, NaN if absent; separate from endpoint-derived length. |
| `raw_pass_length_reason` | Source length availability or NOT_A_PASS/missing reason. |
| `raw_pass_outcome` | Unmodified named source pass outcome; missing remains NaN even when the completion convention applies. |
| `raw_pass_outcome_reason` | Recorded source outcome, schema-absent outcome, or NOT_A_PASS; no raw field is filled. |
| `raw_pass_type` | Unmodified source pass.type name; absent remains NaN. |
| `raw_pass_type_reason` | Recorded source type or absent/non-pass reason. |
| `raw_pressure_count` | Number of actual raw Pressure events verified in the match. |
| `reached_shot` | Whether the source build-up possession contains an actual shot by its actor club. |
| `reason` | Explicit definition, comparison or unavailable-evidence reason for this diagnostic row. |
| `reference_assignment_reason` | Reason common-reference family or unclassified assignment is permitted. |
| `reference_cluster` | Shared competition/type reference-family integer; -1 is unclassified; NOT a local routine label. |
| `regain_delay_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `regain_delay_seconds` | Raw event-clock difference for max-window regain evidence; not true sub-second timing. |
| `regain_event_id` | Earliest eligible controlled new-possession action within max sensitivity window (8 s), not necessarily default-window success. |
| `regain_event_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `regain_flag` | Default 5-second association flag; NaN if context invalid or right-censored. |
| `regain_flag_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `regain_location_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `regain_reason` | Known controlled return/window failure or unresolved loss/timing/return/censoring reason. |
| `regain_seconds` | Period-relative raw event clock at the first controlled new-ownership proxy; not true physical win time. |
| `regain_window_seconds` | Default regain cutoff, 5 seconds. |
| `regain_within_3s` | Inclusive post-pressure regain association at the named seconds; NaN if invalid/censored; not causation. |
| `regain_within_3s__reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `regain_within_5s` | Loss-linked counterpress return within five seconds after loss in counterpress_losses; Stage 2 pressure rows instead use their own pressure start. Units must not be mixed. |
| `regain_within_5s__reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `regain_within_8s` | Inclusive post-pressure regain association at the named seconds; NaN if invalid/censored; not causation. |
| `regain_within_8s__reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `regain_x` | Regain proxy actor-frame x. |
| `regain_y` | Regain proxy actor-frame y. |
| `restart_action` | Source restart anchor mode: pass or direct_shot. |
| `restart_event_id` | Source UUID of the actual restart pass or direct free-kick shot. |
| `restart_rows` | Actual source restart-chain rows revalidated for this match. |
| `row_schema_reason` | Fields outside the named sensitivity family are structurally NOT_APPLICABLE, not missing football measurements. |
| `scope` | Model scope: independent local team/type or common competition reference; labels do not align between independent fits. |
| `season_id` | StatsBomb season ID; scope is 27 for the selected catalog. |
| `selected_k` | KMeans split chosen among declared admissible candidates; not the count of true routines. |
| `selection_reason` | Silhouette/admissible-size/single-broad-family choice rule; not an outcome-tuned selection. |
| `sequence_complete` | False on missing ownership, backwards clock or colliding restart; true for the defined bounded window. |
| `sequence_event_count` | Integer count of retained source event IDs. |
| `sequence_event_ids` | JSON list of all retained source event UUIDs, anchor included. |
| `sequence_xg` | Sum of all source shot xG in the eligible bounded sequence; zero only for a complete observed no-shot chain. |
| `sequence_xg_reason` | Source-xG sum, structural no-shot zero, or incomplete/missing-xG reason. |
| `setpiece_type` | Corner, Free Kick (including direct shot), Throw-in or Goal Kick. |
| `short_at_10_units` | Observed delivery length at or below the named source-unit threshold; NaN with short_delivery_reason when unavailable. |
| `short_at_15_units` | Observed delivery length at or below the named source-unit threshold; NaN with short_delivery_reason when unavailable. |
| `short_at_20_units` | Observed delivery length at or below the named source-unit threshold; NaN with short_delivery_reason when unavailable. |
| `short_count` | Observed deliveries with length at or below the named short threshold. |
| `short_delivery` | Observed delivery_length<=15 units; NaN if length unavailable; not used as a clustering input. |
| `short_delivery_reason` | Declared observed-length threshold or missing-length reason. |
| `shot_count` | Number of taking-team shots actually observed in retained chain. |
| `shot_event_ids` | JSON list of all taking-team shot UUIDs inside the bounded chain. |
| `shot_flag` | True if a shot is observed; false only if complete defined chain; otherwise NaN. |
| `shot_flag_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `shot_xg` | First observed shot xG only; NaN if no shot or xG absent. |
| `shot_xg_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `shot_xg_values` | JSON list of event_id/xg/reason objects; missing xG is null plus NOT_RECORDED. |
| `shot_xg_values_verified` | Number of actual linked shot-xG records independently compared against raw chains. |
| `side` | top/bottom/central in the actor attack frame; unknown if location missing. |
| `silhouette` | Separation diagnostic on actual scored observations; not outcome performance or tactical validity. |
| `silhouette_n` | Actual number of event rows used to score this candidate silhouette; fit uses all eligible rows. |
| `silhouette_reason` | Scored actual-data silhouette or insufficient/unidentifiable diagnostic reason. |
| `silhouette_sample_event_ids` | JSON list of actual UUIDs used for silhouette scoring; not generated rows. |
| `silhouette_sampling` | All-row or deterministic seeded real-subset scoring rule, including every candidate cluster. |
| `source_id_set_matches` | Whether rebuilt raw restart UUID set exactly matches upstream extraction. |
| `source_owner_id` | Raw possession_team ID at the action; NaN if absent. |
| `span_seconds` | Declared maximum first-to-last pressure-clock span, seconds; default 5. |
| `start_event_id` | Actual UUID at the start of the adjacent source-clock exposure interval. |
| `start_seconds` | Period-relative seconds parsed from timestamp; no cross-period offset. |
| `start_x` | Source restart x in own attack frame. |
| `start_y` | Source restart y in own attack frame. |
| `start_zone` | Named source-coordinate start grid cell; in Stage 4 routes this is the opponent actor's own attack frame. |
| `status` | Fit/run/source-check status; never a tactical truth label. |
| `support_n` | Number of known source event/episode trials contributing to a real match/club metric total. |
| `supported_route_count` | Number of actually observed routes passing the named event minimum and fixed ten-match minimum. |
| `synthetic_rows` | Actual count of synthetic analytical inputs; always zero, not a simulated scenario. |
| `taker` | Restart actor player name. |
| `taker_id` | Restart actor player ID. |
| `taker_reason` | Explicit observation, missingness, frame, eligibility or censoring reason for the corresponding field; see METHODS. |
| `target_zone` | Named canonical delivery destination cell; unknown if geometry is unavailable. |
| `team` | Source name of the analysed club. |
| `team_id` | Analysed club ID; defensive tables use the defending club; pressing summaries use the pressing club. |
| `threshold_units` | Declared observed-length threshold in source units for this sensitivity count. |
| `timestamp` | Unmodified period-relative source timestamp. |
| `tolerance_units` | Declared typed-origin geometric tolerance in source units (0.5/1/2). |
| `total_n` | All recorded source restart rows in this model scope, including unclassified. |
| `trigger_label` | Recorded predecessor association category: back_pass, bad_touch, throw_in, goal_kick, other_pass or unidentified; not a proved trigger. |
| `trigger_reason` | Explicit recorded predecessor classification, missing geometry, ambiguous ownership, clock error or no-event reason. |
| `true_first_contact_win_rate` | Always NaN here; physical first-contact wins are not established by event order. |
| `true_first_contact_win_rate_reason` | Reason the true physical first-contact metric is unidentifiable. |
| `typed_source_restarts` | Count of source Corner/Throw-in/Goal Kick anchors subject to the origin-area check. |
| `unit` | Human-readable metric numerator/denominator units and population. |
| `unknown_contact_events` | Delivery cohort members without an unambiguous subsequent eligible ball-action actor. |
| `unknown_intervals` | Count of exposure intervals whose assigned live duration remains NaN. |
| `unknown_length_count` | Source deliveries lacking enough geometry to measure length; not classified as long. |
| `unknown_live_seconds` | Unresolved positive live-clock exposure not allocated to either club; per-interval or whole-match total, not a known opponent duration. |
| `unknown_n` | Number of eligible-cohort observations with an unestimable metric, excluded from the denominator. |
| `unknown_player_events` | Burst Pressure events lacking a recorded actor identity. |
| `unknown_seconds` | Sum of unresolved clock seconds across the actual focal-club match list for the named exposure-gap threshold; unallocated to teams. |
| `unusual_exploratory` | True only when interval exclusion, q<=0.10 and minimum sample/confidence guards all pass. |
| `valid_bootstrap` | Number of the 1,000 actual-match weighted replicates with a positive eligible denominator. |
| `visible_teammates_in_box_at_anchor` | Only actually visible teammate positions inside the penalty area in an anchor shot freeze frame, excluding shooter; partial count, not total attackers. |
| `visible_teammates_reason` | Contemporaneous visible-frame evidence or unavailable/not-a-shot reason; warns NOT_TOTAL_ATTACKERS. |
| `window_seconds` | Configured restart window, default 15, inclusive cutoff. |
| `window_status` | OBSERVED or missing/invalid context such as backwards clock or own-team possession. |
| `x` | Actor-frame pressure x, already left-to-right. |
| `xg_reason` | Recorded source-shot xG sum, structural no-shot zero, missing source xG or incomplete sequence reason. |
| `y` | Actor-frame pressure y; y increases down. |
| `zone` | 3×3 actor-frame pressure start cell: defensive/middle/attacking crossed with top/centre/bottom, or unknown. |
| `zone_reason` | Explicit recorded-source, derivation, eligibility, missingness, structural-not-applicable or censoring reason for the associated field; see METHODS. |
| `zone_reference_reason` | Canonical-corner or fixed-grid coordinate reference; near/far names do not infer taker-relative geometry for other restart types. |

### Run manifests, provenance and review sidecars

Each stage run.json records run_id, stage, status, source/data commit, retrieval
UTC, generating code commit/dirty/tree hash, exact match_ids/focus_match_ids,
parameters, upstream_sha256, synthetic_analytical_rows=0, artifact row counts/
SHA256 values, checks, provenance_ids and completed_at_utc. A RUNNING manifest
is not a completed analysis. SQLite analysis_runs retains that metadata by
run_id; provenance resolves every table scope to full actual match lists,
source/input hashes and library versions. UUID run/provenance identifiers are
audit keys, not invented football events.

PNG/SVG sidecars record that exact provenance scope, alt_text, artifact_sha256,
the conditional 90% match-bootstrap interval rule and synthetic_observations=false.
report.md text is generated from saved numerical tables; it introduces no
free-form numerical or tactical claims. All source IDs remain available for audit.

## Stage 5 presentation artifacts

`data/derived/stage5/brief_claims.csv` has one templated claim per actual club,
review section and rank. Columns:

| Column | Definition |
|---|---|
| team_id | Actual analysed club ID from the verified catalog. |
| match_id | Actual selected match for a one-match build; NaN for a season scope, explained by match_scope_reason. |
| match_scope_reason | ACTUAL_TEAM_SEASON or ONE_ACTUAL_MATCH; no invented match membership. |
| section | how_to_attack or their_attack: observational video-review prompts, not proved tactical instructions. |
| rank | Display ordering within the section, not a football event identifier. |
| statement | Fixed numerical template populated from the actual evidence object; includes n, confidence and interval/unavailable status. |
| n | Actual supporting source observations for that cohort; zero only describes absence of an additional eligible cohort. |
| confidence | Original/guarded Medium or Low; always Low for one-match summaries. |
| event_ids | JSON list of actual source UUIDs supporting the statement; empty only when no eligible cohort exists. |
| source_provenance_id | Original statistical/input scope in provenance.sqlite; NaN only for no eligible cohort, with source_reason. |
| source_reason | RECORDED_SOURCE_COHORT or NO_ELIGIBLE_COHORT. |
| provenance_id | New rendered brief scope with actual match IDs and generating code, not a synthetic event. |

`data/derived/stage5/presentation.json`: run_id; render_identity (commit, dirty
state, code-tree SHA256 including CSS/HTML); source_runs (the exact complete
Stage 3/4 run IDs); analytical_code_commit; team_records (full per-club plot
provenance); comparison_record (full 380-match scope for baseline plots); briefs
(list described below); synthetic_analytical_rows=0.

Each briefs entry has team_id, match_id (null for the season), scope_reason,
match_ids (complete actual membership), stem, provenance_id and files_sha256
(the exact PDF/PNG/HTML/evidence-file hashes). The run manifest also stores that
list as brief_outputs, plus the source CSV/run-file hashes, current parameters,
checks, output CSV hash and presentation.json hash. A COMPLETE status requires
all requested PDFs to be one-page A4 with every scope match ID printed.

`outputs/stage5/brief_<team>_<season-or-match>.evidence.json` includes:
brief (team/name, scope, actual match list/label, actual source restart/pressure
counts, unknown pressure windows, routine/defensive/route cohorts, four metric
cards, six templated claims and original analytical commit); provenance (full
new rendered scope); source_runs; synthetic_analytical_rows=0; interval_scope
ACTUAL_FOCAL_MATCH_BLOCKS_ONLY. Null numerical bounds retain ci_reason; no null
is replaced by zero. Routine card n/total/matches, share/shot/goal/xg summaries,
source UUID list, original provenance, method, geometry sensitivity and hypothesis
status retain the definitions above. A one-match card explicitly says it reuses
the season family label. Defensive card kind/zone/support/n/matches, shot/goal/xg,
confidence and actual UUIDs are observed destination associations. Metric cards
record label/unit/percent formatting, point/bounds/reason, actual numerator/
denominator/n/matches, unknown_n, confidence and original input provenance.

PDFs and their PNG renders contain the same actual evidence, original StatsBomb
logo and full focal match provenance. Self-contained HTML uses the same cohort
objects, embeds local fonts/logo/SVGs, and offers an accessible figure source
footer. No fictional fixtures, players or actions are encoded in the UI.

On-demand builds use `data/derived/stage5_requested` and
`outputs/stage5_requested` with the same schema and actual selected scope, without
overwriting the 20-club season presentation manifest. The local server uses only
verified complete snapshots and never generates substitute football data.

## Stage 6 validation tables

All are under `data/derived/stage6/`. Each row includes `provenance_id`, resolving
StatsBomb source, competition 11, season 27, actual club match IDs, data/code pins,
retrieval UTC and the combined input hash through SQLite.

`match_splits.csv`: `team_id`, `half` (`first`/`second`), `match_id`,
`provenance_id`. Each club has two disjoint nineteen-fixture sets in actual date
and ID order. No source event is divided across the same club's halves.

`cluster_stability.csv`:

| Column / exact field family | Definition |
|---|---|
| `team_id`, `team`, `setpiece_type` | Actual club and recorded restart type |
| `first_matches`, `second_matches` | Actual fixture counts in each half, including observed zero-event matches |
| `first_n`, `second_n` | All recorded type events in that half |
| `first_eligible_n`, `second_eligible_n` | Rows meeting the unchanged clustering geometry guard |
| `first_k`, `second_k` | Independently selected KMeans k, not aligned family labels |
| `first_to_second_ari`, `second_to_first_ari` | Label-invariant transferred-vs-independent partition agreement on opposite-half real rows; NaN if not comparable |
| `first_to_second_comparable_n`, `second_to_first_comparable_n` | Events assigned by both relevant partitions |
| `first_to_second_unseen_category_n`, `second_to_first_unseen_category_n` | Eligible held-out rows with a category absent from training; no invented assignment |
| `first_to_second_unclassified_n`, `second_to_first_unclassified_n` | All transferred -1 labels, including unsuitable source geometry |
| `first_to_second_reason`, `second_to_first_reason` | Diagnostic definition or explicit insufficient/nontrivial-partition reason |
| `first_method_ari`, `second_method_ari` | KMeans/HDBSCAN partition comparison inside each half; not HDBSCAN held-out prediction |
| `status` | Partition agreement only, unstable partition, or not comparable |
| `confidence`, `confidence_reason`, `ci_reason` | Low structural diagnostic; ARI has no supplied sampling CI; not tactical validation |

`press_stability.csv`:

| Column / exact field family | Definition |
|---|---|
| `team_id`, `team`, `metric`, `unit` | Source club and declared Stage 4 metric/unit |
| `first_estimate`, `second_estimate` | Eligible numerator/denominator sums for the actual half |
| `first_ci_low`, `first_ci_high`, `second_ci_low`, `second_ci_high` | Conditional 90% actual-match-block bootstrap bands |
| `first_n`, `second_n` | Original known supporting trial/event/episode counts, not resample size |
| `first_matches`, `second_matches` | Nineteen actual catalog fixtures per half |
| `first_unknown_n`, `second_unknown_n` | Unknown source trials excluded from the eligible denominator |
| `first_valid_bootstrap`, `second_valid_bootstrap` | Finite denominator replicate counts |
| `difference`, `difference_low`, `difference_high` | Last-minus-first point difference and 90% conditional band |
| `bootstrap_p`, `bootstrap_q` | Exploratory sign-tail diagnostic and BH adjustment across 460 comparisons |
| `supported` | Known support and actual-match guard passed in both halves |
| `status` | FDR-guarded exploratory shift, insufficient evidence, or no shift detected (not equivalence) |
| `confidence`, `ci_reason` | Low diagnostic and valid-band / insufficient-known-denominator reason |

`manual_video_audit.csv`: `audit_number`, `family`, `team_id`, `team`, `pattern`,
`flag_reason`, `n`, `event_ids` (JSON full actual cohort), `review_examples`
(JSON list of actual `match_id`, `event_id`, `period`, `timestamp`, `type`),
`video_review_status`, `review_question`, `provenance_id`. The ten flagged pattern
selections and fifty examples use fixed-seed sampling without replacement.
A printed source timestamp is not verified video time.

`summary.json` and `run.json` expose actual counts/statuses, input hashes, clean
code identity and audit-scope keys. `data/validation.json` in the public static
site contains only derived group/metric diagnostics and source scope records;
raw event UUID audit cohorts remain local.

Reproduction: `data/derived/reproducibility/verification.json` includes both
exact scientific result hash maps (`sha256`, `rows`, `columns` per table), the
explicit scope-normalised audit keys `provenance_id` and `source_provenance_id`
(no excluded CSV columns), source manifests, pipeline/driver commits and platform,
log paths and any differences. `outputs/portfolio/` contains the local two-page
PDF draft, two rendered PNG pages, attached/separate full-scope `evidence.json`,
manual audit CSV and handover; its hashes are in `data/derived/portfolio/manifest.json`.

## Ten-season result and public JSON schemas

The public JSON files are derived from the pinned source caches. JSON missing
values are `null`; they never become invented zero scores, appearances or events.
OpenFootball supplies no StatsBomb competition/season/match IDs: its scopes use
provider competition/season strings and actual source JSON pointers or line
references. New `of-...` club IDs are explicitly internal UI identifiers.

`results/<competition>-<season>.json`: `provenance_id` resolves that entire pinned
provider file; `matches` contains the actual selected rows:

| Field | Meaning |
|---|---|
| `date` | Provider ISO fixture date |
| `home`, `away` | Internal club IDs in provider first/second order; UCL finals may be neutral |
| `score` | Reported final score before shootouts, including extra time where provided; not a verified per-90 result |
| `detail.ft`, `detail.ht`, `detail.et`, `detail.p` | Separately recorded FT, half-time, extra-time and shootout pairs; null means not recorded/not applicable |
| `round` | Provider round/stage label, without invented progression or table position |
| `ref` | Exact `/matches/N` pointer or `line:N` source reference |
| `basis` | Provider FT, explicitly provided ET or unqualified text-result reason |

`data/history-index.json`: `schema_version`, `generated_at_utc`, `code_commit`,
`code_dirty`, `code_tree_sha256` describe the export. `window`, `last_five`,
`score_definition`, `ci_unavailable_reason`, `synthetic_observations` define the
historical evidence layer. `analytical_figure_code` and `analytical_data_commit`
preserve the actual cached event-figure lineage. `validation` points to its
separate file/run. `clubs`, `seasons` and `event_coverage` are defined below.

A club record has `key` (declared country/name identity), `id` (real existing
StatsBomb ID or labelled internal `of-...` key), `name`, `country`, `raw` (retained
source name), `aliases` (explicit known source names) and `palette`. Palette
`colors`, `pattern`, `source`, `reference_entry`, `basis`, optional `season` and
`kit_source` describe digital references and any approximation. A neutral palette
is labelled unverified; these are not manufacturer-certified fabric codes.

A season record has `competition`, `season`, `matches` (entire provider-file
fixture count), `file`, `source`, `provenance_id` and `totals` keyed by actual club
representation. `source` contains `repo`, `commit`, `path`, `url`,
`retrieved_at_utc`, `sha256` and `git_blob` for the exact selected input.

Club totals are `played`, `W`, `D`, `L`, `gf`, `ga`, `gd`, `clean_sheets`,
`failed_to_score`, and chronological `form` (last five observed match outcomes).
`points` is `3W+D` only for La Liga and null for UCL. `first`/`second` split the
actual provider listing and each has `played`, `W`, `D`, `L`, `gf`, `ga`.
Shootout goals never enter goals or W/D/L. These are descriptive censuses with
`NOT_APPLICABLE_DESCRIPTIVE_CENSUS`, not a predictive confidence estimate.

Event-coverage records have `competition`, `season`, `catalog_matches`,
`by_club` (linked catalog fixture counts), `source_url`, `data_commit`, `sha256`,
`retrieved_at_utc` and `pattern_confidence=NOT_ESTIMATED_AVAILABILITY_ONLY`.
An absent club/season linkage is not zero football activity or a tactical model.

`data/actors-2015-16.json` is explicitly La Liga 2015/16. `clubs` contains
`pressures` and `restarts` censuses: each has `players` (`name`, `events`,
`matches`), `unknown_actor_events` and `total_events`. `provenance` is keyed by
club and contains its actual `match_ids` and `provenance_id`. Root code/data
identity, retrieval UTC, `upstream_runs`, `upstream_sha256`, `measure` and
`ci_unavailable_reason` record the exact aggregation and guard. No current squad,
player ability or minutes adjustment is asserted.

`data/reconciliation.json` lists thirteen actual defective export records, with
`competition`, `season`, `date`, `first`, `second`, `export_score`,
`upstream_reported_score`, `upstream_penalties`, `export_url`, `export_record`,
`selected_url`, `selected_record` and `action`. Both entire 2024/25 selected
sources are replaced by their complete pinned upstream text files; this is not
manual score filling or a per-row inference.

`data/raw/results/manifest.json` preserves provider/licence/policy metadata and
all 25 exact original source/licence entries: `repo`, `commit`, `path`, `bytes`,
`git_blob`, `url`, `retrieved_at_utc`, `cache_path`, `sha256` and
`selected_for_analysis`. Nonselected defective JSON remains available for audit.
The public asset manifests record exact byte length and SHA256 per exported
file. None of these manifests relicense raw StatsBomb event data.
