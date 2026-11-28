"""Mine real delivery-family hypotheses, retaining every exclusion and model choice."""

import json
import logging
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.metrics import adjusted_rand_score  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

from spm import config  # noqa: E402
from spm.data.loader import EventIndex, EventLoader  # noqa: E402
from spm.data.provenance import AnalysisRun  # noqa: E402
from spm.setpieces.cluster import fit_routines  # noqa: E402
from spm.setpieces.defence import defensive_tables  # noqa: E402
from spm.setpieces.extract import extract_setpieces  # noqa: E402
from spm.setpieces.features import (  # noqa: E402
    EXCLUDED_CLUSTER_FEATURES,
    build_features,
    snapshot_count,
)
from spm.setpieces.outcomes import MatchBootstrap, control_false_discoveries  # noqa: E402

LOGGER = logging.getLogger(__name__)


def verify_and_feature(run: AnalysisRun) -> pd.DataFrame:
    """Rebuild source chains and compare every outcome before using upstream CSVs."""
    source = pd.read_csv(config.DERIVED / "stage2/setpieces.csv")
    if (
        source.restart_event_id.duplicated().any()
        or source.restart_event_id.str.startswith("SYNTHETIC").any()
    ):
        raise ValueError("Analytical input has duplicate or synthetic event IDs")
    data = build_features(source)
    loader = EventLoader(config.RAW, run.database, run.identity)
    validation = []
    for number, (mid, indices) in enumerate(data.groupby("match_id", sort=True).groups.items(), 1):
        mid = int(mid)
        pid = run.scope("real_features", match_ids=[mid])
        events, _ = loader.read_events(mid)
        index = EventIndex(events)
        context = config.MatchContext(config.COMPETITION_ID, config.SEASON_ID, mid, pid)
        rebuilt = {row["restart_event_id"]: row for row in extract_setpieces(index, context)}
        part = data.loc[indices]
        if set(part.restart_event_id) != set(rebuilt):
            raise AssertionError(f"Upstream restart IDs differ from raw data: {mid}")
        verified_xg = 0
        for row in part.itertuples():
            expected = rebuilt[row.restart_event_id]
            for column in ("sequence_event_ids", "shot_xg_values", "shot_event_ids"):
                if json.loads(getattr(row, column)) != json.loads(expected[column]):
                    raise AssertionError(
                        f"Source outcome/link mismatch: {mid} {row.restart_event_id}"
                    )
            for column in ("shot_flag", "goal_flag", "sequence_complete"):
                actual, value = getattr(row, column), expected[column]
                if not ((pd.isna(actual) and pd.isna(value)) or actual == value):
                    raise AssertionError(f"Source flag mismatch: {row.restart_event_id} {column}")
            verified_xg += len(json.loads(row.shot_xg_values))
            visible, reason = snapshot_count(index.by_id[row.restart_event_id])
            data.loc[row.Index, "visible_teammates_in_box_at_anchor"] = visible
            data.loc[row.Index, "visible_teammates_reason"] = reason
        data.loc[indices, "provenance_id"] = pid
        validation.append(
            {
                "match_id": mid,
                "restart_rows": len(part),
                "source_id_set_matches": True,
                "shot_xg_values_verified": verified_xg,
                "synthetic_rows": 0,
                "provenance_id": pid,
            }
        )
        if number % 50 == 0:
            LOGGER.info("Rebuilt and verified real source chains: %s matches", number)
    run.write_table("source_validation", pd.DataFrame(validation))
    return data


