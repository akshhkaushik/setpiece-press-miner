"""Chronological validation checks use only the pinned real match/event archive."""

import importlib.util
import json

import numpy as np
import pandas as pd
import pytest
from pypdf import PdfReader
from threadpoolctl import threadpool_limits

from spm import config
from spm.data.loader import EventLoader
from spm.setpieces.cluster import fit_routines


def module(name):
    path = config.ROOT / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


@pytest.fixture(scope="module")
def real_features():
    path = config.DERIVED / "stage3/features_and_assignments.csv"
    if not path.exists():
        pytest.skip("Real source snapshot absent; no substitute football data")
    return pd.read_csv(path, low_memory=False)


def test_actual_chronology_is_disjoint_complete_and_19_matches_each():
    if not (config.RAW / "matches/11/27.json").exists():
        pytest.skip("Real catalog absent; no generated source fixtures")
    matches = json.loads((config.RAW / "matches/11/27.json").read_text())
    splits = module("stage6_validate").chronological_splits(matches)
    dates = {m["match_id"]: m["match_date"] for m in matches}
    assert len(splits) == 20
    for first, second in splits.values():
        assert len(first) == len(second) == 19
        assert not set(first) & set(second)
        assert max((dates[m], m) for m in first) <= min((dates[m], m) for m in second)
    assert set(m for pair in splits.values() for half in pair for m in half) == set(dates)


def test_training_only_codebook_predicts_its_real_rows_without_label_changes(real_features):
    actual = real_features.loc[
        real_features.team_id.eq(217) & real_features.setpiece_type.eq("Corner")
    ].reset_index(drop=True)
    with threadpool_limits(limits=1):
        fit = fit_routines(actual, size_sensitivity=False)
        labels, reasons = fit.predict_kmeans(actual)
    np.testing.assert_array_equal(labels, fit.labels)
    assert all(r in {"TRAINING_ONLY_KMEANS_CODEBOOK", "INELIGIBLE_GEOMETRY"} for r in reasons)
    assert fit.estimator.random_state == config.RANDOM_SEED
    assert not any(
        "shot" in n or "goal_flag" in n or "xg" in n
        for n in json.loads(fit.selection["matrix_features"])
    )


def test_held_out_assignments_are_compared_on_actual_rows_and_keep_unknowns(real_features):
    api = module("stage6_validate")
    matches = json.loads((config.RAW / "matches/11/27.json").read_text())
    ids = api.chronological_splits(matches)[217]
    source = real_features.loc[
        real_features.team_id.eq(217) & real_features.setpiece_type.eq("Corner")
    ]
    a = source.loc[source.match_id.isin(ids[0])].reset_index(drop=True)
    b = source.loc[source.match_id.isin(ids[1])].reset_index(drop=True)
    assert not set(a.restart_event_id) & set(b.restart_event_id)
    with threadpool_limits(limits=1):
        fit = fit_routines(a, size_sensitivity=False)
        other = fit_routines(b, size_sensitivity=False)
        result = api.transferred_agreement(b, fit, other.labels)
    assert result["comparable_n"] <= len(b)
    assert result["unclassified_n"] >= result["unseen_category_n"]
    assert np.isnan(result["ari"]) or -1 <= result["ari"] <= 1


def test_half_bootstrap_preserves_exact_source_ratio_and_counts():
    if not (config.DERIVED / "stage4/metric_match_contributions.csv").exists():
        pytest.skip("Real contribution table absent; run make all")
    api = module("stage6_validate")
    frame = pd.read_csv(config.DERIVED / "stage4/metric_match_contributions.csv")
    frame = frame.loc[frame.team_id.eq(217) & frame.metric.eq("press_height")]
    ids = api.chronological_splits(json.loads((config.RAW / "matches/11/27.json").read_text()))[
        217
    ][0]
    a, draws = api.ratio_draws(frame, ids, config.RANDOM_SEED)
    part = frame.loc[frame.match_id.isin(ids)]
    assert a["estimate"] == pytest.approx(part.numerator.sum() / part.denominator.sum())
    assert a["n"] == part.support_n.sum()
    assert a["unknown_n"] == part.unknown_n.sum()
    assert a["matches"] == 19
    assert len(draws) == config.BOOTSTRAP_REPLICATES
    assert a["ci_low"] <= a["ci_high"]


