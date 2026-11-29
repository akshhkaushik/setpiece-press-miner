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


# Stage 5: presentation summaries use the pinned real analytical tables only.
class PresentationData:
    """Read a verified analytical snapshot without refitting or inventing observations."""

    TABLES = {
        "features": (3, "features_and_assignments"),
        "routines": (3, "routine_statistics"),
        "defence": (3, "defensive_outcomes"),
        "setpiece_baseline": (3, "league_comparisons"),
        "models": (3, "model_selection"),
        "press_metrics": (4, "league_metrics"),
        "contributions": (4, "metric_match_contributions"),
        "pressures": (4, "pressures"),
        "post_regain": (4, "post_regain"),
        "routes": (4, "escape_routes"),
        "zones": (4, "pressure_zone_regain_rates"),
        "bursts": (4, "bursts"),
        "clock_anomalies": (4, "clock_anomalies"),
    }

    def __init__(self, derived=None, *, verify=True):
        """Verify file hashes before exposing the same snapshot to charts and report claims."""
        import hashlib
        import json

        from spm import config

        self.derived = derived or config.DERIVED
        self.runs = {
            stage: json.loads((self.derived / f"stage{stage}/run.json").read_text())
            for stage in (3, 4)
        }
        if any(run["status"] != "COMPLETE" for run in self.runs.values()):
            raise ValueError("Complete real Stage 3 and 4 outputs are required; no fallback data")
        if self.runs[3]["match_ids"] != self.runs[4]["match_ids"]:
            raise ValueError("Analytical snapshots disagree on actual match membership")
        self.tables = {}
        for name, (stage, stem) in self.TABLES.items():
            path = self.derived / f"stage{stage}/{stem}.csv"
            if (
                verify
                and hashlib.sha256(path.read_bytes()).hexdigest()
                != self.runs[stage]["artifacts"][stem]["sha256"]
            ):
                raise ValueError(f"Analytical snapshot checksum mismatch: {path.name}")
            columns = None
            if name == "post_regain":
                columns = [
                    "match_id",
                    "team_id",
                    "regain_event_id",
                    "x",
                    "y",
                    "default_window",
                    "high_regain",
                    "shot_flag",
                    "sequence_xg",
                    "provenance_id",
                ]
            self.tables[name] = pd.read_csv(path, low_memory=False, usecols=columns)
        manifest = json.loads((config.RAW / "manifest.json").read_text())
        info = manifest["files"][f"data/matches/{config.COMPETITION_ID}/{config.SEASON_ID}.json"]
        payload = (config.RAW / info["cache_path"]).read_bytes()
        if hashlib.sha256(payload).hexdigest() != info["sha256"]:
            raise ValueError("Actual match catalog checksum mismatch")
        self.matches = {row["match_id"]: row for row in json.loads(payload)}
        self.match_ids = sorted(self.matches)
        self.team_names = {}
        self.team_matches = {}
        self.opponents = {}
        for mid, match in sorted(self.matches.items()):
            sides = [match["home_team"], match["away_team"]]
            ids = [sides[0]["home_team_id"], sides[1]["away_team_id"]]
            names = [sides[0]["home_team_name"], sides[1]["away_team_name"]]
            for i, team in enumerate(ids):
                self.team_names[team] = names[i]
                self.team_matches.setdefault(team, []).append(mid)
                self.opponents[(mid, team)] = ids[1 - i]
        feature = self.tables["features"]
        feature["defending_team_id"] = [
            self.opponents[(int(mid), int(team))]
            for mid, team in zip(feature.match_id, feature.team_id, strict=True)
        ]
        self.validation = None
        validation_path = self.derived / "stage6/run.json"
        if validation_path.exists():
            meta = json.loads(validation_path.read_text())
            if meta["status"] != "COMPLETE":
                raise ValueError("Stage 6 validation is incomplete. Run make validate.")
            for relative, expected in meta["upstream_sha256"].items():
                if hashlib.sha256((config.ROOT / relative).read_bytes()).hexdigest() != expected:
                    raise ValueError("Stage 6 validation is stale. Run make validate.")
            self.validation = {}
            for name in ("cluster_stability", "press_stability"):
                path = self.derived / f"stage6/{name}.csv"
                if (
                    hashlib.sha256(path.read_bytes()).hexdigest()
                    != meta["artifacts"][name]["sha256"]
                ):
                    raise ValueError("Stage 6 validation checksum mismatch")
                self.validation[name] = pd.read_csv(path)
            for row in self.validation["cluster_stability"].itertuples():
                mask = self.tables["routines"].team_id.eq(row.team_id)
                mask &= self.tables["routines"].setpiece_type.eq(row.setpiece_type)
                # No out-of-sample density classifier is claimed. KMeans can
                # retain conditional Medium only after the partition guard.
                if row.status == "PARTITION_AGREEMENT_ONLY_NOT_TACTICAL_VALIDATION":
                    mask &= self.tables["routines"].method.eq("hdbscan")
                self.tables["routines"].loc[mask, "confidence"] = "Low"
            metrics = self.tables["press_metrics"]
            for row in self.validation["press_stability"].itertuples():
                if row.status != "NO_SHIFT_DETECTED_NOT_PROOF_OF_STABILITY":
                    mask = metrics.team_id.eq(row.team_id) & metrics.metric.eq(row.metric)
                    metrics.loc[mask, "confidence"] = "Low"

    def scope_matches(self, team: int, match_id: int | None = None) -> list[int]:
        """Return actual team membership; reject a match belonging to other clubs."""
        if team not in self.team_names:
            raise ValueError("Unknown club for the analysed competition")
        if match_id is not None and match_id not in self.team_matches[team]:
            raise ValueError("Selected match does not belong to this club")
        return [match_id] if match_id is not None else self.team_matches[team]

    def routine_cards(
        self, team: int, match_id: int | None = None, *, method="kmeans", kind=None
    ) -> list[dict]:
        """Actual delivery-family cards; a match reuses season labels with Low confidence."""
        import numpy as np

        from spm import config
        from spm.setpieces.outcomes import MatchBootstrap

        if method not in ("kmeans", "hdbscan"):
            raise ValueError("Unsupported routine method")
        mids = self.scope_matches(team, match_id)
        features = self.tables["features"]
        features = features.loc[features.team_id.eq(team) & features.match_id.isin(mids)]
        if kind is not None:
            features = features.loc[features.setpiece_type.eq(kind)]
        stats = self.tables["routines"]
        stats = stats.loc[stats.team_id.eq(team) & stats.method.eq(method)]
        cards = []
        column = f"{method}_cluster"
        for (restart, cluster), part in features.loc[features[column].ge(0)].groupby(
            ["setpiece_type", column], sort=True
        ):
            original = stats.loc[
                stats.setpiece_type.eq(restart) & stats.cluster.eq(cluster)
            ].set_index("metric")
            if original.empty:
                raise ValueError("Assignment has no original audited routine summary")
            type_rows = features.loc[features.setpiece_type.eq(restart)]
            metrics = {}
            if match_id is None:
                metrics = {metric: row.to_dict() for metric, row in original.iterrows()}
            else:
                boot = MatchBootstrap(mids)
                metrics["frequency_share"] = boot.ratio(
                    type_rows,
                    type_rows[column].eq(cluster).to_numpy(float),
                    np.ones(len(type_rows)),
                    n=len(part),
                    evidence_matches=part.match_id.nunique(),
                ).columns()
                for metric, value_column in [
                    ("shot_rate", "shot_flag"),
                    ("goal_rate", "goal_flag"),
                    ("xg_per_restart", "sequence_xg"),
                ]:
                    valid = part.loc[part.outcome_eligible & part[value_column].notna()]
                    metrics[metric] = boot.ratio(
                        valid, valid[value_column].to_numpy(float), np.ones(len(valid))
                    ).columns()
                for value in metrics.values():
                    value["confidence"] = "Low"
            frequency = metrics["frequency_share"]
            targets = part.target_zone.value_counts()
            cards.append(
                {
                    "kind": restart,
                    "cluster": int(cluster),
                    "label": f"{restart} {'K' if method == 'kmeans' else 'H'}{int(cluster):02d}",
                    "n": len(part),
                    "total": len(type_rows),
                    "matches": part.match_id.nunique(),
                    "share": frequency,
                    "shot": metrics["shot_rate"],
                    "goal": metrics["goal_rate"],
                    "xg": metrics["xg_per_restart"],
                    "confidence": frequency["confidence"],
                    "geometry_min_ari": original.iloc[0].geometry_min_ari,
                    "target_zone": str(targets.index[0]) if len(targets) else "unknown",
                    "event_ids": part.restart_event_id.tolist(),
                    "source_provenance_id": str(original.iloc[0].provenance_id),
                    "hypothesis": "Season delivery-family hypothesis"
                    if match_id is None
                    else "Season family label; one-match observation only",
                    "method": method,
                }
            )
        priority = {kind: i for i, kind in enumerate(config.RESTART_TYPES)}
        return sorted(cards, key=lambda row: (priority[row["kind"]], -row["n"], row["cluster"]))

    def defensive_cards(self, team: int, match_id: int | None = None) -> list[dict]:
        """Rank observed destinations; never infer marking faults or physical touch wins."""
        import numpy as np

        from spm import config
        from spm.setpieces.outcomes import MatchBootstrap

        mids = self.scope_matches(team, match_id)
        frame = self.tables["features"]
        frame = frame.loc[frame.defending_team_id.eq(team) & frame.match_id.isin(mids)]
        cards = []
        for (kind, zone), part in frame.groupby(["setpiece_type", "target_zone"], sort=True):
            if match_id is None:
                s = self.tables["defence"]
                selected = s.loc[
                    s.team_id.eq(team) & s.setpiece_type.eq(kind) & s.target_zone.eq(zone)
                ]
                result = {row.metric: row._asdict() for row in selected.itertuples(index=False)}
            else:
                boot = MatchBootstrap(mids)
                result = {}
                for metric, column in [
                    ("shot_rate_against", "shot_flag"),
                    ("goal_rate_against", "goal_flag"),
                    ("xg_per_restart_against", "sequence_xg"),
                ]:
                    valid = part.loc[part.outcome_eligible & part[column].notna()]
                    result[metric] = boot.ratio(
                        valid, valid[column].to_numpy(float), np.ones(len(valid))
                    ).columns()
                    result[metric]["confidence"] = "Low"
            shot = result["shot_rate_against"]
            cards.append(
                {
                    "kind": kind,
                    "zone": zone,
                    "n": int(shot["n"]),
                    "matches": int(shot["n_matches"]),
                    "shot": shot,
                    "goal": result["goal_rate_against"],
                    "xg": result["xg_per_restart_against"],
                    "confidence": shot["confidence"],
                    "event_ids": part.restart_event_id.tolist(),
                    "source_provenance_id": str(part.provenance_id.iloc[0]),
                    "supported": shot["n"] >= config.MIN_PRESS_PATTERN_EVENTS
                    and shot["n_matches"] >= config.MEDIUM_SAMPLE_MATCHES,
                }
            )
        priority = {kind: i for i, kind in enumerate(config.RESTART_TYPES)}
        return sorted(
            cards,
            key=lambda row: (
                not row["supported"],
                priority[row["kind"]],
                -row["shot"]["estimate"] if math.isfinite(row["shot"]["estimate"]) else 1,
            ),
        )

    def press_cards(self, team: int, match_id: int | None = None) -> list[dict]:
        """Use actual focal match blocks for report CIs; comparisons retain the season bootstrap."""
        from spm.setpieces.outcomes import MatchBootstrap

        mids = self.scope_matches(team, match_id)
        boot = MatchBootstrap(mids)
        source = self.tables["press_metrics"]
        source = source.loc[source.team_id.eq(team)].set_index("metric")
        frame = self.tables["contributions"]
        frame = frame.loc[frame.team_id.eq(team) & frame.match_id.isin(mids)]
        names = [
            ("press_height", "Mean pressure height", "x / 120", False),
            (
                "pressure_share_attacking_third",
                "Attacking-third share",
                "of located pressures",
                True,
            ),
            ("pressure_regain_5s", "Regain within 5 seconds", "of known pressure windows", True),
            (
                "intensity_outside_own_third",
                "Pressure intensity",
                "/ estimated opponent live minute",
                False,
            ),
        ]
        cards = []
        for metric, label, unit, percent in names:
            part = frame.loc[frame.metric.eq(metric)]
            stats = boot.ratio(
                part,
                part.numerator.to_numpy(float),
                part.denominator.to_numpy(float),
                n=int(part.support_n.sum()),
            ).columns()
            if match_id is not None or source.loc[metric, "confidence"] == "Low":
                stats["confidence"] = "Low"
            cards.append(
                {
                    "metric": metric,
                    "label": label,
                    "unit": unit,
                    "percent": percent,
                    **stats,
                    "unknown_n": int(part.unknown_n.sum()),
                    "source_provenance_id": str(source.loc[metric, "provenance_id"]),
                }
            )
        return cards

    def route_card(self, team: int, match_id: int | None = None) -> dict | None:
        """Return the most observed eligible progressive-completion proxy, with actual UUIDs."""
        import json

        import numpy as np

        from spm.setpieces.outcomes import MatchBootstrap

        if match_id is None:
            part = self.tables["routes"]
            part = part.loc[part.team_id.eq(team) & part.meets_minimum].sort_values(
                ["numerator", "n"], ascending=False
            )
            if part.empty:
                return None
            row = part.iloc[0].to_dict()
            row["event_ids"] = json.loads(row["event_ids"])
            return {**row, "source_provenance_id": row["provenance_id"]}
        self.scope_matches(team, match_id)
        cols = [
            "match_id",
            "analysis_team_id",
            "event_type",
            "in_build_up_zone",
            "ownership_context_valid",
            "start_zone",
            "height",
            "pass_mode",
            "escape_proxy",
            "event_id",
            "provenance_id",
        ]
        data = pd.read_csv(
            self.derived / "stage4/under_pressure_actions.csv", usecols=cols, low_memory=False
        )
        data = data.loc[
            data.match_id.eq(match_id)
            & data.analysis_team_id.eq(team)
            & data.event_type.eq("Pass")
            & data.in_build_up_zone.eq(True)
            & data.ownership_context_valid
        ]
        candidates = []
        boot = MatchBootstrap([match_id])
        for (zone, height, mode), part in data.groupby(
            ["start_zone", "height", "pass_mode"], dropna=False, sort=True
        ):
            valid = part.loc[part.escape_proxy.notna()]
            result = boot.ratio(
                valid, valid.escape_proxy.to_numpy(float), np.ones(len(valid))
            ).columns()
            result["confidence"] = "Low"
            candidates.append(
                {
                    **result,
                    "start_zone": zone,
                    "height": height,
                    "pass_mode": mode,
                    "event_ids": part.event_id.tolist(),
                    "source_provenance_id": str(part.provenance_id.iloc[0]),
                }
            )
        return max(candidates, key=lambda row: (row["numerator"], row["n"])) if candidates else None

    def brief(self, team: int, match_id: int | None = None) -> dict:
        """Build all report copy from guarded, source-backed numerical summaries."""
        mids = self.scope_matches(team, match_id)
        routines = self.routine_cards(team, match_id)[:3]
        defence = self.defensive_cards(team, match_id)[:2]
        metrics = self.press_cards(team, match_id)
        route = self.route_card(team, match_id)
        attack = []
        them = []
        for row in defence:
            attack.append(
                {
                    "statement": (
                        f"Review {row['kind'].lower()}s to "
                        f"{row['zone'].replace('_', ' ')}: shot rate "
                        f"{display_band(row['shot'], True)}, n={row['n']}; "
                        f"{row['confidence']}. Destination association; confirm on "
                        f"video."
                    ),
                    "n": row["n"],
                    "confidence": row["confidence"],
                    "event_ids": row["event_ids"],
                    "source_provenance_id": row["source_provenance_id"],
                }
            )
        if route is not None:
            attack.append(
                {
                    "statement": (
                        f"Observed {str(route['height']).lower()} from "
                        f"{str(route['start_zone']).replace('defensive_', 'own-third ')}: "
                        f"{display_band(route, True)} progressive completions, "
                        f"n={int(route['n'])}; {route['confidence']}. A proxy, not a "
                        f"verified line break."
                    ),
                    "n": int(route["n"]),
                    "confidence": route["confidence"],
                    "event_ids": route["event_ids"],
                    "source_provenance_id": route["source_provenance_id"],
                }
            )
        for row in routines:
            them.append(
                {
                    "statement": (
                        f"Prepare to review {row['label']}: share "
                        f"{display_band(row['share'], True)}, n={row['n']}; shot rate "
                        f"{display_band(row['shot'], True)}. {row['confidence']} "
                        f"family hypothesis."
                    ),
                    "n": row["n"],
                    "confidence": row["confidence"],
                    "event_ids": row["event_ids"],
                    "source_provenance_id": row["source_provenance_id"],
                }
            )
        for group in (attack, them):
            while len(group) < 3:
                group.append(
                    {
                        "statement": (
                            "Insufficient observed evidence for another review "
                            "candidate; n=0; CI unavailable; Low."
                        ),
                        "n": 0,
                        "confidence": "Low",
                        "event_ids": [],
                        "source_provenance_id": None,
                        "reason": "NO_ADDITIONAL_ELIGIBLE_OBSERVED_COHORT",
                    }
                )
        feature = self.tables["features"]
        p = self.tables["pressures"]
        selected = feature.team_id.eq(team) & feature.match_id.isin(mids)
        press = p.team_id.eq(team) & p.match_id.isin(mids)
        return {
            "team_id": team,
            "team": self.team_names[team],
            "match_id": match_id,
            "match_ids": mids,
            "scope": "Season" if match_id is None else "One match - Low confidence",
            "match_label": self.match_label(match_id)
            if match_id is not None
            else f"{len(mids)} matches / La Liga 2015/16",
            "routines": routines,
            "defence": defence,
            "metrics": metrics,
            "route": route,
            "attack_claims": attack[:3],
            "their_attack_claims": them[:3],
            "restart_count": int(selected.sum()),
            "pressure_count": int(press.sum()),
            "unknown_pressure_windows": int(p.loc[press, "regain_flag"].isna().sum()),
            "confidence": "Low" if match_id is not None else "Medium / Low - conditional evidence",
            "analytical_code_commit": self.runs[4]["code_commit"],
        }

    def match_label(self, match_id: int) -> str:
        """Label a real catalog fixture, without invented dates, teams or scores."""
        row = self.matches[match_id]
        return (
            f"{row['match_date']} - {row['home_team']['home_team_name']} "
            f"vs {row['away_team']['away_team_name']}"
        )


