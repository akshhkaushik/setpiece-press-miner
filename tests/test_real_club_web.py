"""Public club-colour edition checks against the pinned real source snapshot."""

import json

import pandas as pd
import pytest

from spm import config
from spm.viz.theme import club_accent, club_styles, club_theme


def test_colour_references_are_explicit_and_kit_precision_is_not_invented():
    assert club_theme(217)["colors"][:2] == ["#004D98", "#A50044"]
    assert club_theme(220)["colors"] == ["#FFFFFF", "#C0C0C0"]
    assert "not a manufacturer" in club_theme(220)["basis"]
    assert "approximation" in club_theme(219)["basis"]
    assert club_accent(220) != "#FFFFFF"
    assert club_accent(222) != "#FFFF00"
    assert club_accent(208) != "#FFFF00"
    assert "#A50044" in club_styles(217)


def test_public_assets_contain_real_aggregates_and_no_raw_exports():
    root = config.ROOT / "outputs/club_web"
    if not (root / "data/index.json").exists():
        pytest.skip("Public view not built; no substitute football observations")
    index = json.loads((root / "data/index.json").read_text())
    assert len(index) == 20
    source = pd.read_csv(config.DERIVED / "stage3/features_and_assignments.csv", low_memory=False)
    source_press = pd.read_csv(
        config.DERIVED / "stage4/pressures.csv", usecols=["team_id", "match_id", "regain_flag"]
    )
    fixture_scopes = set()
    forbidden = {
        "event_ids",
        "event_id",
        "pressure_event_id",
        "restart_event_id",
        "sequence_event_ids",
        "raw_json",
        "canonical_end_x",
        "canonical_end_y",
    }

    def check_keys(value):
        if isinstance(value, dict):
            assert not forbidden.intersection(value)
            for v in value.values():
                check_keys(v)
        elif isinstance(value, list):
            for v in value:
                check_keys(v)

    for club in index:
        obj = json.loads((root / f"data/{club['id']}.json").read_text())
        check_keys(obj)
        assert obj["synthetic_analytical_rows"] == 0
        own = source.loc[source.team_id.eq(club["id"])]
        pressures = source_press.loc[source_press.team_id.eq(club["id"])]
        assert len(obj["matches"]) == 38
        for m in obj["matches"]:
            assert m["restarts"] == own.match_id.eq(m["id"]).sum()
            p = pressures.loc[pressures.match_id.eq(m["id"])]
            assert m["pressures"] == len(p)
            assert m["known"] == p.regain_flag.notna().sum()
            fixture_scopes.add(m["id"])
        for kind, methods in obj["family_counts"].items():
            for method, counts in methods.items():
                assert (
                    sum(
                        c["n"]
                        for c in obj["families"]
                        if c["kind"] == kind and c["method"] == method
                    )
                    + counts["rare"]
                    == counts["total"]
                )
        assert all((root / c["file"]).exists() for c in obj["press"])
        assert (root / obj["pdf"]).is_file()
    assert len(fixture_scopes) == 380
    allowed = {".html", ".css", ".js", ".json", ".svg", ".png", ".ttf", ".pdf"}
    files = [p for p in root.rglob("*") if p.is_file() and ".vercel" not in p.parts]
    assert all(p.suffix in allowed or p.name == "FONT-LICENSE.txt" for p in files)
    assert "Bitstream Vera Fonts Copyright" in (root / "FONT-LICENSE.txt").read_text()
    assert not any("data/raw" in str(p) or p.suffix == ".csv" for p in files)
    assert not any("Actual deliveries:" in p.read_text() for p in files if p.suffix == ".svg")
