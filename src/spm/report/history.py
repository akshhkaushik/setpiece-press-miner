"""Descriptive result censuses. No event estimates or invented player/goal records."""

from spm.data.loader import result_club_identity


def season_census(dataset: dict, clubs: dict) -> tuple[list[dict], dict]:
    """Resolve declared club identities and count source-reported match results."""
    matches, totals = [], {}
    for row in sorted(dataset["matches"], key=lambda r: (r["date"], r["source_record"])):
        sides = [
            clubs[result_club_identity(row[side], dataset["competition"])["key"]]["id"]
            for side in ("home_raw", "away_raw")
        ]
        if row["score"] is None:
            raise ValueError("A reported result is missing; do not replace with zero")
        match = {
            "date": row["date"],
            "home": str(sides[0]),
            "away": str(sides[1]),
            "score": row["score"],
            "detail": row["score_details"],
            "round": row["round"],
            "ref": row["source_record"],
            "basis": row["score_basis"],
        }
        matches.append(match)
        for i, club in enumerate(sides):
            club = str(club)
            own, against = row["score"][i], row["score"][1 - i]
            result = "W" if own > against else "L" if own < against else "D"
            if club not in totals:
                totals[club] = {
                    "played": 0,
                    "W": 0,
                    "D": 0,
                    "L": 0,
                    "gf": 0,
                    "ga": 0,
                    "clean_sheets": 0,
                    "failed_to_score": 0,
                    "first": {"played": 0, "W": 0, "D": 0, "L": 0, "gf": 0, "ga": 0},
                    "second": {"played": 0, "W": 0, "D": 0, "L": 0, "gf": 0, "ga": 0},
                    "form": [],
                }
            total = totals[club]
            for bucket in (total, total["first" if i == 0 else "second"]):
                bucket["played"] += 1
                bucket[result] += 1
                bucket["gf"] += own
                bucket["ga"] += against
            total["clean_sheets"] += int(against == 0)
            total["failed_to_score"] += int(own == 0)
            total["form"].append(result)
    for total in totals.values():
        total["form"] = total["form"][-5:]
        total["gd"] = total["gf"] - total["ga"]
        total["points"] = (
            3 * total["W"] + total["D"] if dataset["competition"] == "laliga" else None
        )
    return matches, totals


def source_reconciliation(datasets: list[dict], raw_root, manifest: dict) -> list[dict]:
    """Log the actual upstream replacements for incomplete 2024/25 JSON exports."""
    import json

    audit = []
    for source in manifest["files"]:
        if source["selected_for_analysis"] or not source["path"].endswith(".json"):
            continue
        competition = "laliga" if source["path"].endswith("es.1.json") else "ucl"
        selected = next(
            d for d in datasets if d["competition"] == competition and d["season"] == "2024-25"
        )

        def identity(date, first, second, competition=competition):
            return (
                date,
                result_club_identity(first, competition)["key"],
                result_club_identity(second, competition)["key"],
            )

        lookup = {identity(m["date"], m["home_raw"], m["away_raw"]): m for m in selected["matches"]}
        for i, row in enumerate(
            json.loads((raw_root / source["cache_path"]).read_bytes())["matches"]
        ):
            replacement = lookup[identity(row["date"], row["team1"], row["team2"])]
            old = row.get("score", {})
            if old.get("ft") is None or (old.get("p") and old["p"][0] == old["p"][1]):
                audit.append(
                    {
                        "competition": competition,
                        "season": "2024-25",
                        "date": row["date"],
                        "first": row["team1"],
                        "second": row["team2"],
                        "export_score": old,
                        "upstream_reported_score": replacement["score"],
                        "upstream_penalties": replacement["score_details"]["p"],
                        "export_url": source["url"],
                        "export_record": f"/matches/{i}",
                        "selected_url": selected["source"]["url"],
                        "selected_record": replacement["source_record"],
                        "action": "USE_ENTIRE_COMPLETE_UPSTREAM_SEASON_NO_MANUAL_SCORE_FILL",
                    }
                )
    return audit


def player_census(data, team: int) -> dict:
    """Observed 2015/16 event counts by recorded actor; no inferred current squad."""
    result = {}
    for title, frame, actor in (
        ("pressures", data.tables["pressures"], "player"),
        ("restarts", data.tables["features"], "taker"),
    ):
        own = frame.loc[frame.team_id.eq(team)]
        rows = []
        for name, part in own.loc[own[actor].notna()].groupby(actor):
            rows.append(
                {"name": str(name), "events": len(part), "matches": int(part.match_id.nunique())}
            )
        result[title] = {
            "players": sorted(rows, key=lambda r: (-r["events"], r["name"])),
            "unknown_actor_events": int(own[actor].isna().sum()),
            "total_events": len(own),
        }
    return result