def display_band(row: dict, percent: bool = False) -> str:
    """Readable evidence string, with missing intervals explicitly unavailable."""
    value = float(row["estimate"])
    low = float(row["ci_low"])
    high = float(row["ci_high"])
    if not math.isfinite(value):
        return "unavailable (missing evidence)"
    scale = 100 if percent else 1
    precision = 1 if percent or abs(value) >= 1 else 3
    text = f"{value * scale:.{precision}f}" + ("%" if percent else "")
    return text + (
        f" [{low * scale:.{precision}f}, {high * scale:.{precision}f}]"
        if math.isfinite(low)
        else " [CI unavailable]"
    )


def write_opposition_pdf(data: PresentationData, brief: dict, record: dict, output) -> None:
    """Render one A4 page with source-generated claims and a full factual-scope footer."""
    import io
    from pathlib import Path
    from xml.sax.saxutils import escape

    import matplotlib
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Paragraph

    from spm import config
    from spm.viz.setpiece_plots import routine_pitch_png
    from spm.viz.theme import BORDER, INK, MUTED, club_accent

    ACCENT = club_accent(brief["team_id"])

    fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
    for name, file in [("SPM", "DejaVuSans.ttf"), ("SPM-Bold", "DejaVuSans-Bold.ttf")]:
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(fonts / file)))
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    c.setTitle(f"{brief['team']} - real-data opposition brief")
    c.setAuthor("setpiece-press-miner - local research")
    width, height = A4
    margin = 30
    content = width - 2 * margin
    c.setFillColor(HexColor("#FFFFFF"))
    c.rect(0, 0, width, height, fill=1, stroke=0)

    def text(x, y, value, size=9, bold=False, colour=INK):
        c.setFillColor(HexColor(colour))
        c.setFont("SPM-Bold" if bold else "SPM", size)
        c.drawString(x, y, str(value).replace("—", "-").replace("–", "-"))

    def para(x, top, value, w, size=8.6, leading=11, colour=INK, bold=False):
        style = ParagraphStyle(
            "body",
            fontName="SPM-Bold" if bold else "SPM",
            fontSize=size,
            leading=leading,
            textColor=HexColor(colour),
        )
        p = Paragraph(escape(str(value).replace("—", "-").replace("–", "-")), style)
        _, h = p.wrap(w, 1000)
        p.drawOn(c, x, top - h)
        return top - h

    def box(x, y, w, h):
        c.setFillColor(HexColor("#FFFFFF"))
        c.setStrokeColor(HexColor(BORDER))
        c.roundRect(x, y, w, h, 7, stroke=1, fill=1)

    text(margin, 810, "SET-PIECE / PRESS MINER", 8.5, True, ACCENT)
    title_size = 22 if len(brief["team"]) < 25 else 17
    text(margin, 780, brief["team"], title_size, True)
    text(margin, 761, "Opposition evidence brief - La Liga 2015/16", 10, False, MUTED)
    para(margin, 748, brief["match_label"], content - 165, 8.3, 10, MUTED)
    logo = config.RAW / "source_metadata/StatsBomb-logo.png"
    if not logo.exists():
        raise FileNotFoundError("Required original StatsBomb attribution logo is missing")
    c.drawImage(
        ImageReader(str(logo)),
        width - margin - 140,
        775,
        width=140,
        height=34,
        preserveAspectRatio=True,
        anchor="c",
        mask="auto",
    )
    text(width - margin - 140, 758, "Historical data - research review", 7.7, False, MUTED)
    text(margin, 714, "DELIVERY FAMILIES  /  hypotheses, not full routines", 9.7, True)
    gap = 10
    card_width = (content - 2 * gap) / 3
    for i in range(3):
        x = margin + i * (card_width + gap)
        box(x, 527, card_width, 172)
        if i >= len(brief["routines"]):
            para(
                x + 9,
                683,
                "No additional observed family. n=0; CI unavailable; Low.",
                card_width - 18,
            )
            continue
        row = brief["routines"][i]
        text(x + 9, 684, row["label"], 9.5, True)
        image = ImageReader(io.BytesIO(routine_pitch_png(data, row)))
        c.drawImage(
            image,
            x + 6,
            586,
            width=card_width - 12,
            height=89,
            preserveAspectRatio=True,
            anchor="c",
            mask="auto",
        )
        c.setFillColor(HexColor("#E6EDF3"))
        c.rect(x + 9, 580, card_width - 18, 3, stroke=0, fill=1)
        c.setFillColor(HexColor(ACCENT))
        c.rect(x + 9, 580, (card_width - 18) * row["share"]["estimate"], 3, stroke=0, fill=1)
        bottom = para(
            x + 9,
            571,
            (
                f"Share {display_band(row['share'], True)}; "
                f"n={row['n']}/{row['total']}. Shot "
                f"{display_band(row['shot'], True)}. {row['confidence']}."
            ),
            card_width - 18,
            8.1,
            10.2,
        )
        if bottom < 532:
            raise RuntimeError("Routine card overflow; revise the actual rendered PDF layout")
    text(
        margin,
        511,
        "Attack →; corners mirrored to top. Tiles are observed destination counts.",
        7.7,
        False,
        MUTED,
    )
    text(
        margin,
        490,
        "DEFENSIVE TARGETS  /  review candidates, not proven vulnerabilities",
        9.4,
        True,
    )
    half = (content - gap) / 2
    for i in range(2):
        x = margin + i * (half + gap)
        box(x, 415, half, 63)
        if i >= len(brief["defence"]):
            para(x + 9, 465, "Insufficient recorded defensive destinations. n=0; Low.", half - 18)
            continue
        row = brief["defence"][i]
        text(x + 9, 463, f"{row['kind']} - {row['zone'].replace('_', ' ')}", 9.1, True)
        para(
            x + 9,
            453,
            (
                f"Shot rate {display_band(row['shot'], True)}; n={row['n']}, "
                f"{row['matches']} matches. {row['confidence']}. No marking "
                f"fault inferred."
            ),
            half - 18,
            8.1,
            10.3,
        )
    text(margin, 397, "PRESS SUMMARY  /  90% observed-match bootstrap intervals", 9.7, True)
    small_gap = 7
    tile = (content - 3 * small_gap) / 4
    for i, row in enumerate(brief["metrics"]):
        x = margin + i * (tile + small_gap)
        box(x, 303, tile, 82)
        labels = [
            "Mean pressure x",
            "Attacking-third share",
            "Regain within 5s",
            "Intensity estimate",
        ]
        text(x + 8, 369, labels[i], 8.1, True)
        value = row["estimate"] * 100 if row["percent"] else row["estimate"]
        text(
            x + 8,
            348,
            (f"{value:.1f}" + ("%" if row["percent"] else ""))
            if math.isfinite(value)
            else "Unavailable",
            19,
            True,
            ACCENT,
        )
        scale = 100 if row["percent"] else 1
        bounds = (
            f"90% [{row['ci_low'] * scale:.1f}, {row['ci_high'] * scale:.1f}]"
            if math.isfinite(row["ci_low"])
            else "90% CI unavailable"
        )
        text(x + 8, 333, bounds, 7.8, False, MUTED)
        text(x + 8, 321, f"n={row['n']:,} - {row['confidence']}", 7.8)
        if i == 3:
            text(x + 8, 310, "/ opponent live min (est.)", 7.4, False, MUTED)
        elif i == 2:
            text(x + 8, 310, f"Unknown windows: {row['unknown_n']}", 7.4, False, MUTED)
    text(margin, 283, "HOW TO ATTACK THEM", 9.5, True)
    text(margin + half + gap, 283, "HOW THEY WILL ATTACK US", 9.5, True)
    text(margin, 270, "Evidence-led video-review prompts only", 7.5, False, MUTED)
    text(margin + half + gap, 270, "Observed delivery families; verify on video", 7.5, False, MUTED)
    for col, claims in enumerate((brief["attack_claims"], brief["their_attack_claims"])):
        x = margin + col * (half + gap)
        y = 258
        for claim in claims:
            text(x, y - 8, "•", 8.8, True, ACCENT)
            y = para(x + 10, y, claim["statement"], half - 12, 8.2, 10.5) - 5
        if y < 123:
            raise RuntimeError("Evidence bullets overflow the one-page brief")
    para(
        margin,
        119,
        (
            "Conditional evidence only. No tracking/360, physical "
            "touch-win or marking-style claims. Intensity estimates "
            "time. Single-match intervals are unavailable and confidence "
            "is Low."
        ),
        content,
        7.4,
        9,
        MUTED,
    )
    c.setStrokeColor(HexColor(BORDER))
    c.line(margin, 96, width - margin, 96)
    footer = [
        (
            f"StatsBomb Open Data | "
            f"competition_id={record['competition_id']} | "
            f"season_id={record['season_id']} | "
            f"n_matches={len(brief['match_ids'])}"
        ),
        f"Data {record['data_commit']} | retrieved UTC {record['retrieved_at_utc']}",
        f"Analytical code {brief['analytical_code_commit']}",
        f"Render code {record['code_commit']} | dirty={bool(record['code_dirty'])}",
        f"Provenance {record['provenance_id']}",
        "match_ids: " + ", ".join(str(mid) for mid in brief["match_ids"]),
    ]
    y = 91
    for line in footer:
        y = para(margin, y, line, content, 7.2, 8.5, MUTED)
    if y < 15:
        raise RuntimeError("Full real-match provenance footer overflow")
    c.showPage()
    c.save()


