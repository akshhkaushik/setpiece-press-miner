"""All football observations here come from pinned real source files; no generated records."""

import json
import sqlite3
from contextlib import closing

import pytest

from spm import config
from spm.data.loader import (
    SchemaError,
    parse_results_json,
    read_results_archive,
    result_club_identity,
    result_score_pair,
)
from spm.data.provenance import code_identity, record_provenance
from spm.report.history import season_census, source_reconciliation


@pytest.fixture(scope="module")
def archive():
    root = config.RAW / "results"
    if not (root / "manifest.json").exists():
        pytest.skip("Pinned results cache absent; no substitute data")
    return read_results_archive(root)


def test_all_ten_seasons_have_complete_reported_scores_and_conserved_totals(archive):
    datasets, manifest = archive
    clubs = json.loads((config.ROOT / "src/spm/report/templates/history_clubs.json").read_text())[
        "clubs"
    ]
    assert len(manifest["files"]) == 25
    assert len(datasets) == 20
    assert sum(len(d["matches"]) for d in datasets) == 5108
    assert len(clubs) == 118  # 117 from the pinned results plus Real Oviedo (2025/26)
    for d in datasets:
        matches, totals = season_census(d, clubs)
        assert (
            len(matches) == config.RESULTS_EXPECTED_FIXTURES[d["competition"]][int(d["season"][:4])]
        )
        assert sum(t["played"] for t in totals.values()) == len(matches) * 2
        assert sum(t["gf"] for t in totals.values()) == sum(t["ga"] for t in totals.values())
        assert sum(t["W"] for t in totals.values()) == sum(t["L"] for t in totals.values())
        for t in totals.values():
            assert t["played"] == t["W"] + t["D"] + t["L"]
            assert t["played"] == t["first"]["played"] + t["second"]["played"]
            assert t["gf"] == t["first"]["gf"] + t["second"]["gf"]
            assert len(t["form"]) == min(5, t["played"])
            if d["competition"] == "laliga":
                assert t["played"] == 38
                assert t["points"] == 3 * t["W"] + t["D"]
            else:
                assert t["points"] is None
        for m in matches:
            assert m["score"] is not None
            assert m["home"] != m["away"]
            assert m["detail"]["p"] is None or m["detail"]["p"][0] != m["detail"]["p"][1]
    assert {d["season"] for d in datasets} == {f"{y}-{str(y + 1)[2:]}" for y in range(2015, 2025)}


def test_2015_results_independently_agree_with_all_380_statsbomb_matches(archive):
    d = next(d for d in archive[0] if d["competition"] == "laliga" and d["season"] == "2015-16")

    def key(first, second):
        return tuple(result_club_identity(n, "laliga")["key"] for n in (first, second))

    actual = json.loads((config.RAW / "matches/11/27.json").read_text())
    lookup = {
        key(m["home_team"]["home_team_name"], m["away_team"]["away_team_name"]): m for m in actual
    }
    assert len(lookup) == 380
    for m in d["matches"]:
        s = lookup[key(m["home_raw"], m["away_raw"])]
        assert m["date"] == s["match_date"]
        assert m["score"] == [s["home_score"], s["away_score"]]


def test_upstream_text_resolves_real_2025_export_defects_without_manual_fills(archive):
    datasets, manifest = archive
    audit = source_reconciliation(datasets, config.RAW / "results", manifest)
    assert len(audit) == 13
    assert sum(a["competition"] == "laliga" for a in audit) == 10
    final = next(a for a in audit if a["date"] == "2025-05-31")
    assert final["upstream_reported_score"] == [5, 0]
    assert final["export_score"].get("ft") is None
    pens = [a for a in audit if a["upstream_penalties"]]
    assert {tuple(a["upstream_penalties"]) for a in pens} == {(1, 4), (2, 4)}
    for a in audit:
        assert a["selected_record"].startswith("line:")
        assert "NO_MANUAL_SCORE_FILL" in a["action"]


