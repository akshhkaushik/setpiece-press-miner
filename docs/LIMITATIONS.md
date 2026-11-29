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
  The timing review and unresolved supplied DOI are documented in COMPLETION.md.
* Clusters will be hypotheses. No causal claims or unsupported marking-style claims.
* Stages 2–4 extraction, exploratory clustering and conditional rates are implemented.
  Stages 5–7 include dashboards, A4 briefs, split-half validation and portfolio packaging.
  Optional external video review has not been performed; its real-event audit queue is ready.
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

The pinned source also contains event files absent from every downloaded match
catalog. `unlinked_event_coverage.csv` validates/counts each separately: match_id,
competition_id/season_id = NaN, missing_scope_reason = MATCH_NOT_IN_CATALOG,
the standard event-count columns, has_360_file and provenance_id. No competition
assignment is inferred. Summary fields unlinked_event_files/unlinked_event_counts
and all_downloaded_event_files/all_downloaded_event_counts distinguish catalog
coverage from the entire downloaded event corpus; all_downloaded_matches_with_360_file
counts 360 file presence for the latter. These files are not team/league-baseline inputs.

Stage 2: attacking direction is a source-coordinate convention; the reference
frame must be specified when combining opponents. Draft zones are analyst
choices awaiting review. Event contact/pressed-player identities are conservative
proxies, not tracking observations. Missing links and short or inconsistent time
windows stay unknown. A pressure–regain association is not causal press success;
overlapping pressures may share a regain. Source event timing limits threshold
interpretation. The known-match corner check audits JSON, not video. No curve
is guessed from foot alone, and no current Barcelona tactics are claimed from
historical 2015/16 data. Routine families remain exploratory hypotheses, with conditional confidence only.

Stages 3–4: modelled delivery families are exploratory hypotheses and cannot
identify coordinated off-ball routines. Conditional match-bootstrap intervals
do not cover annotation bias or cluster-selection uncertainty. A zero-variation
bootstrap cannot bound unseen rare outcomes and is labelled accordingly.
Method disagreement and sparse match support reduce confidence. Reference-family
mix is comparable only under the shared league codebook. Player totals at
non-shot delivery time, true physical first-touch winners and marking style
remain unknown; visible shot-time teammates are not substituted for totals.
No synthetic football observations are used in analytical outputs. Historical
labelled unit-test fixtures remain separate from all source/derived analysis.

Stage 4: opponent-possession time is event-estimated, excludes unresolved gaps
and is always Low confidence. Unknown clock time is reported without assigning
it to a team. Uncertainty intervals cannot correct missing-time or annotation
bias. Pressure success, source-possession changes, progressive completions and
pre-burst actions are association/proxy definitions. They do not establish true
ball-winning times, coordinated press escapes, causal turnovers or tactical
triggers. Sparse pressure flags do not support a fabricated unpressured control.
Rare positives need five actual contributing matches before Medium confidence.
A selected k at the search boundary is not a global optimum. Split-half diagnostics
expose instability; optional external video review remains an additional source of evidence,
not a completed claim. Stronger tactical conclusions are not inferred.

Stage 5: Design does not strengthen evidence. Medium/Low labels and missing
measurements persist. The A4 six coaching prompts are templated review candidates,
not six established tactical facts. One-match briefs cannot support bootstrap
inference and reuse labelled season families rather than a newly fitted model.
Focal-club versus paired-season interval bounds can differ slightly because
they use different declared real-match resampling scopes. Competition selectors
cannot invent analysis for unprocessed competitions. Local-only sharing,
attribution/logo and source redistribution/commercial restrictions remain in force. MIT now applies to original code; Stage 6 diagnostics
and the explicit analytical reproducibility protocol are implemented.

2026-11-29 public research edition: the user now authorises this specific Vercel
publication. Derived graphics and aggregate summaries are published with source
attribution/logo. Raw event JSON/CSV and cached source data remain local. Earlier
local-only statements describe prior stages, not a prohibition against the newly
authorised publication. No commercial service or raw-data redistribution is added.
Digital club colour references are not certified 2015/16 textile specifications;
Madrid silver and Deportivo blue have explicit UI-interpretation caveats in the
colour registry and public Data & colours panel. Jersey motif artwork is drawn in
CSS, with no generated bitmap, copied kit image, sponsor logo or club crest.

## Historical results are a separate evidence layer

The ten-season window means 2015/16–2024/25, not calendar years or a current-season
feed. “Last five” means 2020/21–2024/25 within that archive. Champions League excludes
qualification rounds. Its fixtures are not interchangeable with league schedules.
No knockout points table or unverified official league ranking is calculated.

Scores are the provider's reported final match score before shootouts. Extra time
is included where provided; some source text omits extra-time qualifiers. The
interface therefore uses **goals per match**, never a verified per-90 claim. Missing
FT, HT, ET or penalty fields remain null and are displayed as not recorded/not
applicable. Shootout goals do not contribute to GF, GA or match W/D/L. A team can
advance on penalties after a drawn match. UCL venue splits are labelled “listed
first/second” because neutral finals must not become home-advantage evidence.

Result counts are descriptive censuses, with CI reason
`NOT_APPLICABLE_DESCRIPTIVE_CENSUS`. They carry no predictive confidence. No
pressing, set-piece, xG or player-quality estimate is derived from a scoreline.
Event-based models remain La Liga 2015/16 only, with their actual Medium/Low
confidence, unknown outcomes and intervals. Partial event catalogs in later seasons
are exposed as availability counts, not fitted tactical findings. Historical
player contribution tables count recorded 2015/16 actors, without minutes or
ability adjustment; they are not contemporary squad lists.

The public site reuses the verified original analytical SVG/PDF assets with their
true code lineage. The season release has a separate code identity, CC0 provider
provenance and complete asset digest; source providers are not mislabeled.


Completed validation does not imply external validity. Chronological opponent mix,
injuries, role changes and annotation coverage can produce first/last-half shifts.
The bidirectional ARI check tests transferred KMeans geometry partitions, not
prospective outcomes. HDBSCAN has no held-out prediction claim and remains Low.
A non-significant pressing shift is not an equivalence result. Bootstrap bands
condition on recorded matches and do not cover timing or annotation bias.
Clean-clone comparison covers exact scientific CSV cells after normalising only
run-specific provenance foreign keys to their verified source scopes; rendered audit footers, UUIDs and timestamps are
explicitly not claimed byte-identical. The tested platform is unchanged.
