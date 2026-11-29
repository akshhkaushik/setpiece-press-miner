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
are intentionally run-specific. Stage 6 compares exact scientific CSV cells after
normalising only random audit foreign keys to verified source scopes; it does not
discard numerical differences.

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

## Stage 2 — coordinate frames and draft zones

The operator's “begin stage 2” instruction is taken as approval to proceed with
the recommended La Liga 2015/16 catalog (competition 11, season 27), with
Barcelona (217) as the focus team. MIT remains unconfirmed; no code license is applied.
All 380 cataloged matches are extracted so inclusion counts can be reconciled to
Stage 1. Focus-team summaries use only its 38 match IDs.

The pinned Events v4.0.0 specification, Appendix 2 (PDF page 23), supplies the
120×80 geometry, y down, penalty area x=102..120 / y=18..62, six-yard box
x=114..120 / y=30..50, penalty spot (108,40) and goal posts y=36,44.
Specifications were read from the already downloaded archive and checked against
its Git blob inventory; no additional football-data transfer was made.

StatsBomb coordinates are actor-relative and already attack left-to-right.
`normalise_location` keeps an actor's own frame in periods 1–4, including extra
time, and rotates an opponent event (120-x,80-y) when a sequence is displayed
from the taking team's frame. It never rotates merely because the half changes.
Period 5 receives NaN / NON_OPEN_PLAY_PERIOD. Missing and out-of-pitch points
remain NaN with reasons; coordinates are never clamped. A separate lateral
mirror (x,80-y) canonicalises bottom-side corners to top-side corners. It is not
an attack-direction correction. Data sanity checks inspect raw restart origins,
including both extra-time periods in cached Italy–England match 3795506 (55/43).
No source orientation is estimated from shot averages or inferred from home/away.

`ZONE_REGIONS` is draft-v1. Bounds are [low,high), except outer pitch edges are
included. These are analyst-defined bins awaiting approval, not established
football truths. Near/far refer to a top-side corner. The three near/core/far
strips partition the physical six-yard box; `six_yard_box` denotes its central
core only. “Back zone” means the far-side deep strip, not an inferred player role.
The labelled map shows all bounds; other space falls into defensive/middle
third or other_attacking_area. There are no overlapping region interiors.

## Stage 2 — restart extraction

Actual restart passes are identified by pass.type; direct free-kick shots are
also included. `play_pattern` is not used to count every event as a new restart.
For each restart, retain the anchor and subsequent raw source-order events in
the same period and same possession with timestamp difference <=15 seconds.
The first event of a new possession is excluded. Events at exactly the cutoff
are included. Missing possession, backwards event clocks, or another restart
inside the same possession truncate the chain and mark it incomplete. Periods
are never concatenated with guessed half-length offsets. Period timestamps are
read directly. Out-of-order source events are not silently sorted or interpolated.

15 seconds is a pragmatic initial-delivery/continuation window that limits
attribution of much later play; it is not a validated universal routine duration.
Sensitivity is explicitly rerun at 10, 15 and 20 seconds. The report compares
counts of observed shots, goals, contacts and incomplete sequences, rather than
claiming the choice is stable without evidence. All thresholds live in config.py.

Taker, taking side, body part, height and source endpoints are retained. Direct
free-kick shot endpoints retain x/y; their z coordinate remains in the raw file.
Inswing/outswing/straight use recorded pass.technique or explicit curve flags;
conflicts yield unknown. Foot and side alone, or a straight line between two
locations, cannot establish actual curve, so no unsupported curve is inferred.

Two follow-up fields are distinct: the literal next event and the next eligible
ball-action event. Contact eligibility is in CONTACT_EVENT_TYPES; administrative
and Pressure events, incomplete receipts and failed recoveries are excluded.
The result is labelled BALL_ACTION_PROXY_NOT_VERIFIED_TOUCH. It establishes
neither the true first physical touch nor that the event's actor won possession.
A defender event is rotated into the restart team's frame. No contact found
inside the bounded chain remains missing; a new-possession boundary touch is
not silently borrowed from outside the defined sequence.

Shots must be by the taking team. All shot IDs and individual xG values/reasons
are stored; `shot_xg` is the first shot's xG, not a sum. No shot gives NaN with
NO_SHOT_IN_SEQUENCE. Goal flag includes goals benefiting the taking team,
including opponent Own Goal Against events. Missing/incomplete chains cannot
be reported as observed zero-shot/zero-goal chains unless a positive outcome
was actually observed. CSV NaN values have explicit reason columns.

## Stage 2 — pressure extraction and regain association

