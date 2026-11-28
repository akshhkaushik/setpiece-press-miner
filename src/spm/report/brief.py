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
    lines = [
        "# Stage 3 — real-event set-piece review",
        "",
        "This is a historical 2015/16 delivery-family analysis, not "
        "current opposition intelligence. "
        "A delivery cluster is a hypothesis about recorded "
        "deliveries, not proof of an off-ball routine.",
        "",
        f"All {len(features):,} recorded restarts from {len(run.match_ids)} matches were retained. "
        f"{int((~features.cluster_eligible).sum())} have insufficient core features and remain "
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
        "Minimum-size sensitivity is 3/5/10. "
        "Outcomes, first-contact response, source xG and missing "
        "total-player counts are excluded from the clustering matrix.",
        "",
        "## Barcelona family counts and uncertainty",
        "",
        "Intervals are 90% observed-match block bootstrap, conditional on the fitted assignments. "
        "They do not include uncertainty in the clustering choice. "
        "Low agreement, sparse match support or a degenerate "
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
