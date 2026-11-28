"""Match-block comparisons and guarded observed pressing patterns."""

import json
import math

import numpy as np
import pandas as pd

from spm import config
from spm.data.provenance import AnalysisRun
from spm.pressing.features import field_zone
from spm.setpieces.outcomes import MatchBootstrap, control_false_discoveries


def aggregate_metric(
    frame: pd.DataFrame, values: pd.Series, *, team_column: str, skeleton: pd.DataFrame
) -> pd.DataFrame:
    """Sum eligible observations on the actual match catalog; retain unknown counts."""
    part = frame[["match_id", team_column]].rename(columns={team_column: "team_id"}).copy()
    part["numerator"] = values.to_numpy(dtype=float, na_value=np.nan)
    part["denominator"] = part.numerator.notna().astype(float)
    part["unknown_n"] = part.numerator.isna().astype(int)
    part["support_n"] = part.denominator.astype(int)
    part["nonzero_n"] = (part.numerator.notna() & part.numerator.ne(0)).astype(int)
    sums = part.groupby(["match_id", "team_id"], sort=True)[
        ["numerator", "denominator", "unknown_n", "support_n", "nonzero_n"]
    ].sum()
    result = skeleton.merge(sums, on=["match_id", "team_id"], how="left", validate="one_to_one")
    # No qualifying events in an observed match is a count of zero, not an imputed outcome.
    for column in ("numerator", "denominator", "unknown_n", "support_n", "nonzero_n"):
        result[column] = result[column].fillna(0)
    result["aggregation_reason"] = "SUM_RECORDED_ELIGIBLE_EVENTS_ZERO_IF_NO_QUALIFYING_ROWS"
    return result


