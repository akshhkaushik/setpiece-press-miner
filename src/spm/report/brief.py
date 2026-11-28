"""Local review notes generated from saved numbers; the Stage 5 PDF remains gated."""

import math

import pandas as pd

from spm.config import FOCUS_TEAM_ID
from spm.data.provenance import AnalysisRun


def _number(value: float, *, percent: bool = False) -> str:
    if not math.isfinite(float(value)):
        return "NaN (not estimable)"
    return f"{100 * value:.1f}%" if percent else f"{value:.3f}"


def _band(row: pd.Series, *, percent: bool = False) -> str:
    return (
        f"{_number(row.estimate, percent=percent)} [{_number(row.ci_low, percent=percent)}, "
        f"{_number(row.ci_high, percent=percent)}]"
    )


def _provenance_note(run: AnalysisRun) -> list[str]:
    return [
        "",
        f"Source: StatsBomb Open Data. competition_id={run.competition_id}; "
        f"season_id={run.season_id}.",
        f"Source commit: `{run.metadata['data_commit']}`. "
        f"Retrieved UTC: {run.metadata['retrieved_at_utc']}.",
        f"Generating code commit: `{run.identity['code_commit']}`; "
        f"dirty={run.identity['code_dirty']}.",
        "Every table row resolves match IDs and source/input hashes through provenance.sqlite. "
        "All new analysis rows and representative deliveries derive from real recorded events.",
        "",
    ]


