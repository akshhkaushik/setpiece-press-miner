"""Real-match chronological validation and a reproducible, optional video-audit queue."""

import json
import logging
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score
from threadpoolctl import threadpool_limits

from spm import config
from spm.data.loader import EventLoader
from spm.data.provenance import AnalysisRun
from spm.setpieces.cluster import ClusterFit, fit_routines

LOGGER = logging.getLogger(__name__)


def chronological_splits(matches: list[dict]) -> dict[int, tuple[list[int], list[int]]]:
    """Split each actual club's fixture chronology, never by event or nominal matchday."""
    groups = {}
    for match in sorted(matches, key=lambda m: (m["match_date"], m["match_id"])):
        for side in ("home", "away"):
            team = match[f"{side}_team"][f"{side}_team_id"]
            groups.setdefault(team, []).append(match["match_id"])
    return {team: (ids[: len(ids) // 2], ids[len(ids) // 2 :]) for team, ids in groups.items()}


def transferred_agreement(testing: pd.DataFrame, fit: ClusterFit, own_labels: np.ndarray) -> dict:
    """Compare independently fitted partitions on real held-out deliveries, ignoring label names."""
    predicted, reasons = fit.predict_kmeans(testing)
    common = (predicted >= 0) & (own_labels >= 0)
    n = int(common.sum())
    comparable = (
        n >= config.STABILITY_MIN_COMPARABLE_EVENTS
        and len(set(predicted[common])) > 1
        and len(set(own_labels[common])) > 1
    )
    ari = (
        float(adjusted_rand_score(predicted[common], own_labels[common]))
        if comparable
        else math.nan
    )
    return {
        "ari": ari,
        "comparable_n": n,
        "unseen_category_n": int((reasons == "UNSEEN_TRAINING_CATEGORY").sum()),
        "unclassified_n": int((predicted < 0).sum()),
        "reason": "HELD_OUT_PARTITION_COMPARISON_NOT_OUTCOME_PREDICTION"
        if comparable
        else "INSUFFICIENT_COMMON_EVENTS_OR_NO_NONTRIVIAL_SPLIT",
    }


def cluster_stability(features: pd.DataFrame, splits: dict, run: AnalysisRun) -> pd.DataFrame:
    """Independently select and fit both halves; never align unrelated cluster integers."""
    records = []
    for (team, kind), group in features.groupby(["team_id", "setpiece_type"], sort=True):
        first_ids, second_ids = splits[int(team)]
        first = group.loc[group.match_id.isin(first_ids)].reset_index(drop=True)
        second = group.loc[group.match_id.isin(second_ids)].reset_index(drop=True)
        a = fit_routines(first, size_sensitivity=False)
        b = fit_routines(second, size_sensitivity=False)
        ab = transferred_agreement(second, a, b.labels)
        ba = transferred_agreement(first, b, a.labels)
        supported = min(len(first_ids), len(second_ids)) >= config.STABILITY_MIN_HALF_MATCHES
        comparable = supported and math.isfinite(ab["ari"]) and math.isfinite(ba["ari"])
        agrees = comparable and min(ab["ari"], ba["ari"]) >= config.STABILITY_PARTITION_ARI
        records.append(
            {
                "team_id": int(team),
                "team": run.team_names[int(team)],
                "setpiece_type": kind,
                "first_matches": len(first_ids),
                "second_matches": len(second_ids),
                "first_n": len(first),
                "second_n": len(second),
                "first_k": a.selection["k"],
                "second_k": b.selection["k"],
                "first_eligible_n": int(first.cluster_eligible.sum()),
                "second_eligible_n": int(second.cluster_eligible.sum()),
                **{f"first_to_second_{k}": v for k, v in ab.items()},
                **{f"second_to_first_{k}": v for k, v in ba.items()},
                "first_method_ari": a.selection.get("adjusted_rand_all", math.nan),
                "second_method_ari": b.selection.get("adjusted_rand_all", math.nan),
                "status": "PARTITION_AGREEMENT_ONLY_NOT_TACTICAL_VALIDATION"
                if agrees
                else "UNSTABLE_PARTITION"
                if comparable
                else "NOT_COMPARABLE",
                "confidence": "Low",
                "ci_reason": "ARI_DIAGNOSTIC_NO_SAMPLING_INTERVAL",
                "confidence_reason": "TWO_OBSERVED_HALVES_NOT_EXTERNAL_VALIDATION",
                "provenance_id": run.scope("split_half_delivery_families", team_id=int(team)),
            }
        )
        LOGGER.info(
            "Split-half %s / %s: %s; ARI %.3f / %.3f",
            run.team_names[int(team)],
            kind,
            records[-1]["status"],
            ab["ari"],
            ba["ari"],
        )
    return pd.DataFrame(records)


def ratio_draws(part: pd.DataFrame, ids: list[int], seed: int) -> tuple[dict, np.ndarray]:
    """Resample actual match blocks; never create/interpolate football observations."""
    values = part.set_index("match_id").reindex(ids)
    if values.numerator.isna().any() or values.denominator.isna().any():
        raise ValueError("Stability input lacks an actual catalog match contribution")
    num, den = values.numerator.to_numpy(float), values.denominator.to_numpy(float)
    weights = np.random.default_rng(seed).multinomial(
        len(ids), np.full(len(ids), 1 / len(ids)), size=config.BOOTSTRAP_REPLICATES
    )
    denominators = weights @ den
    draws = np.divide(
        weights @ num, denominators, out=np.full(len(weights), np.nan), where=denominators > 0
    )
    valid = draws[np.isfinite(draws)]
    alpha = (1 - config.INTERVAL_LEVEL) / 2
    enough = len(valid) >= config.BOOTSTRAP_REPLICATES * config.MIN_BOOTSTRAP_VALID_FRACTION
    estimate = float(num.sum() / den.sum()) if den.sum() > 0 else math.nan
    low, high = np.quantile(valid, [alpha, 1 - alpha]) if enough else [math.nan, math.nan]
    return {
        "estimate": estimate,
        "ci_low": float(low),
        "ci_high": float(high),
        "n": int(values.support_n.sum()),
        "matches": len(ids),
        "unknown_n": int(values.unknown_n.sum()),
        "valid_bootstrap": len(valid),
    }, draws


def pressing_stability(contributions: pd.DataFrame, splits: dict, run: AnalysisRun) -> pd.DataFrame:
    """Compare all declared pressing metrics; expose shifts without proving equivalence."""
    records = []
    for (team, metric), group in contributions.groupby(["team_id", "metric"], sort=True):
        first_ids, second_ids = splits[int(team)]
        a, da = ratio_draws(group, first_ids, config.RANDOM_SEED)
        b, db = ratio_draws(group, second_ids, config.RANDOM_SEED + 1)
        delta = db - da
        valid = delta[np.isfinite(delta)]
        enough = len(valid) >= config.BOOTSTRAP_REPLICATES * config.MIN_BOOTSTRAP_VALID_FRACTION
        alpha = (1 - config.INTERVAL_LEVEL) / 2
        lo, hi = np.quantile(valid, [alpha, 1 - alpha]) if enough else [math.nan, math.nan]
        p = (
            min(1.0, max(2 / (len(valid) + 1), 2 * min((valid <= 0).mean(), (valid >= 0).mean())))
            if enough
            else math.nan
        )
        supported = (
            min(a["n"], b["n"]) >= config.MEDIUM_SAMPLE_EVENTS
            and min(a["matches"], b["matches"]) >= config.STABILITY_MIN_HALF_MATCHES
        )
        records.append(
            {
                "team_id": int(team),
                "team": run.team_names[int(team)],
                "metric": metric,
                "unit": group.unit.iloc[0],
                **{f"first_{k}": v for k, v in a.items()},
                **{f"second_{k}": v for k, v in b.items()},
                "difference": b["estimate"] - a["estimate"],
                "difference_low": float(lo),
                "difference_high": float(hi),
                "bootstrap_p": p,
                "supported": supported,
                "confidence": "Low",
                "ci_reason": "CONDITIONAL_90_PERCENT_REAL_MATCH_BOOTSTRAP"
                if enough
                else "INSUFFICIENT_KNOWN_DENOMINATOR",
                "provenance_id": run.scope("split_half_pressing", team_id=int(team)),
            }
        )
    result = pd.DataFrame(records)
    result["bootstrap_q"] = np.nan
    finite = result.loc[result.bootstrap_p.notna()].sort_values("bootstrap_p", kind="stable")
    q = finite.bootstrap_p.to_numpy() * len(finite) / np.arange(1, len(finite) + 1)
    result.loc[finite.index, "bootstrap_q"] = np.minimum(1, np.minimum.accumulate(q[::-1])[::-1])
    excludes = result.difference_low.gt(0) | result.difference_high.lt(0)
    result["status"] = np.where(
        ~result.supported | result.difference_low.isna(),
        "INSUFFICIENT_EVIDENCE",
        np.where(
            excludes & result.bootstrap_q.le(config.EXPLORATORY_FDR),
            "EXPLORATORY_SHIFT_FDR_GUARDED",
            "NO_SHIFT_DETECTED_NOT_PROOF_OF_STABILITY",
        ),
    )
    return result


def manual_audit(
    features: pd.DataFrame,
    pressures: pd.DataFrame,
    routines: pd.DataFrame,
    clusters: pd.DataFrame,
    press: pd.DataFrame,
    run: AnalysisRun,
) -> pd.DataFrame:
    """Select five random flagged delivery families and five pressure "
    "patterns, with source UUIDs."""
    rng = np.random.default_rng(config.RANDOM_SEED)
    low = routines.loc[
        routines.metric.eq("frequency_share")
        & routines.method.eq("kmeans")
        & routines.cluster.ge(0)
    ].copy()
    flags = clusters[["team_id", "setpiece_type", "status"]]
    low = low.merge(flags, on=["team_id", "setpiece_type"], validate="many_to_one")
    low = low.loc[
        low.confidence.eq("Low") | low.status.ne("PARTITION_AGREEMENT_ONLY_NOT_TACTICAL_VALIDATION")
    ]
    core = press.loc[
        press.metric.isin(config.STABILITY_PRESS_METRICS)
        & (
            press.status.eq("EXPLORATORY_SHIFT_FDR_GUARDED")
            | press.metric.eq("intensity_outside_own_third")
        )
    ]
    selected = [
        ("setpiece", low.iloc[i])
        for i in rng.choice(len(low), size=config.MANUAL_AUDIT_PER_FAMILY, replace=False)
    ]
    selected += [
        ("pressing", core.iloc[i])
        for i in rng.choice(len(core), size=config.MANUAL_AUDIT_PER_FAMILY, replace=False)
    ]
    loader = EventLoader(config.RAW, run.database, run.identity)
    cache, rows = {}, []
    for number, (family, row) in enumerate(selected, 1):
        team = int(row.team_id)
        if family == "setpiece":
            part = features.loc[
                features.team_id.eq(team)
                & features.setpiece_type.eq(row.setpiece_type)
                & features.kmeans_cluster.eq(int(row.cluster))
            ]
            column, pattern = "restart_event_id", f"{row.setpiece_type} K{int(row.cluster):02d}"
        else:
            part = pressures.loc[pressures.team_id.eq(team)].copy()
            if row.metric == "pressure_regain_5s":
                part = part.loc[part.regain_flag.notna()]
            elif row.metric == "intensity_outside_own_third":
                part = part.loc[part.x.ge(40)]
            else:
                part = part.loc[part.x.notna()]
            column, pattern = "pressure_event_id", row.metric
        cohort = part[column].tolist()
        sample = part.iloc[np.sort(rng.choice(len(part), size=min(5, len(part)), replace=False))]
        evidence = []
        for event in sample.itertuples():
            mid = int(event.match_id)
            if mid not in cache:
                raw, _ = loader.read_events(mid)
                cache[mid] = {e["id"]: e for e in raw}
            eid = getattr(event, column)
            raw = cache[mid][eid]
            evidence.append(
                {
                    "match_id": mid,
                    "event_id": eid,
                    "period": raw["period"],
                    "timestamp": raw["timestamp"],
                    "type": raw["type"]["name"],
                }
            )
        rows.append(
            {
                "audit_number": number,
                "family": family,
                "team_id": team,
                "team": run.team_names[team],
                "pattern": pattern,
                "flag_reason": (
                    "LOW_CONFIDENCE_EVENT_CLOCK_PROXY"
                    if family == "pressing" and row.metric == "intensity_outside_own_third"
                    else "SOURCE_LOW_CONFIDENCE_METHOD_OR_SAMPLE"
                    if family == "setpiece"
                    and row.status == "PARTITION_AGREEMENT_ONLY_NOT_TACTICAL_VALIDATION"
                    else row.status
                ),
                "n": len(cohort),
                "event_ids": json.dumps(cohort),
                "review_examples": json.dumps(evidence),
                "video_review_status": "NOT_PERFORMED_NO_VIDEO_SUPPLIED",
                "review_question": (
                    "Check the recorded action, sequence boundary and tactical context "
                    "against licensed match video; record agreement/disagreement without "
                    "inferring off-ball intent."
                ),
                "provenance_id": run.scope("manual_video_audit_queue", team_id=team),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    """Write all validation diagnostics and ten actual-cohort video-review candidates."""
    upstream = [
        config.DERIVED / p
        for p in (
            "stage3/features_and_assignments.csv",
            "stage3/routine_statistics.csv",
            "stage4/pressures.csv",
            "stage4/metric_match_contributions.csv",
        )
    ]
    run = AnalysisRun(
        "stage6",
        {
            "split": "FIRST_19_VS_LAST_19_ACTUAL_CLUB_FIXTURES_BY_DATE_AND_ID",
            "partition_ari_guard": config.STABILITY_PARTITION_ARI,
            "minimum_comparable_events": config.STABILITY_MIN_COMPARABLE_EVENTS,
            "minimum_half_matches": config.STABILITY_MIN_HALF_MATCHES,
            "bootstrap_replicates": config.BOOTSTRAP_REPLICATES,
            "fdr": config.EXPLORATORY_FDR,
            "random_seed": config.RANDOM_SEED,
            "video_validation": "OPTIONAL_EXTERNAL_REVIEW_NOT_FABRICATED",
        },
        upstream,
    )
    frames = [pd.read_csv(p, low_memory=False) for p in upstream]
    catalog = json.loads((config.RAW / "matches/11/27.json").read_text())
    splits = chronological_splits(catalog)
    split_rows = [
        {
            "team_id": team,
            "half": half,
            "match_id": mid,
            "provenance_id": run.scope("chronological_splits", team_id=team),
        }
        for team, (a, b) in sorted(splits.items())
        for half, ids in (("first", a), ("second", b))
        for mid in ids
    ]
    run.write_table("match_splits", pd.DataFrame(split_rows))
    with threadpool_limits(limits=1):
        clusters = cluster_stability(frames[0], splits, run)
        press = pressing_stability(frames[3], splits, run)
    run.write_table("cluster_stability", clusters)
    run.write_table("press_stability", press)
    audit = manual_audit(frames[0], frames[2], frames[1], clusters, press, run)
    run.write_table("manual_video_audit", audit)
    summary = {
        "teams": len(splits),
        "cluster_groups": len(clusters),
        "cluster_statuses": clusters.status.value_counts().to_dict(),
        "press_comparisons": len(press),
        "press_statuses": press.status.value_counts().to_dict(),
        "actual_audit_patterns": len(audit),
        "actual_audit_clips": sum(len(json.loads(x)) for x in audit.review_examples),
        "video_review_performed": False,
        "synthetic_analytical_rows": 0,
        "interpretation": (
            "Partition agreement and non-significant differences do not validate "
            "tactics, equivalence, causality or current-team behaviour."
        ),
    }
    (run.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    run.complete(checks=summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