def test_actual_text_extra_time_and_missing_subscores_are_preserved(archive):
    text = [d for d in archive[0] if d["source"]["path"].endswith(".txt")]
    rows = [m for d in text for m in d["matches"]]
    et = [m for m in rows if m["score_basis"] == "PROVIDED_ET"]
    assert et
    assert all(m["score_details"]["et"] == m["score"] for m in et)
    unqualified = [m for m in rows if m["score_basis"] == "UNQUALIFIED_TEXT_RESULT"]
    assert unqualified and all(m["score_details"]["ft"] is None for m in unqualified)
    assert any(m["time"] is None for m in rows)
    assert all(m["missing_reason"] == "NOT_RECORDED_IN_SOURCE" for m in rows)
    assert all(
        (k in m["missing"]) == (m["score_details"][k] is None)
        for m in rows
        for k in ("ft", "ht", "et", "p")
    )


def test_invalid_real_export_shootout_is_rejected_and_unknown_scores_stay_unknown(archive):
    manifest = archive[1]
    bad_ucl = next(s for s in manifest["files"] if s["path"] == "2024-25/uefa.cl.json")
    with pytest.raises(SchemaError, match="cannot be tied"):
        parse_results_json((config.RAW / "results" / bad_ucl["cache_path"]).read_bytes())
    bad_ll = next(s for s in manifest["files"] if s["path"] == "2024-25/es.1.json")
    rows = parse_results_json((config.RAW / "results" / bad_ll["cache_path"]).read_bytes())
    assert sum(m["score"] is None for m in rows) == 10
    for invalid in ("unrecorded", [], [None, None], [True, False], [-1, 0]):
        with pytest.raises(SchemaError):
            result_score_pair(invalid, "ft")
    assert result_score_pair(None, "ft") is None


def test_result_sources_do_not_inherit_statsbomb_provider_identity(tmp_path, archive):
    d = archive[0][0]
    s = d["source"]
    db = tmp_path / "audit.sqlite"
    pid = record_provenance(
        db,
        artifact="real-results-audit",
        competition_id=None,
        season_id=None,
        match_ids=[m["source_record"] for m in d["matches"]],
        retrieved_at_utc=s["retrieved_at_utc"],
        source_url=s["url"],
        input_sha256=s["sha256"],
        source="OpenFootball CC0",
        data_commit=s["commit"],
        identity=code_identity(),
    )
    with closing(sqlite3.connect(db)) as con:
        row = con.execute(
            "SELECT source,data_commit,source_url,match_ids FROM provenance WHERE provenance_id=?",
            (pid,),
        ).fetchone()
    assert row[:3] == ("OpenFootball CC0", s["commit"], s["url"])
    assert len(json.loads(row[3])) == 380
    assert row[1] != config.DATA_COMMIT


def test_public_history_matches_pinned_source_and_actor_totals(archive):
    root = config.ROOT / "outputs/club_web"
    if not (root / "data/history-index.json").exists():
        pytest.skip("Historical publication not built yet")
    index = json.loads((root / "data/history-index.json").read_text())
    clubs = {c["key"]: c for c in index["clubs"]}
    assert index["synthetic_observations"] is False
    assert index["ci_unavailable_reason"] == "NOT_APPLICABLE_DESCRIPTIVE_CENSUS"
    for d in archive[0]:
        expected, totals = season_census(d, clubs)
        p = next(
            p
            for p in index["seasons"]
            if p["competition"] == d["competition"] and p["season"] == d["season"]
        )
        assert p["totals"] == totals
        assert json.loads((root / p["file"]).read_text())["matches"] == expected
        assert p["source"]["sha256"] == d["source"]["sha256"]
    actors = json.loads((root / "data/actors-2015-16.json").read_text())
    for team, counts in actors["clubs"].items():
        native = json.loads((root / f"data/{team}.json").read_text())
        assert actors["data_commit"] == config.DATA_COMMIT
        assert set(actors["provenance"][team]["match_ids"]) == {m["id"] for m in native["matches"]}
        assert actors["provenance"][team]["provenance_id"]
        assert counts["pressures"]["total_events"] == native["pressure_count"]
        assert counts["restarts"]["total_events"] == sum(m["restarts"] for m in native["matches"])
        for bucket in counts.values():
            assert (
                sum(p["events"] for p in bucket["players"]) + bucket["unknown_actor_events"]
                == bucket["total_events"]
            )