def write_stage3_review(run: AnalysisRun) -> None:
    """State supported set-piece observations and limits without inventing coaching prose."""
    features = pd.read_csv(run.output / "features_and_assignments.csv", low_memory=False)
    stats = pd.read_csv(run.output / "routine_statistics.csv")
    choices = pd.read_csv(run.output / "model_selection.csv")
    baseline = pd.read_csv(run.output / "league_comparisons.csv")
    focus = stats.loc[(stats.team_id == FOCUS_TEAM_ID) & stats.method.eq("kmeans")]
    local = choices.loc[choices.team_id.eq(FOCUS_TEAM_ID)]
    geometry = pd.read_csv(run.output / "geometry_weight_sensitivity.csv")
    geometry = geometry.loc[geometry.team_id.eq(FOCUS_TEAM_ID)]
    lines = [
        "# Stage 3 — real-event set-piece review",
        "",
        "This is a historical 2015/16 delivery-family analysis, not "
        "current opposition intelligence. "
        "A delivery cluster is a hypothesis about recorded "
        "deliveries, not proof of an off-ball routine.",
        "",
        f"All {len(features):,} recorded restarts from {len(run.match_ids)} matches were retained. "
        f"{int((~features.cluster_eligible).sum())} have missing core features or atypical "
        "source origins and remain "
        f"unclassified. "
        "No numerical feature imputation, generated events or "
        "synthetic analytical observations were used.",
        "",
        "## Explicit model choices",
        "",
        "| Type | Eligible n | Selected k | Silhouette | "
        "KMeans/HDBSCAN ARI | Density noise n | Why |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in local.itertuples():
        lines.append(
            f"| {row.setpiece_type} | {row.eligible_n} | {row.k} | {_number(row.silhouette)} "
            f"| {_number(row.adjusted_rand_all)} | {row.hdbscan_noise_n} | "
            f"{row.selection_reason} |"
        )
    lines += [
        "",
        "All candidate k values, their actual silhouette sample event"
        " IDs and cluster sizes are in k_candidates.csv. "
        "Every eligible event participates in fitting; silhouette "
        "scoring uses up to 500 seeded real rows. "
        "Density noise and groups below five remain unclassified. "
        "Minimum-size sensitivity is 3/5/10. A selected k=8 reaches the declared "
        "search cap; it is not a global optimum or a count of true routines. "
        "Outcomes, first-contact response, source xG and missing "
        "total-player counts are excluded from the clustering matrix.",
        "",
        "## Barcelona family counts and uncertainty",
        "",
        "Intervals are 90% observed-match block bootstrap, conditional on the fitted assignments. "
        "They do not include uncertainty in the clustering choice. "
        "Low agreement, geometry-weight instability, sparse match support or a degenerate "
        "observed bootstrap keep confidence Low. No family receives "
        "High confidence before the later stability audit.",
        "",
        "| Type / KMeans family | Events / type total | Matches | "
        "Share [90% interval] | Shot rate [90% interval] | xG/restart"
        " [90% interval] | How sure |",
        "|---|---:|---:|---|---|---|---|",
    ]
    shares = focus.loc[focus.metric.eq("frequency_share") & focus.cluster.ge(0)].sort_values(
        ["setpiece_type", "n_deliveries"], ascending=[True, False]
    )
    for _, row in shares.iterrows():
        part = focus.loc[
            focus.setpiece_type.eq(row.setpiece_type) & focus.cluster.eq(row.cluster)
        ].set_index("metric")
        lines.append(
            f"| {row.setpiece_type} K{int(row.cluster):02d} | "
            f"{row.n_deliveries}/{row.n_type_total} "
            f"| {row.n_cluster_matches} | {_band(row, percent=True)} | "
            f"{_band(part.loc['shot_rate'], percent=True)} "
            f"| {_band(part.loc['xg_per_restart'])} | {row.confidence} |"
        )
    agreement_low = int(
        (
            local.adjusted_rand_all.isna()
            | local.adjusted_rand_all.lt(run.parameters["METHOD_AGREEMENT_THRESHOLD"])
        ).sum()
    )
    lines += [
        "",
        f"For {agreement_low}/{len(local)} Barcelona restart types, method agreement is below "
        f"the declared guard "
        "or not comparable. Those families should be reviewed as "
        "tentative alternatives, not fixed team habits.",
        "",
        "## League comparison and implications",
        "",
        "Team-local cluster numbers are not compared across clubs. A "
        "separate common league reference model "
        "provides comparable delivery-mix families. Baselines exclude"
        " the focal team's deliveries, and paired season-match "
        "bootstrap draws retain within-match dependence. An unusual "
        "flag requires interval exclusion, sufficient sample "
        "support and the declared exploratory multiplicity guard. "
        "These are exploratory comparisons, not causal tests.",
        "",
        "| Type | Barcelona xG/restart [90% interval] | Other-team "
        "mean | Difference [90% interval] | Exploratory flag |",
        "|---|---|---:|---|---|",
    ]
    # Keep actual sensitivity results visible before interpreting baseline outcomes.
    location = lines.index("## League comparison and implications")
    sensitivity_lines = [
        "## Geometry sensitivity",
        "",
        "Local family confidence is Low if the minimum adjusted Rand agreement with "
        "the default over weights 1/2/4 is below 0.60 or not comparable. This guards "
        "known definition instability; it is not the later split-half stability audit.",
        "",
        "| Type | Minimum geometry-weight ARI vs default | Interpretation |",
        "|---|---:|---|",
    ]
    for kind, part in geometry.groupby("setpiece_type", sort=True):
        minimum = part.ari_vs_default_kmeans.min()
        label = (
            "Low: partition changes with declared weights or is not comparable"
            if not math.isfinite(minimum) or minimum < run.parameters["METHOD_AGREEMENT_THRESHOLD"]
            else "Conditional family hypothesis; later stability audit pending"
        )
        sensitivity_lines.append(f"| {kind} | {_number(minimum)} | {label} |")
    lines[location:location] = sensitivity_lines + [""]
    xg = baseline.loc[baseline.team_id.eq(FOCUS_TEAM_ID) & baseline.metric.eq("xg_per_restart")]
    for _, row in xg.iterrows():
        lines.append(
            f"| {row.setpiece_type} | {_band(row)} | {_number(row.baseline)} | "
            f"{_number(row.difference)} "
            f"[{_number(row.difference_low)}, {_number(row.difference_high)}] "
            f"| {bool(row.unusual_exploratory)} |"
        )
    flagged = xg.loc[xg.unusual_exploratory]
    if flagged.empty:
        lines += [
            "",
            "Conclusion: no Barcelona xG-per-restart difference passed "
            "all declared exploratory guards. "
            "The recorded family frequencies can guide video review; they"
            " do not justify claiming a superior or inferior routine.",
        ]
    else:
        for row in flagged.itertuples():
            lines += [
                "",
                f"Observed comparison to review: {row.setpiece_type}, n={row.n} complete eligible "
                f"restarts, "
                f"{row.n_matches} contributing matches, xG/restart difference "
                f"{_number(row.difference)} "
                f"[{_number(row.difference_low)}, {_number(row.difference_high)}], exploratory "
                f"q={row.bootstrap_q:.3f}. "
                "This is an association within this historical season, not "
                "evidence of causation or current tactics.",
            ]
    lines += [
        "",
        "## Defensive limits",
        "",
        "Defensive delivery destinations, shot/goal rates and xG are "
        "exported with samples and match-bootstrap intervals. "
        "The exported contact-actor share is explicitly not a true "
        "first-contact win rate. That physical win rate and zonal/man"
        " "
        "marking style remain NaN with reasons. No 360 exists for "
        "this season. Shot-time visible teammates, where recorded, "
        "are not substituted for total attackers at an earlier delivery.",
        "",
        "The three PNG/SVG review figures use actual event paths and actual highlighted event IDs. "
        "Full source/code provenance, including every contributing "
        "match ID, is printed in each footer.",
    ]
    lines += _provenance_note(run)
    (run.output / "report.md").write_text("\n".join(lines))


def write_stage4_review(run: AnalysisRun) -> None:
    """Write conclusions from saved real tables; no fabricated coaching claims."""
    import pandas as pd

    from spm.config import FOCUS_TEAM_ID

    def read(name):
        return pd.read_csv(run.output / f"{name}.csv", low_memory=False)

    metrics = read("league_metrics")
    focus = metrics.loc[metrics.team_id.eq(FOCUS_TEAM_ID)]
    pressures = read("pressures")
    p = pressures.loc[pressures.team_id.eq(FOCUS_TEAM_ID)]
    losses = read("counterpress_losses")
    losses = losses.loc[losses.team_id.eq(FOCUS_TEAM_ID)]
    routes = read("escape_routes")
    routes = routes.loc[routes.team_id.eq(FOCUS_TEAM_ID) & routes.meets_minimum].sort_values(
        "numerator", ascending=False
    )
    sensitivity = read("definition_sensitivity")
    sensitivity = sensitivity.loc[sensitivity.team_id.eq(FOCUS_TEAM_ID)]
    lines = [
        "# Stage 4 · observed pressing patterns: Barcelona, LaLiga 2015/16",
        "",
        "Local research only. All football observations are from the pinned real StatsBomb source. "
        "There are zero synthetic analytical rows. Match-bootstrap weighting "
        "reuses actual matches; "
        "it does not generate football records or fill missing events.",
        "",
        f"League: {len(pressures):,} recorded pressures across {len(run.match_ids)} matches. "
        f"Barcelona: {len(p):,} pressures across {p.match_id.nunique()} matches. "
        f"The five-second regain outcome is unknown for {p.regain_flag.isna().sum()} Barcelona "
        "pressures; "
        "these remain outside the outcome denominator, rather than counted as failures.",
        "",
        "## Team and league comparisons",
        "",
        "Intervals are 90% match-block bootstrap, conditional on the event definitions. "
        "Baselines pool the other 19 teams, with within-match dependence retained. "
        "Minimum support is 20 known observations, 10 contributing matches and nonzero "
        "numerator contributions in at least five matches for Medium confidence. "
        "Degenerate intervals, rare positives and event-clock intensity stay Low. No High labels "
        "are assigned before the later stability and video audit.",
        "",
        "| Metric | Estimate [90% interval] | n / matches | Unknown | "
        "Other-team baseline | Difference [90% interval] | Confidence | "
        "Exploratory unusual |",
        "|---|---|---:|---:|---:|---|---|---|",
    ]
    for row in focus.itertuples():
        series = pd.Series(row._asdict())
        lines.append(
            f"| {row.metric} ({row.unit}) | {_band(series)} | {row.n}/{row.n_matches} | "
            f"{row.unknown_n} | {_number(row.baseline)} | {_number(row.difference)} "
            f"[{_number(row.difference_low)}, {_number(row.difference_high)}] | "
            f"{row.confidence} | {row.unusual_exploratory} |"
        )
    lines += [
        "",
        "## Interpretation and implications",
        "",
        "The following are historical observed differences worth checking in match video. "
        "A flag requires a difference interval excluding zero, the sample/confidence guard and "
        "BH q ≤ 0.10 across all exported team/pressing-metric comparisons. These exploratory "
        "flags do not prove a tactical cause, individual intent, or current team behaviour.",
    ]
    flagged = focus.loc[focus.unusual_exploratory]
    if flagged.empty:
        lines += [
            "",
            "No Barcelona pressing metric passed every declared exploratory guard. "
            "Use the measured distributions as video-review candidates, without "
            "a categorical tactical conclusion.",
        ]
    for row in flagged.itertuples():
        lines += [
            "",
            f"- {row.metric}: n={row.n}, {row.n_matches} matches; difference "
            f"{_number(row.difference)} "
            f"[{_number(row.difference_low)}, {_number(row.difference_high)}], "
            f"q={row.bootstrap_q:.3f}, {row.confidence}.",
        ]
    lines += [
        "",
        "## Observed progressive-completion routes",
        "",
        "These are opponent passes explicitly flagged under pressure, "
        "starting in the opponent own third, "
        "completed and advancing at least 10 source units. They are not demonstrated line breaks "
        "or proof that a coordinated press was beaten. Routes below are "
        "ranked by successful observed "
        "count, avoiding a ranking of tiny samples by percentage. Source "
        "event IDs are in escape_routes.csv.",
        "",
        "| Start zone / height / pass mode | Successful / known passes | "
        "Matches | Rate [90% interval] | Confidence |",
        "|---|---:|---:|---|---|",
    ]
    for _, row in routes.head(10).iterrows():
        lines.append(
            f"| {row.start_zone} / {row.height} / {row.pass_mode} | {int(row.numerator)}/{row.n} | "
            f"{row.n_matches} | {_band(row, percent=True)} | {row.confidence} |"
        )
    if not routes.empty:
        row = routes.iloc[0]
        lines += [
            "",
            f"Video-review implication: inspect the {int(row.numerator)} recorded "
            "progressive completions "
            f"in the most frequent qualifying route ({row.start_zone}, "
            f"{row.height}, {row.pass_mode}; "
            f"n={row.n} passes, {row.n_matches} matches, "
            f"{_band(row, percent=True)}, {row.confidence}). "
            "The event data alone cannot tell us which off-ball movements opened that route.",
        ]
    lines += [
        "",
        "## Counterpress linkage and timing",
        "",
        f"Barcelona has {int(p.counterpress.eq(True).sum())} actual counterpress annotations. "
        f"Grouping these by opponent possession produces {len(losses)} annotated episodes; "
        f"{int(losses.linked_loss.sum())} link to a live controlled-opponent-possession "
        "loss proxy. "
        f"{int(losses.regain_within_5s.notna().sum())} have known five-second outcomes. "
        "The five-second clock here starts at the loss proxy, whereas the "
        "per-pressure metric starts "
        "at each pressure. Multiple pressures can share one regain; they are "
        "not counted as independent recoveries.",
        "",
        "## Definition sensitivity",
        "",
        "All declared variants use the same observed matches. Burst minimum "
        "2/3/4, inter-pressure gap "
        "1/2/3s and burst span 3/5/8s vary one at a time. Preceding-action lookback is 3/5/8s; "
        "back-pass displacement is 0/5/10 units. Long-ball threshold is "
        "25/30/35; progressive completion "
        "is 5/10/15 units. Route support is 10/20/30 events, always with ten matches. "
        "Post-regain windows 5/10/15s cross height cutoffs 75/80/85. These "
        "are sensitivity versions, "
        "not additional independent football observations.",
        "",
        "| Exposure gap allowance | Estimated intensity [90% interval] | "
        "Unresolved clock seconds (all focal matches) | Confidence |",
        "|---|---|---:|---|",
    ]
    for _, row in sensitivity.loc[sensitivity.family.eq("exposure_gap")].iterrows():
        lines.append(f"| {row.parameter:g}s | {_band(row)} | {row.unknown_seconds:.1f} | Low |")
    lines += [
        "",
        "## Restrictions and unknowns",
        "",
        "- Exact defensive possession minutes are unavailable. The "
        "event-clock proxy excludes coded "
        "pauses, long unobserved live gaps and clock reversals. Unresolved clock time is reported "
        "without allocating it to either team. Its bootstrap interval covers "
        "match variation, not timing bias.",
        "- Under-pressure and counterpress fields are sparse annotations. "
        "Absent flags remain unknown; "
        "there is no fabricated unpressured control group. A flagged pass "
        "can represent receiver pressure.",
        "- Pass outcome absence has an explicit exception in the official "
        "schema: specification v1.1, "
        "page 28 defines it as completion. Raw absent outcome remains NaN; the separate completion "
        "variable states SCHEMA_DEFINED. Unrecognised named outcomes remain unknown.",
        "- Build-up loss rate is a source-possession episode ending before a "
        "shot and includes dead-ball "
        "ownership changes. It does not establish that an individual "
        "pressured pass caused a turnover.",
        "- Burst predecessors and first recorded pressers are recorded "
        "associations. The data cannot "
        "identify tactical triggers, pressing leadership or coordinated off-ball movement.",
        "- Regains mean the first eligible controlled action in a new "
        "source-owned live possession. "
        "They are event-based possession proxies, not verified physical ball-winning times.",
        "- No 360 exists for the selected historical season. No tracking-based line heights, "
        "marking assignments, true first-contact wins or total attackers at delivery are inferred.",
        "- Nothing is required from you to finish these local analyses. "
        "Video checks and a code-license "
        "choice remain optional later inputs. Publication/commercial use "
        "needs separate rights review; "
        "the source terms restrict redistribution and derived-analysis "
        "exploitation. Nothing is uploaded.",
        "",
        "Three review graphics show actual pressure counts, distinct regain "
        "locations, burst predecessors, "
        "zone outcome rates and observed progressive completion routes. Full "
        "match/source/code provenance "
        "appears in their footers and SQLite records.",
    ]
    lines += _provenance_note(run)
    (run.output / "report.md").write_text("\n".join(lines) + "\n")