Every Pressure event is retained. Location is its own team's already-normalised
attack frame; duration is top-level duration. Negative durations remain raw and
are NaN / INVALID_NEGATIVE_DURATION in the table. Absent counterpress flags stay
NaN / NOT_RECORDED; absence is not silently converted to false.

A target player is only an unambiguous opposing on-ball actor in related_events
whose action starts during the recorded pressure duration, or whose Carry spans
its start. A pass that started before the pressure is excluded: pressure might
be on its receiver, so the passer cannot be assumed to be the target. Position
comes from the linked event's position, never from the pressing player's own
position. Ambiguous IDs/positions or absent links stay missing with reasons.
This conservative event-link proxy does not establish physical player contact.

A regain proxy requires a later action by the pressing team in a new source
possession owned by that team, in the same period. Controlled-action evidence
is Pass, Carry, Shot, nonfailed Ball Recovery, won/successful-in-play Interception,
or completed Dribble. Source possession IDs alone do not establish a regain.
Restart passes and kickoffs are excluded. Fouls, ball-out markers, offside,
goals, restarts and other stoppages close the live-ball opportunity, with an
explicit reason. Half-end/insufficient observation is censored, not a failure.
Missing ownership and backwards clocks yield NaN outcomes, not failures.

Default N=5 seconds; 3/5/8-second sensitivity is computed for every pressure,
with inclusive cutoffs. A found regain after 5 but within 8 seconds is exported
as max-window evidence while regain_flag is false for the default 5 seconds;
use the named window flags rather than assuming regain_event_id implies success
at every cutoff. The source event clock is a coarse operational proxy, not true
sub-second timing. Multiple pressures can reference one regain; they are not
independent recovery events, nor proof that pressure caused a turnover. No
pressing-performance rates or tactical patterns are inferred in Stage 2.

## Stage 2 — known-match manual raw-JSON check

Match 3825660 (Barcelona–Villarreal, 11/27): inspected the following raw Corner
pass rows individually. Nine total: seven Barcelona, two Villarreal. This is
an event-file audit, not video verification. The integration test checks the
complete ID set and team counts against the extractor. It skips explicitly if
the local real-data cache is unavailable; no real event payload is a test fixture.

| Raw index | Event ID | Team |
|---:|---|---|
| 647 | 7b03fc41-bd61-4fff-a7aa-0ce323586fa6 | Villarreal |
| 753 | a9be036b-ea8a-47f5-a206-6d79d675b09d | Barcelona |
| 840 | cddd587c-8552-46f6-b40f-2dc592f6c9ea | Barcelona |
| 875 | da24d01e-351d-4aeb-92bf-dc723d7a8dea | Barcelona |
| 968 | 5316debf-7762-4cca-9f98-5096c0d34376 | Barcelona |
| 999 | 0d488b74-865a-4d46-b51b-c280414806e5 | Villarreal |
| 1920 | cfd4e893-39ac-4a27-843f-b92f088bbd25 | Barcelona |
| 2232 | 976da827-1b22-45b9-93f9-e17450fcb1b7 | Barcelona |
| 2892 | 949bd4be-e88f-4483-bcf7-2ba24b83fecb | Barcelona |

Every extracted row references its match-specific provenance entry. Summary and
sensitivity rows reference a separate all-catalog or focus-team scope containing
all underlying match IDs, raw input hashes, code commit and library versions.
The zone map is geometry only: its provenance lists match_ids=[] with no sample
or statistical interval, and the complete source/code identity appears in its footer.

## Stage 2 observed validation — 28 November 2026

The complete run and independent source-link audit passed. These are descriptive
counts, not tactical patterns or estimates of current team behaviour. Intervals
are not applicable to the exact extraction census. Default windows: restart 15 s,
regain association 5 s.

| Scope | Type | Matches | Included events | Incomplete / unknown |
|---|---|---:|---:|---:|
| competition_all_teams | Corner | 380 | 3841 | 6 |
| competition_all_teams | Free Kick | 380 | 12062 | 18 |
| competition_all_teams | Throw-in | 380 | 17597 | 22 |
| competition_all_teams | Goal Kick | 380 | 6141 | 6 |
| competition_all_teams | Pressure | 380 | 114081 | 17076 |
| focus_team | Corner | 38 | 221 | 0 |
| focus_team | Free Kick | 38 | 652 | 1 |
| focus_team | Throw-in | 38 | 758 | 1 |
| focus_team | Goal Kick | 38 | 234 | 1 |
| focus_team | Pressure | 38 | 4659 | 693 |

