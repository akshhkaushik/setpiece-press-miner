"""Per-club La Liga 2021/22-2025/26 set-piece, shot and defensive-action summaries.

Source: openplay (github.com/nlbair/openplay, release data-v0.1.0). Its LICENSE says the
events were collected from public match pages; the third party's terms are not verified.
These numbers come from a different provider and xG model than the StatsBomb 2015/16
data. They are not comparable with it. This feed has no pressure events, so nothing here
measures pressing.
"""

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

from spm.data.loader import result_club_name_key

RELEASE = "https://github.com/nlbair/openplay/releases/tag/data-v0.1.0"
SEASONS = ["2122", "2223", "2324", "2425", "2526"]
SET_PATTERNS = {
    "From Corner": "corner",
    "Direct Freekick": "free_kick",
    "Set Piece": "other_set_piece",
    "Throwin Set Piece": "throw_in",
}
DEFENSIVE = ["Tackle", "Interception", "BallRecovery", "Clearance", "BlockedPass"]


# openplay spellings that the club registry's own aliases do not cover.
EXTRA_ALIASES = {"atletico": 212, "levante": 221}
REGISTRY = Path(__file__).resolve().parents[1] / "src/spm/report/templates/history_clubs.json"


def site_ids() -> dict:
    """Map normalised Spanish club names to the site's club ids."""
    clubs = json.loads(REGISTRY.read_text())["clubs"].values()
    names = {}
    for club in clubs:
        if club["country"] == "ESP":
            for alias in [club["name"], *club["aliases"]]:
                names[result_club_name_key(alias)] = str(club["id"])
    names.update({k: str(v) for k, v in EXTRA_ALIASES.items()})
    return names


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def season_label(code: str) -> str:
    return f"20{code[:2]}-{code[2:]}"


def summarise(events: pd.DataFrame, matches: pd.DataFrame) -> dict:
    """Return one record per team. Missing values stay missing; nothing is imputed."""
    own_goal = events.q_OwnGoal.fillna(False).astype(bool)
    live = events.period.isin(["FirstHalf", "SecondHalf"])
    own_goals = events[events.is_goal & own_goal & live]
    shots = events[events.is_shot & live & ~own_goal]
    teams = {}
    for side in ("home", "away"):
        for _, row in matches.iterrows():
            teams.setdefault(int(row[f"{side}_team_id"]), str(row[f"{side}_team"]))
    out = {}
    for team_id, name in sorted(teams.items(), key=lambda kv: kv[1]):
        played = int(((matches.home_team_id == team_id) | (matches.away_team_id == team_id)).sum())
        own = shots[shots.team_id == team_id]
        against = shots[
            shots.match_id.isin(
                matches.loc[
                    (matches.home_team_id == team_id) | (matches.away_team_id == team_id),
                    "match_id",
                ]
            )
            & (shots.team_id != team_id)
        ]
        conceded_own = own_goals[
            own_goals.match_id.isin(
                matches.loc[
                    (matches.home_team_id == team_id) | (matches.away_team_id == team_id),
                    "match_id",
                ]
            )
            & (own_goals.team_id != team_id)
        ]
        record = {
            "name": name,
            "matches_with_events": played,
            "shots_for": int(len(own)),
            "goals_for": int(own.is_goal.sum()) + int(len(conceded_own)),
            "own_goals_received": int(len(conceded_own)),
            "xg_for": round(float(own.xg.sum()), 2),
            "shots_against": int(len(against)),
            "goals_against": int(against.is_goal.sum()) + int((own_goals.team_id == team_id).sum()),
            "xg_against": round(float(against.xg.sum()), 2),
            "shots_without_xg": int(own.xg.isna().sum()),
        }
        for pattern, key in SET_PATTERNS.items():
            sub = own[own.play_pattern == pattern]
            record[f"{key}_shots"] = int(len(sub))
            record[f"{key}_goals"] = int(sub.is_goal.sum())
            record[f"{key}_xg"] = round(float(sub.xg.sum()), 2)
        mine = events[events.team_id == team_id]
        record["corners_awarded"] = int((mine.type == "CornerAwarded").sum())
        defensive = mine[mine.type.isin(DEFENSIVE) & mine.x.notna()]
        record["defensive_actions"] = {
            kind: int((defensive.type == kind).sum()) for kind in DEFENSIVE
        }
        record["defensive_actions_by_third"] = {
            "own": int((defensive.x < 100 / 3).sum()),
            "middle": int(((defensive.x >= 100 / 3) & (defensive.x < 200 / 3)).sum()),
            "opposition": int((defensive.x >= 200 / 3).sum()),
        }
        out[str(team_id)] = record
    return out


def build(cache: Path, out: Path) -> None:
    matches_all = pd.read_parquet(cache / "matches.parquet")
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for code in SEASONS:
        path = cache / f"events_esp_{code}.parquet"
        events = pd.read_parquet(path)
        matches = matches_all[(matches_all.comp == "esp") & (matches_all.season == code)]
        payload = {
            "source": "openplay data-v0.1.0",
            "source_url": RELEASE,
            "input_sha256": sha256(path),
            "licence_note": (
                "Distributed by its author under a share-and-adapt-with-credit licence. "
                "The author states the events were collected from public match pages."
            ),
            "not_comparable_with": "StatsBomb 2015/16 figures (different provider and xG model)",
            "pressing": "Not available: this feed has no pressure events.",
            "season": season_label(code),
            "matches_in_events": int(events.match_id.nunique()),
            "matches_in_table": int(len(matches)),
            "teams": summarise(events, matches),
        }
        ids = site_ids()
        payload["site_club_ids"] = {}
        payload["unmapped_clubs"] = []
        for team_id, record in payload["teams"].items():
            site_id = ids.get(result_club_name_key(record["name"]))
            if site_id is None:
                payload["unmapped_clubs"].append(record["name"])
            else:
                payload["site_club_ids"][site_id] = team_id
        name = f"openplay-laliga-{season_label(code)}.json"
        (out / name).write_text(json.dumps(payload, indent=1, sort_keys=True))
        index.append(
            {
                "season": payload["season"],
                "file": "data/" + name,
                "matches_in_events": payload["matches_in_events"],
                "matches_in_table": payload["matches_in_table"],
            }
        )
    (out / "openplay-index.json").write_text(json.dumps(index, indent=1))


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
