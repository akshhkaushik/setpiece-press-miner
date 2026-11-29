"""Add La Liga 2025/26 results to a built club_web folder, from openplay's match table.

OpenFootball results in this archive stop at 2024/25. This script adds one season from a
different source (openplay, github.com/nlbair/openplay, release data-v0.1.0). The author
says its data was collected from public match pages, so the season is labelled as third
party in the site. Results are read as given; a missing score stops the build.

Usage: python scripts/openplay_results.py OPENPLAY_CACHE SITE_DIR
"""

import hashlib
import json
import sys
import uuid
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from spm.data.loader import result_club_name_key  # noqa: E402
from spm.report.history import season_census  # noqa: E402

CODE, SEASON, COMPETITION = "2526", "2025-26", "laliga"
RELEASE = "https://github.com/nlbair/openplay/releases/tag/data-v0.1.0"
REGISTRY = Path(__file__).resolve().parents[1] / "src/spm/report/templates/history_clubs.json"
# openplay spellings that the club registry's own aliases do not cover.
EXTRA_ALIASES = {"atletico": "212", "levante": "221"}


def club_lookup(registry: dict) -> dict:
    """Map normalised Spanish club names to registry clubs."""
    clubs = list(registry["clubs"].values())
    by_id = {str(c["id"]): c for c in clubs}
    names = {}
    for club in clubs:
        if club["country"] == "ESP":
            for alias in [club["name"], *club["aliases"]]:
                names[result_club_name_key(alias)] = club
    names.update({k: by_id[v] for k, v in EXTRA_ALIASES.items()})
    return names


def dataset(matches: pd.DataFrame, names: dict) -> dict:
    """Shape the match table like the pinned result datasets that season_census reads."""
    rows = []
    for m in matches.itertuples(index=False):
        if pd.isna(m.home_score) or pd.isna(m.away_score):
            raise ValueError(f"Missing score in openplay match {m.match_id}; not replacing it")
        sides = []
        for team in (m.home_team, m.away_team):
            club = names.get(result_club_name_key(team))
            if club is None:
                raise ValueError(f"Club not in the registry: {team}")
            sides.append(club["raw"])
        half = [int(m.home_ht_score), int(m.away_ht_score)] if pd.notna(m.home_ht_score) else None
        rows.append(
            {
                "date": m.date.strftime("%Y-%m-%d"),
                "home_raw": sides[0],
                "away_raw": sides[1],
                "score": [int(m.home_score), int(m.away_score)],
                "score_details": {
                    "ft": [int(m.home_score), int(m.away_score)],
                    "ht": half,
                    "et": None,
                    "p": None,
                },
                "round": "Matchday not in source",
                "source_record": f"openplay:{m.match_id}",
                "score_basis": "THIRD_PARTY_SCRAPED_MATCH_TABLE",
            }
        )
    return {"competition": COMPETITION, "season": SEASON, "matches": rows}


def build(cache: Path, site: Path) -> dict:
    table = cache / "matches.parquet"
    matches = pd.read_parquet(table)
    matches = matches[(matches.comp == "esp") & (matches.season == CODE)]
    if len(matches) != 380 or matches.match_id.duplicated().any():
        raise ValueError(f"Expected 380 distinct La Liga {SEASON} fixtures, got {len(matches)}")
    registry = json.loads(REGISTRY.read_text())
    clubs = registry["clubs"]
    data = dataset(matches, club_lookup(registry))
    rows, totals = season_census(data, clubs)
    digest = hashlib.sha256(table.read_bytes()).hexdigest()
    pid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"openplay-results:{SEASON}:{digest}"))
    meta = {
        "competition": COMPETITION,
        "season": SEASON,
        "matches": len(rows),
        "totals": totals,
        "file": f"results/{COMPETITION}-{SEASON}.json",
        "source": {
            "repo": "nlbair/openplay",
            "commit": "release data-v0.1.0",
            "path": "matches.parquet",
            "url": RELEASE,
            "retrieved_at_utc": str(matches.scraped_at.max()),
            "sha256": digest,
            "git_blob": "not applicable (release file)",
        },
        "provenance_id": pid,
    }
    path = site / "data/history-index.json"
    index = json.loads(path.read_text())
    index["seasons"] = [
        s for s in index["seasons"] if (s["competition"], s["season"]) != (COMPETITION, SEASON)
    ]
    index["seasons"].append(meta)
    index["seasons"].sort(key=lambda s: (s["competition"], s["season"]))
    have = {str(c["id"]) for c in index["clubs"]}
    index["clubs"] += [c for c in clubs.values() if str(c["id"]) not in have]
    index["window"] = "La Liga 2015/16–2025/26; Champions League 2015/16–2024/25"
    index["last_five"] = "last five seasons in the archive"
    path.write_text(json.dumps(index, ensure_ascii=False) + "\n")
    (site / meta["file"]).write_text(
        json.dumps({"matches": rows, "provenance_id": pid}, ensure_ascii=False) + "\n"
    )
    return meta


if __name__ == "__main__":
    result = build(Path(sys.argv[1]), Path(sys.argv[2]))
    print(result["season"], result["matches"], "fixtures,", len(result["totals"]), "clubs")
