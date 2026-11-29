"""Stage 5 checks use the actual source snapshot, never synthetic football records."""

import json
import math
from contextlib import closing

import pytest
from pypdf import PdfReader
from threadpoolctl import threadpool_limits

from spm import config
from spm.report.brief import PresentationData, display_band, json_safe, overview_html
from spm.viz.setpiece_plots import presentation_routine
from spm.viz.theme import chart_html, dashboard_styles


@pytest.fixture(scope="module")
def real_presentation():
    if not (config.DERIVED / "stage4/run.json").exists():
        pytest.skip("Actual cached analytical snapshot unavailable; no synthetic substitute")
    with threadpool_limits(limits=1):
        return PresentationData()


def test_actual_catalog_membership_and_invalid_scope_rejected(real_presentation):
    data = real_presentation
    assert len(data.match_ids) == 380 and len(data.team_names) == 20
    assert all(len(mids) == 38 for mids in data.team_matches.values())
    assert config.KNOWN_MATCH_AUDIT_ID in data.scope_matches(config.FOCUS_TEAM_ID)
    other = next(
        team
        for team in data.team_names
        if config.KNOWN_MATCH_AUDIT_ID not in data.team_matches[team]
    )
    with pytest.raises(ValueError):
        data.scope_matches(other, config.KNOWN_MATCH_AUDIT_ID)
    with pytest.raises(ValueError):
        data.routine_cards(config.FOCUS_TEAM_ID, method="not_a_method")


def test_focal_claims_match_actual_rows_and_preserve_unknowns(real_presentation):
    data = real_presentation
    with threadpool_limits(limits=1):
        brief = data.brief(config.FOCUS_TEAM_ID)
    features = data.tables["features"]
    part = features.loc[features.team_id.eq(config.FOCUS_TEAM_ID)]
    assert brief["restart_count"] == len(part)
    assert len(brief["routines"]) == 3 and len(brief["defence"]) == 2
    for card in brief["routines"]:
        actual = part.loc[
            part.setpiece_type.eq(card["kind"]) & part.kmeans_cluster.eq(card["cluster"])
        ]
        assert set(card["event_ids"]) == set(actual.restart_event_id)
        assert card["n"] == len(actual)
        assert math.isclose(
            card["share"]["estimate"],
            len(actual) / len(part.loc[part.setpiece_type.eq(card["kind"])]),
        )
        assert card["confidence"] in ("Medium", "Low")
    pressures = data.tables["pressures"].loc[
        data.tables["pressures"].team_id.eq(config.FOCUS_TEAM_ID)
    ]
    assert brief["unknown_pressure_windows"] == pressures.regain_flag.isna().sum() == 693
    assert all(
        isinstance(claim["event_ids"], list)
        for claim in brief["attack_claims"] + brief["their_attack_claims"]
    )
    assert len(brief["attack_claims"][2]["event_ids"]) == brief["attack_claims"][2]["n"]
    actual_ids = set(features.restart_event_id)
    for claim in brief["their_attack_claims"]:
        assert set(claim["event_ids"]) <= actual_ids
        assert f"n={claim['n']}" in claim["statement"]
    assert all("confidence" in card for card in brief["metrics"])
    assert len(brief["attack_claims"]) == len(brief["their_attack_claims"]) == 3
    assert "NaN" not in json.dumps(json_safe(brief), allow_nan=False)


def test_one_real_match_is_low_and_does_not_borrow_season_intervals(real_presentation):
    data = real_presentation
    with threadpool_limits(limits=1):
        brief = data.brief(config.FOCUS_TEAM_ID, config.KNOWN_MATCH_AUDIT_ID)
    assert brief["match_ids"] == [config.KNOWN_MATCH_AUDIT_ID]
    assert brief["confidence"] == "Low"
    for card in brief["metrics"]:
        assert card["n_matches"] == 1 and card["confidence"] == "Low"
        assert math.isnan(card["ci_low"]) and math.isnan(card["ci_high"])
        assert "unavailable" in display_band(card, card["percent"])
    for card in brief["routines"]:
        assert card["confidence"] == "Low" and math.isnan(card["share"]["ci_low"])
        assert card["hypothesis"].startswith("Season family label")