def league_metrics(
    tables: dict[str, pd.DataFrame], run: AnalysisRun
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare each team with the other 19 using shared real match-block weights."""
    skeleton = pd.DataFrame(
        [
            {"match_id": mid, "team_id": team}
            for team, mids in sorted(run.team_matches.items())
            for mid in mids
        ]
    )
    boot = MatchBootstrap(run.match_ids)
    p, a, c, b, post, losses = (
        tables[k]
        for k in (
            "pressures",
            "under_pressure_actions",
            "possession_changes",
            "bursts",
            "post_regain",
            "counterpress_losses",
        )
    )
    metrics = []

    def add(name, unit, data, team, values, proxy_low=False):
        metrics.append((name, unit, data, team, values, proxy_low))

    add("press_height", "StatsBomb x units", p, "team_id", p.x)
    for name, mask in [
        ("defensive", p.x.lt(40)),
        ("middle", p.x.ge(40) & p.x.lt(80)),
        ("attacking", p.x.ge(80)),
    ]:
        add(
            f"pressure_share_{name}_third",
            "fraction of located pressures",
            p,
            "team_id",
            mask.astype(float).where(p.x.notna()),
        )
    for window in config.REGAIN_SENSITIVITY_SECONDS:
        add(
            f"pressure_regain_{window:g}s",
            "fraction of known pressure windows",
            p,
            "team_id",
            p[f"regain_within_{window:g}s"],
        )
    high = pd.Series(np.nan, index=p.index)
    high.loc[p.regain_flag.eq(False)] = 0.0
    valid = p.regain_flag.eq(True) & p.regain_x.notna()
    high.loc[valid] = p.loc[valid, "regain_x"].ge(config.HIGH_REGAIN_X).astype(float)
    add(
        "pressure_followed_by_high_regain_5s",
        "fraction of known pressure windows",
        p,
        "team_id",
        high,
    )
    flagged = p.loc[p.counterpress.eq(True)].copy()
    annotation_counts = aggregate_metric(
        flagged, pd.Series(1.0, index=flagged.index), team_column="team_id", skeleton=skeleton
    )
    annotation_counts.denominator = 1.0
    annotation_counts.support_n = annotation_counts.numerator
    specifications = [
        (
            "counterpress_annotations_per_match",
            "recorded annotations / match",
            annotation_counts,
            False,
        )
    ]
    add(
        "counterpress_regain_after_loss_5s",
        "fraction of known linked-loss episodes",
        losses,
        "team_id",
        losses.regain_within_5s,
    )
    own_third = a.loc[
        a.in_build_up_zone.eq(True) & a.ownership_context_valid & a.event_type.eq("Pass")
    ]
    add(
        "build_up_pass_completion",
        "fraction of known pressure-flagged own-third passes",
        own_third,
        "analysis_team_id",
        own_third.pass_completed,
    )
    add(
        "build_up_long_ball",
        "fraction of located pressure-flagged own-third passes",
        own_third,
        "analysis_team_id",
        own_third.long_ball,
    )
    episodes = tables["build_up_episodes"]
    add(
        "build_up_loss_before_shot",
        "fraction of known flagged build-up possessions",
        episodes,
        "analysis_team_id",
        episodes.loss_before_shot,
    )
    high_post = post.loc[post.default_window & post.high_regain.eq(True)]
    add(
        "high_regain_shot_10s",
        "fraction of known distinct high-regain episodes",
        high_post,
        "team_id",
        high_post.shot_flag,
    )
    add(
        "high_regain_xg_10s",
        "source xG / eligible distinct high regain",
        high_post,
        "team_id",
        high_post.sequence_xg,
    )
    live = c.loc[c.episode_eligible & c.x.notna()]
    add(
        "high_regain_share",
        "fraction of located eligible regain proxies",
        live,
        "team_id",
        live.x.ge(config.HIGH_REGAIN_X).astype(float),
    )
    for label in ("back_pass", "bad_touch", "throw_in", "goal_kick", "other_pass", "unidentified"):
        add(
            f"burst_preceded_by_{label}",
            "fraction of recorded pressure bursts",
            b,
            "team_id",
            b.trigger_label.eq(label).astype(float),
        )
    for name, unit, data, team, values, proxy_low in metrics:
        specifications.append(
            (
                name,
                unit,
                aggregate_metric(data, values, team_column=team, skeleton=skeleton),
                proxy_low,
            )
        )
    exposure = tables["exposure_summary"].loc[
        tables["exposure_summary"].gap_threshold_seconds.eq(config.MAX_EXPOSURE_GAP_SECONDS)
    ]
    intensity = aggregate_metric(
        p, p.x.ge(40).astype(float).where(p.x.notna()), team_column="team_id", skeleton=skeleton
    )
    intensity = intensity.drop(columns="denominator").merge(
        exposure[["match_id", "team_id", "opponent_live_seconds", "unknown_live_seconds"]],
        on=["match_id", "team_id"],
        validate="one_to_one",
    )
    intensity["denominator"] = intensity.opponent_live_seconds / 60
    intensity["numerator"] = (
        p.loc[p.x.ge(40)]
        .groupby(["match_id", "team_id"])
        .size()
        .reindex(pd.MultiIndex.from_frame(intensity[["match_id", "team_id"]]), fill_value=0)
        .to_numpy(dtype=float)
    )
    intensity["support_n"] = intensity.numerator
    specifications.append(
        (
            "intensity_outside_own_third",
            "pressures / event-estimated opponent live minute",
            intensity,
            True,
        )
    )
    result, match_rows = [], []
    for name, unit, aggregate, proxy_low in specifications:
        match_rows.extend(
            aggregate.assign(
                metric=name, unit=unit, provenance_id=run.scope("metric_match_contributions")
            ).to_dict("records")
        )
        num, den = aggregate.numerator.to_numpy(float), aggregate.denominator.to_numpy(float)
        for team in sorted(run.team_names):
            mask = aggregate.team_id.eq(team).to_numpy()
            values = boot.comparison(aggregate, num, den, mask)
            supported = aggregate.loc[mask]
            values["n"] = int(supported.support_n.sum())
            values["baseline_n"] = int(aggregate.loc[~mask, "support_n"].sum())
            positive_matches = int(
                supported.loc[
                    supported.numerator.ne(0) & supported.denominator.gt(0), "match_id"
                ].nunique()
            )
            values["confidence"] = (
                "Medium"
                if (
                    not proxy_low
                    and values["n"] >= config.MIN_PRESS_PATTERN_EVENTS
                    and values["n_matches"] >= config.MEDIUM_SAMPLE_MATCHES
                    and positive_matches >= config.MIN_PATTERN_MATCHES
                    and math.isfinite(values["ci_low"])
                    and values["ci_low"] < values["ci_high"]
                )
                else "Low"
            )
            positive_n = int(supported.nonzero_n.sum())
            if name.startswith("burst_preceded_by_") and (
                positive_n < config.MIN_PRESS_PATTERN_EVENTS
                or positive_matches < config.MEDIUM_SAMPLE_MATCHES
            ):
                values["confidence"] = "Low"
            result.append(
                {
                    "team_id": team,
                    "team": run.team_names[team],
                    "metric": name,
                    "unit": unit,
                    **values,
                    "unknown_n": int(supported.unknown_n.sum()),
                    "nonzero_matches": positive_matches,
                    "nonzero_n": positive_n,
                    "comparison_family": "pressing_metrics",
                    "interpretation": "EXPLORATORY_EVENT_ASSOCIATION_NOT_CAUSATION",
                    "provenance_id": run.scope("league_metric_comparisons"),
                }
            )
    contributions = pd.DataFrame(match_rows)
    contributions["exposure_fields_reason"] = np.where(
        contributions.metric.eq("intensity_outside_own_third"),
        "EVENT_ESTIMATED_EXPOSURE_REPORTED",
        "NOT_APPLICABLE_TO_NON_EXPOSURE_METRIC",
    )
    return control_false_discoveries(pd.DataFrame(result)), contributions


def pattern_tables(tables: dict[str, pd.DataFrame], run: AnalysisRun) -> dict[str, pd.DataFrame]:
    """Estimate route, zone and first-recorded-presser patterns from real events."""
    routes, zones, players, sensitivities = [], [], [], []
    actions, pressures, bursts = (
        tables[k] for k in ("under_pressure_actions", "pressures", "bursts")
    )
    for team in sorted(run.team_names):
        boot = MatchBootstrap(run.team_matches[team])
        pid = run.scope("observed_patterns", team_id=team)
        passing = actions.loc[
            actions.analysis_team_id.eq(team)
            & actions.in_build_up_zone.eq(True)
            & actions.ownership_context_valid
            & actions.event_type.eq("Pass")
        ]
        for (zone, height, mode), part in passing.groupby(
            ["start_zone", "height", "pass_mode"], dropna=False, sort=True
        ):
            valid = part.loc[part.escape_proxy.notna()]
            stats = boot.ratio(
                valid, valid.escape_proxy.to_numpy(float), np.ones(len(valid))
            ).columns()
            routes.append(
                {
                    "team_id": team,
                    "start_zone": zone,
                    "height": height,
                    "pass_mode": mode,
                    "category_reason": "UNKNOWN_HEIGHT_RETAINED_AS_MISSING"
                    if pd.isna(height)
                    else "RECORDED_CATEGORY_OR_EXPLICIT_SPARSE_PASS_MODE",
                    **stats,
                    "unknown_n": int(part.escape_proxy.isna().sum()),
                    "meets_minimum": stats["n"] >= config.MIN_PRESS_PATTERN_EVENTS
                    and stats["n_matches"] >= config.MEDIUM_SAMPLE_MATCHES,
                    "event_ids": json.dumps(part.event_id.tolist()),
                    "provenance_id": pid,
                }
            )
        for threshold in config.ESCAPE_PROGRESS_SENSITIVITY:
            valid = passing.loc[passing[f"escape_at_{threshold:g}"].notna()]
            sensitivities.append(
                {
                    "team_id": team,
                    "family": "escape_progress",
                    "parameter": threshold,
                    **boot.ratio(
                        valid,
                        valid[f"escape_at_{threshold:g}"].to_numpy(float),
                        np.ones(len(valid)),
                    ).columns(),
                    "provenance_id": pid,
                }
            )
        for threshold in config.LONG_PASS_SENSITIVITY:
            valid = passing.loc[passing[f"long_at_{threshold:g}"].notna()]
            sensitivities.append(
                {
                    "team_id": team,
                    "family": "long_ball_length",
                    "parameter": threshold,
                    **boot.ratio(
                        valid, valid[f"long_at_{threshold:g}"].to_numpy(float), np.ones(len(valid))
                    ).columns(),
                    "provenance_id": pid,
                }
            )
        team_press = pressures.loc[pressures.team_id.eq(team)].copy()
        team_press["zone"] = [
            field_zone(x, y)[0] for x, y in zip(team_press.x, team_press.y, strict=True)
        ]
        for zone, part in team_press.groupby("zone", sort=True):
            valid = part.loc[part.regain_flag.notna()]
            zones.append(
                {
                    "team_id": team,
                    "zone": zone,
                    **boot.ratio(
                        valid, valid.regain_flag.to_numpy(float), np.ones(len(valid))
                    ).columns(),
                    "unknown_n": int(part.regain_flag.isna().sum()),
                    "pressure_event_ids": json.dumps(part.pressure_event_id.tolist()),
                    "provenance_id": pid,
                }
            )
        team_bursts = bursts.loc[bursts.team_id.eq(team)]
        for player, part in team_bursts.groupby("first_player", dropna=False, sort=True):
            indicator = (
                team_bursts.first_player.eq(player)
                if pd.notna(player)
                else team_bursts.first_player.isna()
            )
            stats = boot.ratio(
                team_bursts,
                indicator.astype(float).to_numpy(),
                np.ones(len(team_bursts)),
                n=len(part),
                evidence_matches=part.match_id.nunique(),
            ).columns()
            players.append(
                {
                    "team_id": team,
                    "first_recorded_player": player,
                    "player_reason": "SOURCE_RECORDED" if pd.notna(player) else "NOT_RECORDED",
                    **stats,
                    "first_pressure_event_ids": json.dumps(part.first_pressure_event_id.tolist()),
                    "provenance_id": pid,
                }
            )
    route_frame = pd.DataFrame(routes)
    for minimum in config.PRESS_SAMPLE_SENSITIVITY:
        for team, part in route_frame.groupby("team_id"):
            sensitivities.append(
                {
                    "team_id": team,
                    "family": "route_sample_guard",
                    "parameter": minimum,
                    "supported_route_count": int(
                        (part.n.ge(minimum) & part.n_matches.ge(config.MEDIUM_SAMPLE_MATCHES)).sum()
                    ),
                    "ci_reason": "NOT_APPLICABLE_DESCRIPTIVE_ROUTE_SUPPORT_COUNT",
                    "confidence": "Low",
                    "provenance_id": run.scope("observed_patterns", team_id=int(team)),
                }
            )
    sensitivity = pd.DataFrame(sensitivities)
    sensitivity["row_schema_reason"] = "FIELDS_OUTSIDE_NAMED_FAMILY_ARE_STRUCTURALLY_NOT_APPLICABLE"
    return {
        "escape_routes": route_frame,
        "pressure_zone_regain_rates": pd.DataFrame(zones),
        "first_recorded_pressers": pd.DataFrame(players),
        "metric_sensitivity": sensitivity,
    }
