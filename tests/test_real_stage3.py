"""New mining checks use actual cached observations only; no generated football fixtures."""

import json
import math

import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from spm.config import DERIVED, FOCUS_TEAM_ID, RAW
from spm.data.loader import EventLoader
from spm.data.provenance import AnalysisRun, code_identity
from spm.setpieces.cluster import fit_routines
from spm.setpieces.defence import defensive_tables
from spm.setpieces.features import EXCLUDED_CLUSTER_FEATURES, build_features, snapshot_count
from spm.setpieces.outcomes import MatchBootstrap, control_false_discoveries


@pytest.fixture(scope="module")
def real_features():
    path = DERIVED / "stage2/setpieces.csv"
    if not path.exists():
        pytest.skip("Real cache absent; no substitute football data is generated")
    data = pd.read_csv(path)
    return build_features(data.loc[data.team_id.eq(FOCUS_TEAM_ID)].copy())


def test_features_preserve_real_ids_missingness_and_outcome_separation(real_features):
    assert not real_features.restart_event_id.str.startswith("SYNTHETIC").any()
    assert real_features.attackers_in_box.isna().all()
    assert (
        real_features.loc[~real_features.cluster_eligible, "cluster_eligibility_reason"]
        .isin(["MISSING_CORE_COORDINATE_OR_LENGTH_NO_IMPUTATION", "ATYPICAL_SOURCE_RESTART_ANCHOR"])
        .all()
    )
    no_shot = real_features.sequence_complete & real_features.shot_count.eq(0)
    assert real_features.loc[no_shot, "sequence_xg"].eq(0).all()
    assert (
        real_features.loc[no_shot, "sequence_xg_reason"]
        .eq("STRUCTURAL_ZERO_NO_SHOT_OBSERVED")
        .all()
    )
    assert {"shot_flag", "goal_flag", "sequence_xg"} <= EXCLUDED_CLUSTER_FEATURES.keys()
    for row in real_features.loc[
        real_features.outcome_eligible & real_features.shot_count.gt(0)
    ].itertuples():
        assert math.isclose(row.sequence_xg, sum(x["xg"] for x in json.loads(row.shot_xg_values)))


def test_real_delivery_models_deterministic_and_examples_observed(real_features):
    corners = real_features.loc[real_features.setpiece_type.eq("Corner")]
    first, second = fit_routines(corners), fit_routines(corners)
    assert np.array_equal(first.labels, second.labels)
    assert np.array_equal(first.density_labels, second.density_labels)
    assert set(first.examples.values()) <= set(corners.restart_event_id)
    assert not any(
        "shot_flag" in name or "goal_flag" in name or "sequence_xg" in name
        for name in json.loads(first.selection["matrix_features"])
    )
    for labels in (first.labels, first.density_labels):
        assert all(np.count_nonzero(labels == label) >= 5 for label in set(labels) - {-1})
    for candidate in first.candidates:
        assert set(json.loads(candidate["silhouette_sample_event_ids"])) <= set(
            corners.restart_event_id
        )
    supported = [row for row in first.candidates if row["all_clusters_meet_minimum"]]
    if first.selection["k"] > 1:
        assert first.selection["silhouette"] == max(row["silhouette"] for row in supported)


def test_missing_and_small_real_samples_are_not_forced_into_families(real_features):
    missing = real_features.loc[~real_features.cluster_eligible]
    if not missing.empty:
        assert (fit_routines(missing).labels == -1).all()
    small = real_features.loc[real_features.cluster_eligible].head(4)
    fit = fit_routines(small)
    assert (fit.labels == -1).all() and fit.examples == {}


def test_large_real_group_scores_observed_subset_but_fits_all(real_features):
    group = real_features.loc[real_features.setpiece_type.eq("Throw-in")]
    fit = fit_routines(group, density=False)
    assert fit.selection["eligible_n"] == int(group.cluster_eligible.sum())
    assert all(row["silhouette_n"] <= 500 for row in fit.candidates)
    assert all(
        len(json.loads(row["silhouette_sample_event_ids"])) == row["silhouette_n"]
        for row in fit.candidates
    )