def test_generated_validation_and_random_audit_resolve_to_real_source_events():
    path = config.DERIVED / "stage6/run.json"
    if not path.exists():
        pytest.skip("Run make validate; no synthetic validation results")
    run = json.loads(path.read_text())
    assert run["status"] == "COMPLETE"
    clusters = pd.read_csv(config.DERIVED / "stage6/cluster_stability.csv")
    press = pd.read_csv(config.DERIVED / "stage6/press_stability.csv")
    assert len(clusters) == 80 and len(press) == 460
    assert clusters.first_matches.eq(19).all() and clusters.second_matches.eq(19).all()
    assert clusters.confidence.eq("Low").all()
    flagged = press.loc[press.status.eq("EXPLORATORY_SHIFT_FDR_GUARDED")]
    assert flagged.bootstrap_q.le(config.EXPLORATORY_FDR).all()
    assert (flagged.difference_low.gt(0) | flagged.difference_high.lt(0)).all()
    audit = pd.read_csv(config.DERIVED / "stage6/manual_video_audit.csv")
    assert len(audit) == 10 and audit.family.value_counts().to_dict() == {
        "setpiece": 5,
        "pressing": 5,
    }
    assert audit.video_review_status.eq("NOT_PERFORMED_NO_VIDEO_SUPPLIED").all()
    loader = EventLoader(config.RAW, config.DERIVED / "provenance.sqlite")
    cache = {}
    n = 0
    for row in audit.itertuples():
        cohort = set(json.loads(row.event_ids))
        assert len(cohort) == row.n
        for event in json.loads(row.review_examples):
            mid = event["match_id"]
            if mid not in cache:
                events, _ = loader.read_events(mid)
                cache[mid] = {e["id"]: e for e in events}
            raw = cache[mid][event["event_id"]]
            assert event["event_id"] in cohort
            assert event["timestamp"] == raw["timestamp"] and event["period"] == raw["period"]
            n += 1
    assert n == 50


def test_portfolio_note_is_two_a4_pages_with_embedded_complete_provenance():
    path = config.ROOT / "outputs/portfolio/methods-note-draft.pdf"
    if not path.exists():
        pytest.skip("Run make portfolio; no substitute draft")
    reader = PdfReader(path)
    assert len(reader.pages) == 2
    assert all(abs(float(p.mediabox.width) - 595.2756) < 1 for p in reader.pages)
    assert all(abs(float(p.mediabox.height) - 841.8898) < 1 for p in reader.pages)
    evidence = json.loads(reader.attachments["evidence.json"][0])
    assert len(evidence["match_ids"]) == 380
    assert evidence["synthetic_analytical_rows"] == 0 and evidence["code_licence"] == "MIT"
    text = "\n".join(p.extract_text() for p in reader.pages)
    assert "LOCAL DRAFT" in text and "No video review is claimed" in text


def test_portable_lock_contains_no_absolute_machine_paths():
    text = (config.ROOT / "requirements.lock").read_text()
    assert "file://" not in text and "/Users/" not in text
    assert all("==" in line for line in text.splitlines() if line and not line.startswith("#"))


def test_reproduction_reads_full_real_cohorts_and_compares_audit_scope(tmp_path):
    import shutil

    source = config.DERIVED / "stage6/manual_video_audit.csv"
    if not source.exists():
        pytest.skip("Real audit cohort absent; run make validate")
    frame = pd.read_csv(source)
    assert frame.event_ids.str.len().max() > 131072
    destination = tmp_path / "data/derived/stage6"
    destination.mkdir(parents=True)
    shutil.copy2(source, destination / source.name)
    (tmp_path / "data/derived/provenance.sqlite").symlink_to(config.DERIVED / "provenance.sqlite")
    hashes = module("reproduce").analytical_hashes(tmp_path)
    actual = hashes["stage6/manual_video_audit.csv"]
    assert actual["rows"] == 10
    assert "provenance_id" in actual["columns"]
    assert "event_ids" in actual["columns"]
    assert len(actual["sha256"]) == 64