def metric_tiles_html(brief: dict) -> str:
    """Responsive numerical tiles; units, support and confidence are visible together."""
    import html

    tiles = []
    for row in brief["metrics"]:
        value = row["estimate"] * (100 if row["percent"] else 1)
        shown = (
            f"{value:.1f}" + ("%" if row["percent"] else "")
            if math.isfinite(value)
            else "Unavailable"
        )
        cls = "spm-low" if row["confidence"] == "Low" else "spm-medium"
        tiles.append(
            f'<article class="spm-kpi"><div class="label">{html.escape(row["label"])}</div>'
            f'<div class="value">{shown}</div><span class="spm-badge '
            f'{cls}">{row["confidence"]}</span>'
            f'<div class="detail">90% {html.escape(display_band(row, row["percent"]))}<br>'
            f"n={row['n']:,}; {row['n_matches']} matches; "
            f"unknown={row['unknown_n']}<br>"
            f"{html.escape(row['unit'])}</div></article>"
        )
    return '<div class="spm-kpis">' + "".join(tiles) + "</div>"


def routine_card_html(data: PresentationData, card: dict, record: dict) -> str:
    """One actual delivery-family figure, with frequency and outcome intervals, never a mockup."""
    import html

    from spm.viz.setpiece_plots import presentation_routine
    from spm.viz.theme import chart_html

    cls = "spm-low" if card["confidence"] == "Low" else "spm-medium"
    caption = (
        f"{card['label']}: n={card['n']}/{card['total']}; {card['matches']} matches; "
        f"share {display_band(card['share'], True)}; {card['confidence']}. "
        "Arrows are real deliveries; opacity follows family "
        "frequency. Tiles are within-family observed counts."
    )
    chart = chart_html(presentation_routine(data, card), record, caption)
    return (
        f'<article class="spm-card"><h3>{html.escape(card["label"])} '
        f'<span class="spm-badge {cls}">{card["confidence"]}</span></h3>{chart}'
        f'<div class="big">{card["share"]["estimate"] * 100:.1f}% share</div>'
        f'<div class="spm-meter"><span '
        f'style="width:{card["share"]["estimate"] * 100:.4f}%"></span>'
        f"</div>"
        f"<p>Shot rate <strong>"
        f"{display_band(card['shot'], True)}</strong> · "
        f"n={card['shot']['n']}<br>"
        f"Source xG/restart {display_band(card['xg'])} · {card['xg']['confidence']}<br>"
        f"Goal rate {display_band(card['goal'], True)} · {card['goal']['confidence']}</p>"
        f'<div class="subtle">{html.escape(card["hypothesis"])}. '
        f"Total attackers and physical touch wins unavailable.</div>"
        f"</article>"
    )