def test_match_bootstrap_uses_observed_matches_and_known_point_estimate(real_features):
    data = real_features.loc[real_features.setpiece_type.eq("Corner")]
    ids = data.match_id.unique().tolist()
    boot, repeat = MatchBootstrap(ids), MatchBootstrap(ids)
    assert np.array_equal(boot.weights, repeat.weights)
    assert np.all(boot.weights.sum(axis=1) == len(ids))
    valid = data.outcome_eligible.to_numpy()
    values = np.where(valid, data.shot_flag.to_numpy(float), 0.0)
    with threadpool_limits(limits=1):
        result = boot.ratio(data, values, valid.astype(float))
        comparison = boot.comparison(
            data, values, valid.astype(float), np.ones(len(data), dtype=bool)
        )
    assert math.isclose(
        result.estimate, data.loc[data.outcome_eligible, "shot_flag"].astype(float).mean()
    )
    assert 0 <= result.ci_low <= result.estimate <= result.ci_high <= 1
    assert comparison["difference_reason"] == "INSUFFICIENT_MATCH_OR_BOOTSTRAP_SUPPORT"
    assert math.isnan(comparison["baseline"])
    one_match = data.loc[data.match_id.eq(ids[0])]
    small_result = boot.ratio(
        one_match, one_match.shot_flag.to_numpy(float), np.ones(len(one_match))
    )
    assert math.isnan(small_result.ci_low) and small_result.confidence == "Low"
    with pytest.raises(ValueError):
        MatchBootstrap([])


def test_zero_observed_goals_do_not_claim_unseen_event_certainty(real_features):
    data = real_features.loc[real_features.outcome_eligible & real_features.goal_flag.eq(False)]
    boot = MatchBootstrap(data.match_id.unique().tolist())
    result = boot.ratio(data, data.goal_flag.to_numpy(float), np.ones(len(data)))
    assert result.estimate == 0 and result.confidence == "Low"
    assert result.ci_reason == "DEGENERATE_OBSERVED_BOOTSTRAP_CANNOT_BOUND_UNSEEN_EVENTS"


def test_shot_snapshot_is_not_substituted_for_corner_time(real_features):
    first = real_features.iloc[0]
    events, _ = EventLoader(RAW, DERIVED / "provenance.sqlite").read_events(int(first.match_id))
    corner = next(
        event for event in events if event.get("pass", {}).get("type", {}).get("name") == "Corner"
    )
    assert math.isnan(snapshot_count(corner)[0])
    shot = next(event for event in events if event.get("shot", {}).get("freeze_frame"))
    count, reason = snapshot_count(shot)
    assert 0 <= count <= len(shot["shot"]["freeze_frame"])
    assert "NOT_TOTAL_ATTACKERS" in reason


def test_actual_lineage_and_defensive_missing_claims(real_features):
    if code_identity()["code_dirty"]:
        pytest.skip("Clean commit required for real reviewable lineage, never spoof code identity")
    run = AnalysisRun(
        "real_validation",
        {"purpose": "real-input software verification"},
        [DERIVED / "stage2/setpieces.csv"],
    )
    part = real_features.loc[real_features.match_id.eq(real_features.match_id.iloc[0])].copy()
    # Restore only the actual opponents' rows from this real match for defensive mapping.
    original = pd.read_csv(DERIVED / "stage2/setpieces.csv")
    part = build_features(original.loc[original.match_id.eq(part.match_id.iloc[0])])
    pid = run.scope("actual_single_match", match_ids=[int(part.match_id.iloc[0])])
    assert run.record(pid)["source"] == "StatsBomb Open Data"
    part["provenance_id"] = pid
    run.write_table("actual_subset", part)
    with pytest.raises(ValueError):
        run.write_table("missing_lineage_rejected", part.drop(columns="provenance_id"))
    defence, contacts = defensive_tables(part, run)
    assert defence.marking_style.isna().all()
    assert contacts.true_first_contact_win_rate.isna().all()
    assert contacts.confidence.eq("Low").all()
    run.complete(checks={"real_data_only": True})
    assert json.loads((run.output / "run.json").read_text())["status"] == "COMPLETE"


def test_saved_real_comparison_flags_have_support():
    path = DERIVED / "stage3/league_comparisons.csv"
    if not path.exists():
        pytest.skip("No completed real mining output yet")
    raw = pd.read_csv(path)
    checked = control_false_discoveries(raw)
    assert np.allclose(checked.bootstrap_q, raw.bootstrap_q, equal_nan=True)
    selected = checked.loc[checked.unusual_exploratory]
    assert selected.nominal_interval_excludes_zero.all() and selected.bootstrap_q.le(0.10).all()
    assert selected.n.ge(20).all() and selected.n_matches.ge(10).all()