All-catalog provenance: `24fc0f74-5f68-4799-b381-f7f82cde2bf2`; focus-team provenance: `7474b157-e3bb-4888-aa6a-6742efdf60b4`.
Known-match audit provenance: `9dc7f46a-8c6e-47d3-80a9-a74cce3783d4` (9 corners, 7 Barcelona).
Generating code commit: `2f2b258e16d75e0ce2455ae40ee3ef0b1b7e6174`; source commit: `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`.
Retrieved UTC: 2026-11-28T08:19:48.913851+00:00. Full match lists resolve in the provenance table.

The raw data contains 52 selected-catalog restart-chain timestamp reversals and
40 pressure-window timestamp reversals. Affected outcomes stay unknown. The
default pressure window also retains 16,964 source-possession-context conflicts
and 72 period-end censored cases as unknown. Those reason counts reconcile to
17,076 unknown windows. Barcelona has 693 unknown default pressure outcomes.
These are data/definition limits, not evidence that a team pressed badly.

An audit caught a window-specific censoring-label bug; the regression test now
ensures a fully observed 5-second window is not marked censored merely because
the 8-second window reaches half-time. Outcome inclusion counts were unchanged.

Nonfailed Ball Recovery is a controlled-action proxy only when explicit source
ownership has also changed to the pressing team. No missing failure flag is
exported as false. Missing counterpress remains NaN. These rules are not a
claim that the observed regain was caused by pressure.

The 142-test suite passes (99.79% statement coverage across data, geometry and
extractors), including the real-cache known-match test. Independent audit checks
every exported source reference, window boundary and per-window reason; full
details are in stage2/consistency_audit.json. The audit code is retained as local
verification work, not an additional analysis module.

## Stages 3–4 authorization and real-data boundary

The owner explicitly requested real observations, careful Stage 3 completion,
implications/conclusions, and continuation through Stage 4. This supersedes the
previous stop between those two stages. No further input is required for this
scope. Use the selected 380-match La Liga 2015/16 catalog and Barcelona focus,
with draft-v1 zones retained as explicit analyst definitions. Do not publish,
upload, use paid/login-only sources or extend into the dashboard/PDF stage.
Existing labelled synthetic unit fixtures remain isolated software checks. New
mining verification uses the actual cached data. No synthetic football rows,
simulated outcomes, interpolation, oversampling or numerically imputed players
are used in analytical tables, examples, plots, implications or conclusions.

## Stage 3 — delivery features, two methods and honest inference

Rebuild every Stage 2 restart chain from the checksummed raw events and compare
its source IDs, shot IDs, xG values and outcomes before fitting. Retain all
39,641 source restarts, including missing-core/unclassified cases; never repair
a missing endpoint. Feature rows remain linked to their original event UUIDs.
The input count is verified from the source, not generated as training data.

Cluster inputs: observed start/end coordinates (bottom corners mirrored to top),
continuous endpoint-derived length in StatsBomb units, start/target grid zones,
recorded pass-height category, recorded curve category and pass/direct-shot mode.
Numerical geometry uses fixed pitch-dimension scales with weight 2; categorical
inputs are one-hot encoded. Weight sensitivity is 1/2/4.
Structural non-pass height and unrecorded categories are explicitly distinguished
in a separate model category, leaving raw height NaN and its reason intact.
Missing numerical core features make a row unclassified. No numerical imputer
is used. The raw feature table also records contact zone and outcomes, but they
are excluded from clustering to avoid grouping by later defensive response,
shots, goals or xG. Taker identity is not a routine label.

Total attackers at delivery remain NaN: no 360 exists in this season, and later
shot frames cannot reconstruct earlier corner positions. At a direct-shot anchor,
a contemporary shot frame can count only visible teammates in the box, excluding
the shooter. That count is explicitly a partial snapshot, not total attackers;
it is not substituted for missing total counts or used as a sparse cluster input.
Near/far zone names apply to canonical corners; for other restart types these
are fixed upper/lower grid cells, not claims about proximity to their taker.