def test_charts_are_source_backed_accessible_and_remote_asset_free(real_presentation):
    data = real_presentation
    card = data.routine_cards(config.FOCUS_TEAM_ID)[0]
    svg = presentation_routine(data, card)
    assert "<svg" in svg and card["event_ids"][0] in svg
    # Use the actual stored source record, rather than a made-up provenance fixture.
    import sqlite3

    with closing(sqlite3.connect(config.DERIVED / "provenance.sqlite")) as connection:
        connection.row_factory = sqlite3.Row
        record = dict(
            connection.execute(
                "SELECT * FROM provenance WHERE provenance_id=?", (card["source_provenance_id"],)
            ).fetchone()
        )
    wrapped = chart_html(svg, record, "Real actual source deliveries")
    assert 'alt="Real actual source deliveries"' in wrapped
    assert record["provenance_id"] in wrapped and record["code_commit"] in wrapped
    assert "match_ids=" in wrapped and "retrieved_UTC=" in wrapped
    css = dashboard_styles()
    assert "FONT_DATA" not in css and "FONT_BOLD_DATA" not in css
    assert "https://" not in css and "prefers-reduced-motion" in css
    with threadpool_limits(limits=1):
        brief = data.brief(config.FOCUS_TEAM_ID)
    page = overview_html(data, brief, record)
    assert data.team_names[config.FOCUS_TEAM_ID] in page and "StatsBomb" in page
    assert "data:image/" in page and "https://" not in page


def test_all_built_briefs_are_one_page_a4_with_real_scope_and_current_evidence():
    path = config.DERIVED / "stage5/presentation.json"
    if not path.exists():
        pytest.skip("No completed real Stage 5 build yet")
    manifest = json.loads(path.read_text())
    assert len(manifest["briefs"]) == 21
    assert len(manifest["team_records"]) == 20
    for item in manifest["briefs"]:
        pdf = config.ROOT / "outputs/stage5" / f"{item['stem']}.pdf"
        reader = PdfReader(pdf)
        assert len(reader.pages) == 1
        page = reader.pages[0]
        assert math.isclose(float(page.mediabox.width), 595.2756, abs_tol=1)
        text = page.extract_text()
        assert "StatsBomb" in text and item["provenance_id"] in text
        assert all(str(mid) in text for mid in item["match_ids"])
        evidence = json.loads(pdf.with_suffix(".evidence.json").read_text())
        assert evidence["synthetic_analytical_rows"] == 0
        assert len(evidence["brief"]["attack_claims"]) == 3
        assert len(evidence["brief"]["their_attack_claims"]) == 3
        if item["match_id"] is not None:
            assert evidence["brief"]["confidence"] == "Low"
            assert all(c["ci_low"] is None and c["ci_reason"] for c in evidence["brief"]["metrics"])


def test_streamlit_configuration_is_loopback_only_without_usage_telemetry():
    import tomllib

    cfg = tomllib.loads((config.ROOT / ".streamlit/config.toml").read_text())
    assert cfg["server"]["address"] == "127.0.0.1"
    assert cfg["browser"]["gatherUsageStats"] is False


@pytest.mark.integration
def test_native_dashboard_actual_selectors_and_drilldown():
    if not (config.DERIVED / "stage5/presentation.json").exists():
        pytest.skip("Completed real presentation build required")
    from streamlit.testing.v1 import AppTest

    # A clean-code build is required; do not spoof identity while editing presentation files.
    from spm.data.provenance import code_identity

    saved = json.loads((config.DERIVED / "stage5/presentation.json").read_text())
    if code_identity()["code_tree_sha256"] != saved["render_identity"]["code_tree_sha256"]:
        pytest.skip("Presentation source changed: rebuild before browser-equivalent QA")
    app = AppTest.from_file(str(config.ROOT / "src/spm/dash/app.py"), default_timeout=90).run()
    assert not app.exception and not app.error
    assert app.selectbox(key="club").value == config.FOCUS_TEAM_ID
    app.selectbox(key="club").select(220).run()
    assert not app.exception and not app.error and app.selectbox(key="club").value == 220
    app.session_state["analysis_view"] = "Set pieces"
    app.run()
    assert not app.exception and app.selectbox(key="restart_type").value == "Corner"
    app.selectbox(key="restart_type").select("Free Kick").run()
    app.selectbox(key="routine_method").select("hdbscan").run()
    assert not app.exception and not app.error
    app.session_state["analysis_view"] = "Pressing"
    app.run()
    assert not app.exception and not app.error
    app.session_state["analysis_view"] = "Match drill-down"
    app.run()
    assert not app.exception and not app.error
    assert len(app.dataframe) >= 2
    app.session_state["analysis_view"] = "Data quality"
    app.run()
    assert not app.exception and not app.error


@pytest.mark.integration
def test_native_validation_tab_uses_completed_real_diagnostics():
    if not (config.DERIVED / "stage6/run.json").exists():
        pytest.skip("Run make validate report first")
    from streamlit.testing.v1 import AppTest

    from spm.data.provenance import code_identity

    saved = json.loads((config.DERIVED / "stage5/presentation.json").read_text())
    if code_identity()["code_tree_sha256"] != saved["render_identity"]["code_tree_sha256"]:
        pytest.skip("Rebuild presentation before UI QA")
    app = AppTest.from_file(str(config.ROOT / "src/spm/dash/app.py"), default_timeout=90).run()
    app.session_state["analysis_view"] = "Validation"
    app.run()
    assert not app.exception and not app.error
    assert len(app.dataframe) == 3