def overview_html(data: PresentationData, brief: dict, record: dict) -> str:
    """Coach-facing overview sharing the exact evidence model used by the A4 PDF."""
    import base64
    import html

    from spm import config

    logo = base64.b64encode(
        (config.RAW / "source_metadata/StatsBomb-logo.png").read_bytes()
    ).decode()
    hero = (
        f'<header class="spm-hero"><div><div class="spm-eyebrow">'
        f"Opposition desk / historical evidence</div>"
        f"<h1>{html.escape(brief['team'])}</h1><p>{html.escape(brief['match_label'])}</p>"
        f"<p>{brief['restart_count']:,} recorded restarts · "
        f"{brief['pressure_count']:,} pressures · real StatsBomb "
        f"events</p></div>"
        f'<img class="spm-source-logo" src="data:image/png;'
        f'base64,{logo}" alt="StatsBomb data source logo"></header>'
    )
    families = "".join(routine_card_html(data, card, record) for card in brief["routines"])
    defensive = ""
    for row in brief["defence"]:
        defensive += (
            f'<article class="spm-card"><h3>{html.escape(row["kind"])} / '
            f"{html.escape(row['zone'].replace('_', ' '))}</h3>"
            f'<div class="big">{row["shot"]["estimate"] * 100:.1f}% shot rate</div>'
            f"<p>90% {display_band(row['shot'], True)} · n={row['n']} "
            f"across {row['matches']} matches<br>"
            f"<strong>{row['confidence']}</strong> · observed destination association</p>"
            '<div class="subtle">Review candidate. Marking style and '
            "physical first-contact wins are not determinable.</div>"
            "</article>"
        )
    groups = []
    for label, key in [
        ("How to attack them", "attack_claims"),
        ("How they will attack us", "their_attack_claims"),
    ]:
        items = "".join(f"<li>{html.escape(item['statement'])}</li>" for item in brief[key])
        groups.append(
            f'<article class="spm-card"><h3>{label}</h3><div '
            f'class="subtle">Evidence-led video-review prompts</div><ul '
            f'class="spm-actions">{items}</ul></article>'
        )
    footer = (
        f'<footer class="spm-source">StatsBomb Open Data · '
        f"competition_id={record['competition_id']} · "
        f"season_id={record['season_id']}<br>"
        f"Analytical code: {brief['analytical_code_commit']}<br>"
        f"Render code: {record['code_commit']}<br>"
        f"Data commit: {record['data_commit']} · retrieved UTC {record['retrieved_at_utc']}<br>"
        f"Provenance: {record['provenance_id']} · match_ids: "
        f"{html.escape(str(brief['match_ids']))}</footer>"
    )
    return (
        hero + metric_tiles_html(brief) + "<h2>Three delivery families to review</h2>"
        '<p class="spm-note">All intervals are 90% observed-match '
        "bootstrap. Families are hypotheses. No inferred off-ball "
        "movement.</p>"
        f'<div class="spm-grid">{families}</div><h2>Defensive '
        f'destinations to inspect</h2><div class="spm-two">'
        f"{defensive}</div>"
        f"<h2>Turn the observations into a video checklist</h2><div "
        f'class="spm-two">{"".join(groups)}</div>'
        '<p class="spm-scope">No tracking or 360 for this season. '
        "Intensity estimates opponent live time. Sparse absent flags "
        "remain unknown. "
        "Nothing here proves a tactical cause or current team behaviour.</p>" + footer
    )


def json_safe(value):
    """Serialize actual summaries without nonstandard JSON NaN or fabricated replacements."""
    import numpy as np

    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