def cluster_all(data: pd.DataFrame, run: AnalysisRun) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit local comparisons and a common league codebook; never align local label numbers."""
    data = data.copy()
    for column in ("kmeans_cluster", "hdbscan_cluster", "reference_cluster"):
        data[column] = -1
    selections, candidates, sensitivity, geometry_sensitivity, examples = [], [], [], [], {}
    for (team, kind), part in data.groupby(["team_id", "setpiece_type"], sort=True):
        team = int(team)
        fit = fit_routines(part)
        data.loc[part.index, "kmeans_cluster"] = fit.labels
        data.loc[part.index, "hdbscan_cluster"] = fit.density_labels
        pid = run.scope("local_clustering", team_id=team)
        common = {
            "team_id": team,
            "team": run.team_names[team],
            "setpiece_type": kind,
            "scope": "local_team",
            "provenance_id": pid,
        }
        selections.append({**common, **fit.selection})
        candidates.extend({**common, **candidate} for candidate in fit.candidates)
        sensitivity.extend({**common, **row} for row in fit.sensitivity)
        for weight in config.GEOMETRY_WEIGHT_SENSITIVITY:
            variant = (
                fit
                if weight == config.GEOMETRY_FEATURE_WEIGHT
                else fit_routines(part, geometry_weight=weight, size_sensitivity=False)
            )
            comparable = len(set(fit.labels)) > 1 or len(set(variant.labels)) > 1
            geometry_sensitivity.append(
                {
                    **common,
                    "geometry_weight": weight,
                    "selected_k": variant.selection["k"],
                    "silhouette": variant.selection["silhouette"],
                    "ari_vs_default_kmeans": adjusted_rand_score(fit.labels, variant.labels)
                    if comparable
                    else math.nan,
                    "ari_between_methods": variant.selection["adjusted_rand_all"],
                    "reason": "SAME_REAL_ROWS_NO_OUTCOME_TUNING",
                }
            )
        for cluster, event_id in fit.examples.items():
            examples[(team, kind, cluster)] = event_id
        LOGGER.info(
            "Local hypotheses %s / %s: k=%s; ARI=%s",
            run.team_names[team],
            kind,
            fit.selection["k"],
            fit.selection.get("adjusted_rand_all"),
        )
    for kind, part in data.groupby("setpiece_type", sort=True):
        fit = fit_routines(part, density=False)
        data.loc[part.index, "reference_cluster"] = fit.labels
        common = {
            "team_id": math.nan,
            "team": "COMPETITION_REFERENCE_NOT_A_TEAM",
            "setpiece_type": kind,
            "scope": "league_reference",
            "provenance_id": run.scope("reference_codebook"),
        }
        selections.append({**common, **fit.selection})
        candidates.extend({**common, **candidate} for candidate in fit.candidates)
    data["kmeans_assignment_reason"] = np.where(
        data.kmeans_cluster.ge(0),
        "EXPLORATORY_DELIVERY_FAMILY",
        np.where(
            data.cluster_eligible,
            "RARE_OR_UNCLASSIFIED_BELOW_MINIMUM",
            data.cluster_eligibility_reason,
        ),
    )
    data["hdbscan_assignment_reason"] = np.where(
        data.hdbscan_cluster.ge(0),
        "EXPLORATORY_DENSITY_FAMILY",
        np.where(
            data.cluster_eligible, "NOISE_OR_RARE_UNCLASSIFIED", data.cluster_eligibility_reason
        ),
    )
    data["reference_assignment_reason"] = np.where(
        data.reference_cluster.ge(0),
        "SHARED_LEAGUE_REFERENCE_FAMILY",
        "UNCLASSIFIED_SOURCE_QUALITY_OR_MISSING_CORE",
    )
    run.write_table("model_selection", pd.DataFrame(selections))
    run.write_table("k_candidates", pd.DataFrame(candidates))
    run.write_table("cluster_size_sensitivity", pd.DataFrame(sensitivity))
    run.write_table("geometry_weight_sensitivity", pd.DataFrame(geometry_sensitivity))
    example_rows = [
        {
            "team_id": team,
            "setpiece_type": kind,
            "kmeans_cluster": cluster,
            "actual_example_event_id": event_id,
            "example_reason": "OBSERVED_EVENT_NEAREST_FITTED_CENTRE_NOT_AN_INVENTED_PATH",
            "provenance_id": run.scope("local_clustering", team_id=team),
        }
        for (team, kind, cluster), event_id in examples.items()
    ]
    run.write_table("actual_examples", pd.DataFrame(example_rows))
    origin_rows = []
    for tolerance in config.RESTART_ORIGIN_SENSITIVITY:
        for kind, part in data.groupby("setpiece_type", sort=True):
            valid = part.setpiece_type.eq("Free Kick") | part.origin_distance_to_legal_area.le(
                tolerance
            )
            origin_rows.append(
                {
                    "setpiece_type": kind,
                    "tolerance_units": tolerance,
                    "typed_source_restarts": len(part),
                    "plausible_origin_rows": int(valid.sum()),
                    "flagged_origin_rows": int((~valid).sum()),
                    "provenance_id": run.scope("origin_sensitivity"),
                }
            )
    run.write_table("origin_tolerance_sensitivity", pd.DataFrame(origin_rows))
    return data, pd.DataFrame(selections)


def routine_statistics(
    data: pd.DataFrame, selections: pd.DataFrame, run: AnalysisRun
) -> pd.DataFrame:
    """Summarise each retained hypothesis without treating uncertain outcomes as failures."""
    rows = []
    geometry = pd.read_csv(run.output / "geometry_weight_sensitivity.csv")
    for (team, kind), part in data.groupby(["team_id", "setpiece_type"], sort=True):
        team = int(team)
        boot = MatchBootstrap(run.team_matches[team])
        selection = selections.loc[
            (selections.team_id == team) & selections.setpiece_type.eq(kind)
        ].iloc[0]
        geometry_min = geometry.loc[
            geometry.team_id.eq(team) & geometry.setpiece_type.eq(kind),
            "ari_vs_default_kmeans",
        ].min()
        for method, column in (("kmeans", "kmeans_cluster"), ("hdbscan", "hdbscan_cluster")):
            for cluster, selected in part.groupby(column, sort=True):
                cluster = int(cluster)
                mask = part[column].eq(cluster).to_numpy()
                n = len(selected)
                if cluster >= 0 and n < config.MIN_ROUTINE_SIZE:
                    raise AssertionError("Retained cluster violates minimum real sample")
                base = {
                    "team_id": team,
                    "team": run.team_names[team],
                    "setpiece_type": kind,
                    "method": method,
                    "cluster": cluster,
                    "n_deliveries": n,
                    "n_type_total": len(part),
                    "n_cluster_matches": selected.match_id.nunique(),
                    "hypothesis_status": "RARE_OR_UNCLASSIFIED"
                    if cluster < 0
                    else "DELIVERY_FAMILY_HYPOTHESIS_NOT_COMPLETE_ROUTINE",
                    "event_ids": json.dumps(selected.restart_event_id.tolist()),
                    "adjusted_rand_all": selection.adjusted_rand_all,
                    "geometry_min_ari": geometry_min,
                    "geometry_stability_reason": "PARTITION_AGREES_ACROSS_DECLARED_WEIGHTS"
                    if math.isfinite(geometry_min)
                    and geometry_min >= config.METHOD_AGREEMENT_THRESHOLD
                    else "GEOMETRY_WEIGHT_PARTITION_UNSTABLE_OR_NOT_COMPARABLE",
                    "selected_k": selection.k,
                    "selection_reason": selection.selection_reason,
                    "provenance_id": run.scope("routine_statistics", team_id=team),
                }
                metrics = [
                    (
                        "frequency_share",
                        mask.astype(float),
                        np.ones(len(part)),
                        n,
                        int(selected.match_id.nunique()),
                    )
                ]
                if cluster >= 0:
                    for metric, value_column in (
                        ("shot_rate", "shot_flag"),
                        ("goal_rate", "goal_flag"),
                        ("xg_per_restart", "sequence_xg"),
                    ):
                        valid = part.outcome_eligible & part[value_column].notna() & mask
                        metrics.append(
                            (
                                metric,
                                np.where(valid, part[value_column].to_numpy(float), 0.0),
                                valid.to_numpy(float),
                                int(valid.sum()),
                                int(part.loc[valid, "match_id"].nunique()),
                            )
                        )
                for metric, numerator, denominator, sample_n, match_n in metrics:
                    result = boot.ratio(
                        part, numerator, denominator, n=sample_n, evidence_matches=match_n
                    )
                    values = result.columns()
                    if (
                        cluster < 0
                        or selection.k == 1
                        or not math.isfinite(selection.adjusted_rand_all)
                        or selection.adjusted_rand_all < config.METHOD_AGREEMENT_THRESHOLD
                        or not math.isfinite(geometry_min)
                        or geometry_min < config.METHOD_AGREEMENT_THRESHOLD
                    ):
                        values["confidence"] = "Low"
                    rows.append(
                        {
                            **base,
                            "metric": metric,
                            **values,
                            "confidence_reason": "SAMPLE_METHOD_AND_GEOMETRY_GUARDS_"
                            "NO_STAGE6_STABILITY",
                        }
                    )
    return pd.DataFrame(rows)


def baseline_comparisons(data: pd.DataFrame, run: AnalysisRun) -> pd.DataFrame:
    """Use shared reference families and paired match draws for meaningful league comparisons."""
    boot = MatchBootstrap(run.match_ids)
    rows = []
    for kind, part in data.groupby("setpiece_type", sort=True):
        definitions = []
        for metric, column in (
            ("shot_rate", "shot_flag"),
            ("goal_rate", "goal_flag"),
            ("xg_per_restart", "sequence_xg"),
        ):
            valid = part.outcome_eligible & part[column].notna()
            definitions.append(
                (
                    metric,
                    "outcomes",
                    "NOT_APPLICABLE",
                    np.where(valid, part[column].to_numpy(float), 0.0),
                    valid.to_numpy(float),
                )
            )
        for label in sorted(part.reference_cluster.unique()):
            definitions.append(
                (
                    "reference_frequency_share",
                    f"reference_mix_{kind}",
                    str(int(label)),
                    part.reference_cluster.eq(label).to_numpy(float),
                    np.ones(len(part)),
                )
            )
        for team in sorted(part.team_id.unique()):
            team = int(team)
            for metric, family, reference, numerator, denominator in definitions:
                result = boot.comparison(
                    part, numerator, denominator, part.team_id.eq(team).to_numpy()
                )
                if reference == "-1":
                    result["confidence"] = "Low"
                rows.append(
                    {
                        "team_id": team,
                        "team": run.team_names[team],
                        "setpiece_type": kind,
                        "metric": metric,
                        "reference_cluster": reference,
                        "comparison_family": family,
                        **result,
                        "baseline_definition": "OTHER_TEAMS_EXCLUDES_FOCAL_TEAM_PAIRED_MATC"
                        "H_BOOTSTRAP",
                        "provenance_id": run.scope("league_comparison"),
                    }
                )
    return control_false_discoveries(pd.DataFrame(rows))


def length_sensitivity(data: pd.DataFrame, run: AnalysisRun) -> pd.DataFrame:
    "Show how a declared short-delivery threshold changes counts, without refitting to outcomes."
    rows = []
    for (team, kind), part in data.groupby(["team_id", "setpiece_type"], sort=True):
        for distance in config.SHORT_DELIVERY_SENSITIVITY:
            rows.append(
                {
                    "team_id": int(team),
                    "setpiece_type": kind,
                    "threshold_units": distance,
                    "observed_lengths": int(part.delivery_length.notna().sum()),
                    "short_count": int(part.delivery_length.le(distance).sum()),
                    "unknown_length_count": int(part.delivery_length.isna().sum()),
                    "provenance_id": run.scope("short_length_sensitivity", team_id=int(team)),
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    "Complete Stage 3 with source revalidation, two methods, uncertainty and three inspected plots."
    parameter_names = (
        "MIN_ROUTINE_SIZE",
        "ROUTINE_SIZE_SENSITIVITY",
        "KMEANS_K_MAX",
        "KMEANS_N_INIT",
        "KMEANS_MAX_ITER",
        "MIN_SILHOUETTE",
        "SILHOUETTE_SAMPLE_MAX",
        "METHOD_AGREEMENT_THRESHOLD",
        "BOOTSTRAP_REPLICATES",
        "INTERVAL_LEVEL",
        "MIN_PATTERN_MATCHES",
        "EXPLORATORY_FDR",
        "SHORT_DELIVERY_UNITS",
        "SHORT_DELIVERY_SENSITIVITY",
        "RANDOM_SEED",
        "GEOMETRY_FEATURE_WEIGHT",
        "GEOMETRY_WEIGHT_SENSITIVITY",
        "RESTART_ORIGIN_TOLERANCE_UNITS",
        "RESTART_ORIGIN_SENSITIVITY",
    )
    parameters = {key: getattr(config, key) for key in parameter_names}
    parameters["excluded_cluster_features"] = EXCLUDED_CLUSTER_FEATURES
    run = AnalysisRun(
        "stage3",
        parameters,
        [config.DERIVED / "stage2/setpieces.csv", config.DERIVED / "stage2/summary.json"],
    )
    with threadpool_limits(limits=1):
        data = verify_and_feature(run)
        data, selections = cluster_all(data, run)
        run.write_table("features_and_assignments", data)
        run.write_table("routine_statistics", routine_statistics(data, selections, run))
        run.write_table("league_comparisons", baseline_comparisons(data, run))
        defence, contacts = defensive_tables(data, run)
        run.write_table("defensive_outcomes", defence)
        run.write_table("contact_actor_proxies", contacts)
        run.write_table("short_length_sensitivity", length_sensitivity(data, run))
    from spm.report.brief import write_stage3_review
    from spm.viz.setpiece_plots import render_stage3

    render_stage3(run)
    write_stage3_review(run)
    run.complete(
        checks={
            "all_real_source_chains_rebuilt": True,
            "synthetic_analytical_rows": 0,
            "raw_restart_count": len(data),
            "eligible_delivery_count": int(data.cluster_eligible.sum()),
            "outcomes_excluded_from_clustering": True,
            "minimum_retained_cluster_size": config.MIN_ROUTINE_SIZE,
            "true_contact_win_and_marking_style_not_identified": True,
        }
    )
    LOGGER.info(
        "Stage 3 complete; %s real deliveries; %s team/type fits", len(data), len(selections)
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
