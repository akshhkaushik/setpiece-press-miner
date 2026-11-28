# Limitations

* Available open matches are a selected sample. A complete catalog scan does not
  establish representative or complete league-season coverage.
* No tracking data; event locations do not describe off-ball player movement.
* 360 coverage is partial; Stage 1 counts file presence only. Shot freeze frames
  are separate, limited snapshots, not continuous tracking.
* Optional fields can be absent; sparse flags are not silently interpreted as false.
* Structural validation catches malformed data, not every annotation error.
* Zero recorded pressures may reflect annotation-era coverage, not playing style.
* Team match counts vary. No pattern confidence is inferred from coverage alone.
* Human-coded event timing is noisy. No sub-second tactical claims will be made.
  The requested timing research review is scheduled for Stage 6.
* Clusters will be hypotheses. No causal claims or unsupported marking-style claims.
* No tactical extraction, clustering, bootstrap rates, report or dashboard exists yet.
* All job sources except AFC Fylde were readable during Stage 1; that link is gone.
* Data use is subject to the source agreement; source credit alone is insufficient
  to resolve redistribution and commercial-use restrictions.
* Python 3.13.5/macOS ARM64 is the tested platform. Python 3.11+ compatibility is
  declared but not yet tested across multiple interpreters or operating systems.

Negative source durations are retained in raw JSON but are invalid for time-based
metrics. Flattened values are NaN with reason INVALID_NEGATIVE_DURATION.
`negative_duration_events` counts these events. `annotation_anomalies.csv` lists
competition_id, season_id, match_id, event_id, field, raw_value, reason and
provenance_id. No interpolation or sign correction is applied.
