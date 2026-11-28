# Decision log

| Date | Decision | Alternatives | Reason/status |
|---|---|---|---|
| 2026-11-28 | Implement Stage 1 only, entirely locally | Complete all stages in one run | Explicit user stage gate; no network writes or remotes |
| 2026-11-28 | Pin StatsBomb commit `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb` | Floating master | Reproducible input bytes; validate against Git tree |
| 2026-11-28 | Full event census, compressed per-match cache | Small unrepresentative subset; 12.8 GB uncompressed cache | Fulfil all-competition coverage while conserving disk |
| 2026-11-28 | Count 360 availability from pinned tree, omit frame extraction | Unpack 3.2 GB frames | Stage 1 needs file availability; label frame contents unverified |
| 2026-11-28 | Add `scripts/`, lockfile, gitignore and package initializers | Embed pipeline in notebooks | Scripts explicitly requested by Stage 1; support files necessary for requested tooling, no structural module changes |
| 2026-11-28 | SQLite provenance + CSV data tables | Implicit log-only audit | Every exported row can resolve source inputs and code identity |
| 2026-11-28 | Count direct free-kick shots separately and in total free kicks | Pass-only counts | Avoid omitting direct attempts; transparent semantics |
| 2026-11-28 | Preserve absent flags as NaN + reason | Assume False/success | Explicit user missing-data rule; later semantic derivations must be named |
| 2026-11-28 | Flag fewer than 10 team matches for volume only | Tactical confidence label at coverage stage | Provisional warning; not an inferential threshold |
| 2026-11-28 | Recommend Streamlit, defer install/implementation | Plotly Dash | Less local UI scaffolding; needs Stage 5 approval |
| 2026-11-28 | Recommend MIT code license, do not apply yet | BSD-3-Clause/proprietary | Owner explicitly reserves code license choice |
| 2026-11-28 | Flag additional data-license restrictions | Treat README as complete license | PDF restricts redistribution/commercial use; local research only |
| 2026-11-28 | Mark AFC Fylde advert unavailable | Invent/reconstruct requirements | Supplied URL returns 410; no unsupported attribution |

Competition/team selection remains pending the generated coverage and owner approval.

2026-11-28: Full-corpus validation exposed negative recorded event durations.
Keep raw values unchanged; use NaN + INVALID_NEGATIVE_DURATION in the loader,
export event IDs and raw values for audit, and retain valid event-type counts.
Reject malformed/nonfinite durations. Cache the checksum manifest in memory,
reloading when its modification time changes, to avoid repetitive parsing.
Capture every installed package version in provenance.

2026-11-28: Inventory reconciliation found event files with no match-catalog
entry. Validate them and report separate coverage with explicit missing scope;
never infer league membership from IDs or team names. Exclude them from league
and team selection until reliable match metadata resolves the missing linkage.