Per team and restart type, compare KMeans with scikit-learn HDBSCAN. KMeans:
k=2..min(8,n//5,unique feature rows), n_init=20, max_iter=300, random_state=42.
Record every candidate, inertia, iterations, minimum cluster size and silhouette.
All eligible events are fitted. Silhouette uses all rows up to 500; for larger
groups, a seeded sample of actual rows includes each fitted cluster, with every
sample event ID exported. It is diagnostic subsampling, not synthetic training.
Choose the highest silhouette among candidates whose clusters all contain at
least five events; use a single broad family if no score >=0.20 is supported.
A single family is explicitly not proof of a repeated off-ball routine.

HDBSCAN uses min_cluster_size=5, min_samples=5, Euclidean distance and one job;
allow_single_cluster=False. Noise/small groups remain rare/unclassified. Compare
partitions using adjusted Rand index including noise and, where meaningful,
common-assigned events. A trivial single partition is not reported as perfect
agreement. Check minimum-size sensitivity at 3/5/10; the accepted default remains
five. Canonical cluster IDs are assigned by median target coordinates for
repeatability, not by outcomes. Representative examples are actual recorded
events nearest a fitted centre; no averaged/centroid delivery is displayed as a
real example. A centre is a model parameter, not an additional football row.

Two independently fitted team-local label numbers have no shared meaning. A
separate competition-wide KMeans reference model per restart type supplies
comparable reference-family mix. It fits all eligible competition deliveries;
HDBSCAN comparison is per team/type, not silently claimed for this codebook.
Short-delivery counts use 15 source units with 10/15/20 sensitivity, but the
arbitrary binary threshold is excluded from clustering in favour of length.

Cluster frequency denominator is all recorded team/type restarts, including
unclassified. Outcome rates exclude incomplete or missing chains. Sequence xG
sums all source shot xG values; a complete no-shot chain contributes an explicit
structural zero, not an imputed shot value. Missing xG remains NaN. Each rate
reports events, distinct contributing matches, excluded observations and interval.

Use 1,000 seeded observed-match block resamples and 90% percentile intervals.
Resampling repeats actual match blocks as statistical weights; it does not
create events, player positions or synthetic football data. Local summaries use
that team's actual match list. Team-versus-other-team comparisons jointly
resample all 380 season matches, preserving both sides of each match. The
baseline excludes focal-team deliveries but retains other teams' observations
from those same matches. Intervals are conditional on fitted clusters/definitions
and do not capture cluster-selection uncertainty or annotation bias.

Fewer than five contributing matches, insufficient valid bootstrap replicates
(<90%), or no eligible denominator give NaN bounds with a reason. A degenerate
observed bootstrap is labelled as unable to bound unseen events; it is not proof
that an unobserved goal/rare event is impossible. Medium evidence additionally
requires >=20 relevant observations, >=10 matches, a nondegenerate interval and,
for local families, adjusted Rand >=0.60 and a supported split. Otherwise use
Low. No High label is issued before the later stability audit.

For league comparisons, an unusual flag requires a 90% difference interval
excluding zero plus sufficient sample/evidence and exploratory BH q<=0.10.
Approximate two-sided p-values use the centred observed-match bootstrap
(|bootstrap difference - observed difference| >= |observed difference|), with
finite-replicate correction. BH is applied within declared metric families.
These are exploratory guards, not exact confirmatory tests or causal claims.
The k-search, interval, sample and size choices are all declared in config.py.

Defensive tables report recorded landing zones, shots/goals and xG against with
intervals. The share whose first recorded ball-action actor is the defender is
only an action-order proxy. True physical first-contact win rate and zonal/man
marking style remain NaN with explicit reasons. They are not filled from that
proxy. No conclusion asserts a preplanned full routine from event geometry alone.

Primary API references verified for pinned scikit-learn 1.7.2:
https://scikit-learn.org/1.7/modules/generated/sklearn.cluster.KMeans.html
https://scikit-learn.org/1.7/modules/generated/sklearn.cluster.HDBSCAN.html

Stage 3 pre-final audit: group-standardising an almost-constant corner-origin
coordinate amplified source precision/rare origin anomalies and let two atypical
anchors dominate every league candidate split. Replace that scaling with x/120,
y/80 and length/hypot(120,80), multiplied by declared geometry weight 2 (sensitivity
1/2/4). This was a pre-outcome geometry correction, not selection for favourable
results. Never snap or replace source coordinates. Recorded Corner/Throw-in/Goal
Kick origins receive a distance-to-legal-origin-area check, tolerance 2 source
units with 0.5/1/2 sensitivity. Atypical anchors remain in raw/feature/count tables
but are excluded from routine fitting and eligible set-piece outcome comparisons.
Free kicks have no fixed origin area. Every exclusion has a reason and actual ID.

## Stage 4 — recorded pressing, possession proxies and bounded outcomes

Use every selected raw Pressure event. Before analysis, re-extract all 380
matches and compare every Pressure UUID and each 3/5/8-second flag with Stage 2.
No pressure annotations are created from nearby actions. Each on-ball action
in the separate under_pressure_actions table must actually have
under_pressure=true. Absent under_pressure/counterpress stays unknown; there is
no imputed unpressured comparison group. All 20 clubs receive summaries and an
other-19-team pooled baseline. Descriptive census counts are not inferred tactics.

### Estimated defensive minutes

Exact opponent-possession minutes cannot be obtained without a continuous live
clock. The explicitly Low-confidence substitute uses adjacent, positive,
same-period event-clock intervals owned by the source possession_team. An
observed restart or controlled in-play action establishes live play; known
stoppages end it. Coded pauses contribute structural zero live exposure. A
stopping flight contributes only its valid recorded duration, bounded by the
next event clock. A missing/invalid stopping-flight duration is unresolved.
Intervals exceeding 30 seconds without a source duration spanning them are
unresolved, not capped or interpolated. Sensitivity is 15/30/60 seconds.

Backwards timestamp pairs are exported verbatim in clock_anomalies.csv and
excluded. Maintain the previously accounted clock high-water mark to avoid
counting overlapping time after the reversal; any newly uncovered tail is
unresolved. Do not extrapolate a bad late-match timestamp backwards across an
otherwise valid half, sort away the error, or repair the timestamp. The raw
source is unchanged. There is no claim that interval boundaries are true
sub-second changes of control. Unknown live-clock seconds are reported per
match and are not allocated to either team. Known pauses are excluded, so
assigned plus unresolved time need not equal elapsed match time.

Intensity = count of located Pressure events with actor-frame x>=40 / (sum of
assigned opponent-owned live seconds / 60). Its denominator is opponent exposure,
not match duration. Report unresolved clock time separately. The bootstrap
covers variation between matches, not annotation error or missing-time bias;
therefore this intensity estimate is always Low confidence. Unknown exposure
could bias both teams differently. It is not a verified tracking-based PPDA or
continuous possession-time measurement.

### Height, pressure windows and counterpressing

Mean pressure height = sum recorded x / number of located pressures. Third
shares use [0,40), [40,80), [80,120]. A mean x is a summary, not a defensive-line
location. Press-window regain rate = known positive flags / known flags, with
unknowns separately counted; the Stage 2 3/5/8-second, restart/clock/censoring
rules remain unchanged. High-regain-after-pressure rate uses the same known
windows and requires regain actor-frame x>=80. A positive flag with unknown
regain location is unknown for that metric. Several pressures may share one
regain; match-block bootstrap retains within-match dependence.

Distinct regain proxies are a separate unit: first controlled action by the
source owner after an opposing source-possession owner, within a live,
unambiguous context. Deduplicate by real match/period/possession and actual
regain UUID. Restarts, missing prior live context, noncontiguous possessions and
poor timeline context remain excluded with reasons. A restart first action is
recorded as ineligible rather than promoting a later carry in that possession
to an open-play regain. This is not a directly observed tackle-win timestamp.

Counterpress annotation counts use actual true flags only. Group annotated
pressures by pressing team, period and opponent source possession. Link only
to an eligible controlled opposing ownership change whose prior owner is the
pressing team. Confirm at least one annotation within five seconds after that
loss proxy. Count a controlled live return within five seconds of the LOSS,
not five seconds of an arbitrary pressure. Unknown linkage, ineligible return
context, timing mismatch and period censoring remain NaN. Return episodes are
distinct; an annotation count and an episode regain rate have different units.

### Opponent build-up, observed routes and completion semantics

Build-up population: actual flagged on-ball actions starting at x<=40 in that
actor's own attack frame, with actor equal to source possession owner. Per-pass
completion and long-ball rates use the Pass subset. The named source pass
outcome remains raw/NaN. One explicit schema convention is decoded in a SEPARATE
derived completion flag: StatsBomb Open Data Specification v1.1, page 28 states
that a missing pass outcome means a completed pass. The completion reason says
SCHEMA_DEFINED; this is a source-contract interpretation, not statistical
imputation. Incomplete/Out/Injury Clearance/Pass Offside are recorded failures;
unknown/unrecognised named outcomes remain NaN. Sparse flags have no analogous
silent false conversion. A flagged pass can concern pressure on its receiver.

Long ball = Euclidean distance between observed pass endpoints >=30 StatsBomb
units (25/30/35 sensitivity). Preserve raw pass.length separately; do not borrow
or fill a missing endpoint. Progressive-completion proxy = known completion
AND observed end_x-start_x>=10 (5/10/15 sensitivity). Group routes by actor
own-third start channel, recorded height and recorded pass type; an absent type
gets an explicit derived ordinary_untyped_pass category while raw type stays
NaN. These are recorded progressive completions, not verified escapes through
a coordinated press or tactical line breaks. Rank routes by successful
observed COUNT, not by an extreme small-sample rate. Minimum 20 known passes and
10 contributing matches; display smaller groups in tables as Low and do not
promote them. Sample sensitivity 10/20/30, holding match support fixed.

Build-up loss-before-shot uses source-possession episodes containing at least
one qualifying flagged own-third action. If that source possession reaches a
recorded own shot it is not a pre-shot loss. Otherwise, observe the next source
owner in the same period. Different owner means a loss-before-shot proxy,
including dead-ball changes; same owner is false. Noncontiguous possession,
backwards internal clock or unobserved next owner stays unknown. This is not
an individual pass turnover and does not establish that pressure caused loss.

### Bursts and preceding actions

Within team/period/source possession and original event order, form
nonoverlapping greedy groups of >=3 actual pressures with consecutive gaps
<=2s and total span <=5s. Negative gaps break a group. Vary one definition at
a time: minimum 2/3/4, gap 1/2/3s, span 3/5/8s. The first recorded presser is
exported with actual UUID and player name if present; it is not a claim of
leadership, tactical initiation or intent.

Look back from the first recorded burst pressure for the nearest recorded
opposing Pass or Miscontrol in the SAME source possession, period and within
five seconds. A miscontrol is bad_touch. Recorded throw-ins/goal kicks take
priority over direction. Otherwise a backwards pass displacing x by >=5 units
is back_pass; other recorded passes are other_pass. Missing geometry, ambiguous
ownership, backwards clock or no qualifying action is unidentified, retained
in all-burst denominators. Lookback sensitivity 3/5/8s and backward displacement
0/5/10. These are predecessor associations, not proved tactical triggers.

### Post-regain output and inference

High regain = eligible distinct controlled-possession proxy with recorded x>=80
(sensitivity 75/80/85). Starting at its actual anchor, collect same-period,
same-source-possession events for up to 10 seconds or until stoppage/possession
end. Sensitivity 5/10/15. Include an actual anchor shot if present. Record every
sequence/shot UUID. Backwards internal clock makes an incomplete outcome unknown.
Sum all recorded source shot xG; a complete observed no-shot chain contributes
explicit structural zero. A missing source shot xG stays NaN. Repeated
sensitivity windows are not new independent regain observations.

All pattern rates/means use 1,000 actual-match bootstrap weights, seed 42, 90%
intervals and the Stage 3 invalid/degenerate interval rules. Medium also requires
20 known observations, ten matches, a nondegenerate interval and nonzero
numerator contributions in at least FIVE matches; this prevents one goal or
one rare trigger acquiring Medium confidence from a large negative denominator.
This applies to Stage 3 summaries too. No High confidence is assigned before
Stage 6. An interval for an observed zero cannot bound unseen rare events.

Team/match contributions sum actual eligible numerator and denominator values
before paired season-match bootstrap; the skeleton consists only of the 760
real team/match pairs. No qualifying events in an observed match is a structural
COUNT zero, while unknown event outcomes add to unknown_n rather than failed
trials. n is reset to actual supporting events/episodes (not the 38 aggregated
rows). Each metric's units are exported. League metric differences use the
other 19 teams and exploratory BH q<=0.10 over all team/pressing-metric
comparisons, plus interval exclusion and the confidence/sample guards.
Geometry and event-clock proxies cannot be made causally reliable by a small q.

A burst PREDECESSOR category additionally needs >=20 actually observed category
occurrences across >=10 matches before Medium, not merely twenty total bursts
in its denominator. nonzero_n and nonzero_matches make that support visible.
A six-event back-pass category therefore remains Low even if its overall burst
sample is larger. This is a descriptive support guard, not a claim of a proved
trigger. Sparse sensitivity-table fields belonging to other named families are
explicitly structural NOT_APPLICABLE; descriptive route-support counts have no
pattern interval and say so in ci_reason.

Stage 3 local-family confidence also uses the observed geometry sensitivity:
minimum KMeans adjusted Rand agreement with default over declared weights
1/2/4 must meet the same named 0.60 partition-agreement guard. Otherwise the
family is Low, even if the two default methods happen to agree. Actual minimum
ARI and the stability reason are exported in every routine summary, and the
review reports them. This does not replace Stage 6 split-half/video validation.

## Stage 5 — local visual layer and A4 evidence briefs

Approved by the user on 2026-11-29. Use the integrated Codex Sites design guidance
for the local dashboard and the PDF skill's render/inspect workflow for the A4
brief. No Site registration, Canva upload, publication or remote model service.
The selected dashboard framework is Streamlit 1.67.0, matching the earlier
recommendation. It retains the Python project and a real-data workflow rather
than adding a second application stack. Native tabs preserve accessible controls;
state-aware tabs execute only the active view. Native Streamlit AppTest and actual
browser inspection check the controls and responsive layouts.

Primary interface references checked against the installed pinned implementation:
https://docs.streamlit.io/develop/api-reference/layout/st.tabs
https://docs.streamlit.io/develop/api-reference/caching-and-state/st.query_params
https://docs.streamlit.io/develop/api-reference/widgets/st.selectbox
https://github.com/streamlit/docs/blob/main/content/develop/api-reference/configuration/config-toml.md

The design uses the existing colour-blind-safe palette and DejaVu Sans family.
Both font weights and the original StatsBomb logo are embedded locally; no
remote fonts, photos or invented football illustrations. Repeated cards share
spacing, typography and visible confidence labels. Body text in the dashboard
is 16px; regular labels and chart captions are 14px, secondary provenance 12px.
Reduced-motion preferences are respected. Small-screen cards stack, and dense
scientific comparison charts can be panned within their own frame. Meaning is
carried by text and marker shapes as well as colour. Every HTML figure has alt
text and a source footer whose expandable details print the full actual match
list, data/code commits, retrieval UTC and provenance key. A4 PDFs embed the
same font, render to PNG with Poppler, and print every actual focal match ID.

Source loading verifies every used Stage 3/4 CSV against its complete run manifest,
and verifies the raw catalog checksum. A mismatch fails loudly; no demo/synthetic
fallback. Presentation does not refit clusters or alter source outcomes. The
original analytical code commit and new render code commit are recorded separately.
CSS and HTML source files also enter the analytical source-tree fingerprint so
that style edits require a new clean reviewable presentation build.

Build 20 actual club-season briefs and one actual known-match brief. Any cataloged
club/match combination can generate a brief on demand. A season brief uses actual
family assignments and the original local-family/defensive/route statistics.
The four brief metrics (mean pressure x, attacking-third share, known-window
5-second regain rate and event-estimated intensity) are recomputed as ratios
of the recorded team/match contributions, resampling only the focal club's actual
38 matches. This keeps its printed input scope truthful and compact. The dashboard's
league comparison charts retain the paired 380-match bootstrap from Stage 4, so
bounds can differ slightly from the club-only brief without any point-estimate
change. A4 does not print other-club baseline results under a 38-match footer.

For a one-match brief, filter the actual feature/contribution rows to that match.
Retain the season family labels explicitly as season labels, without claiming a
new supported one-match cluster. Recompute the observed numerators/denominators;
all confidence is Low and interval bounds remain NaN with the existing too-few-
matches reason, serialized as JSON null with the reason retained. No season
interval is borrowed and no extra matches are generated.

Top three family cards rank Corner before other restart types, then actual
frequency. The dashboard exposes every retained family for the selected type and
method, plus the rare/unclassified count and underlying UUIDs. All arrows are
actual canonical delivery start/end pairs. Arrow opacity follows the family's
observed share; fixed target bins count observed endpoints with no smoothing.
No model centroid is plotted as an observed action. Conceded endpoints are coloured
by the actual target-zone shot rate; marker shape also identifies recorded shots.

The two defensive targets are review candidates, not proven weaknesses. Prefer
cohorts meeting the declared event/match sample support, then Corner destinations
and higher observed shot rate; retain each original confidence label. The three
'how to attack' prompts use two such destination cohorts and the most frequent
eligible observed progressive-completion route. The three 'how they will attack'
prompts use the three actual family cohorts. Every claim is a fixed template
filled from the same numerical evidence object used by charts, with n, interval
or unavailable reason, confidence and actual event IDs. If no further eligible
cohort exists, print insufficient evidence (n=0 descriptive absence), never a
fabricated recommendation. Neither group asserts causation, verified marking
faults, line breaks or current-team tactics.

The match drill-down lists actual restart/pressure UUIDs and complete sequence
UUID lists. Its raw JSON selector can inspect every actual event in that match,
including opponent passes and shots, rather than only the primary anchor types.
CSV downloads preserve NaN and reason columns. Data Quality shows actual coverage,
missing measurements, origin exclusions, unknown windows and all backwards clock
pairs, with source/code audit details. Competition/season controls enable only
the analysed 11/27 scope; other competitions are not represented with fake data.

Run the server on 127.0.0.1 only. Disable browser.gatherUsageStats in both tracked
configuration and the make command. Use no external asset requests, API keys or
cloud persistence. A stale/incomplete presentation or changed analytical/source
fingerprint must block use and direct the analyst to rebuild. Stage 6 now supplies
clean-clone analytical comparison, split-half diagnostics and the optional local
video-audit queue below. No external video review or High-confidence labels are claimed.

## Stage 6: chronological repeatability and independent rebuilds

For every analysed club, sort its actual catalog fixtures by `(match_date,
match_id)` and split the 38 fixtures into first 19 and last 19. This follows actual
chronology, not provider nominal matchday, event order across unrelated matches
or a random event split. Club-specific halves may overlap another club's halves;
this is not a league-wide train/test prediction benchmark.

Independently fit both halves for every club/restart type using the unchanged
feature definitions, minimum sizes, k search, fixed seed and geometry scales.
Retain the selected KMeans estimator, training-only OneHotEncoder and canonical
label mapping. Transfer each training model to the other half's real eligible
rows. A category never observed in training yields -1 with
`UNSEEN_TRAINING_CATEGORY`; it is not silently zero-encoded or assigned a novel
cluster. No goal/shot/outcome label enters the model.

Compare transferred KMeans labels with the opposite half's independent fitted
partition using adjusted Rand index (ARI), in both directions. Compare only rows
assigned by both codebooks; publish their count, all unclassified/unseen counts
and the two independent k values. Require at least 20 common events, a nontrivial
partition on each side, at least ten actual matches in each half, and both ARIs
at least 0.60. Otherwise report `UNSTABLE_PARTITION` or `NOT_COMPARABLE` rather
than disguising a broad single cluster as perfect stability. ARI is a structural
diagnostic, with `ARI_DIAGNOSTIC_NO_SAMPLING_INTERVAL`; agreement is not external
validation or a predicted outcome. HDBSCAN is independently fitted in both halves
and its within-half agreement recorded; no out-of-sample density classifier is
claimed, and its presented families remain Low.

For all 23 Stage 4 pressing metrics in all twenty clubs, use the original actual
match contribution table. First/last-half estimates are sums of recorded
numerators divided by sums of eligible denominators. Unknown trials are retained
in separate counts. Independently resample the nineteen actual whole-match
blocks in each half 1,000 times (seeds 42 and 43); ninety-percent percentile
intervals condition on the observed match/annotation definitions. The last-minus-
first difference draws provide its interval. The sign-tail bootstrap diagnostic
has floor `2/(valid_draws+1)`; Benjamini-Hochberg q-values are computed across all
460 club/metric comparisons. A shift flag needs adequate known support, at least
ten matches per half, a difference interval excluding zero and q <= 0.10.
This is exploratory; a missing flag is not an equivalence or stationarity test.
Event-clock intensity remains Low independently of this check.

Presentation reads validation only when its exact upstream/artifact hashes match.
An unstable/unsupported local family or flagged/unsupported pressing comparison
is downgraded to Low, never upgraded to High. Original point estimates, unknown
counts and intervals are preserved. The original source tables remain immutable;
the new presentation dependency records the validation input hashes.

The optional manual audit is stratified random sampling with seed 42: five
flagged KMeans delivery families and five flagged core-pressure patterns. The
pressure pool includes detected shifts and explicitly Low event-clock intensity
proxies. Sampling is without replacement within each pool. For each pattern,
retain its full actual supporting event UUID cohort and sample five distinct
actual examples, resolving period/time/type back to the checksum-verified raw
JSON. Ten patterns/fifty examples are printed locally with an explicit
`NOT_PERFORMED_NO_VIDEO_SUPPLIED` status. No fabricated video judgments, reviewers
or off-ball observations are supplied.

The supplied SportRxiv DOI could not be resolved and is not treated as a read
source. The primary paper [Synchronization of passes in event and spatiotemporal
soccer data](https://www.nature.com/articles/s41598-023-39616-2) describes systematic
and non-systematic temporal annotation errors. This supports the caveat, not a
quantified correction to this StatsBomb sample. Source clocks stay unchanged;
3/5/8-second sensitivity is operational and never a sub-second timing claim.

`make all` executes every stage in order, without network or publication.
Coverage writes its current report under ignored derived data rather than
mutating committed docs. `make reproduce` performs two complete rebuilds in
independent clean local clones using the pinned cached bytes and exact locked
existing environment. Compare all CSV column names, ordered string cells and
missing-value reasons exactly, normalising only `provenance_id` and `source_provenance_id` to their verified
source/match/code/software scopes. No columns or numerical differences are dropped. Random audit IDs,
timestamps, database layout and printed audit footers remain run-specific; their
binary hashes are recorded separately, not falsely declared identical. See
`REPRODUCIBILITY.md` for the executable protocol and resulting manifest.
