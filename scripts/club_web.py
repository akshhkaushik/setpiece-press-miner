"""Publishable static research dashboard: derived graphics only, no raw-event redistribution."""

import base64
import hashlib
import json
import logging
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import matplotlib
from threadpoolctl import threadpool_limits

from spm import config
from spm.data.provenance import AnalysisRun
from spm.report.brief import (
    PresentationData,
    display_band,
    metric_tiles_html,
    overview_html,
    routine_card_html,
)
from spm.viz.press_plots import presentation_press
from spm.viz.setpiece_plots import presentation_defence
from spm.viz.theme import club_accent, club_theme

LOGGER = logging.getLogger(__name__)
TEMPLATES = config.ROOT / "src/spm/report/templates"
PRESS = [
    (
        "locations",
        "Where pressures occur",
        "Actual counts in fixed pitch bins; no smoothing or generated locations.",
    ),
    (
        "height",
        "Pressure height vs league",
        "Mean pressure x, compared with the other 19 clubs; 90% paired-match intervals. "
        "Not defensive-line height.",
    ),
    (
        "regains",
        "Distinct high regains",
        "Distinct source-owned live regain proxies. Stars identify a recorded shot within the "
        "same-possession 10s chain.",
    ),
    (
        "triggers",
        "Before a pressure burst",
        "Nearest recorded predecessor action; association, not a tactical trigger. Unknown "
        "predecessors stay in the denominator.",
    ),
    (
        "zones",
        "Regain rate by pressure zone",
        "Known-window regain rates. Unknown outcomes excluded and counted; several "
        "pressures can share one regain.",
    ),
    (
        "comparison",
        "Team vs competition",
        "Circle = selected club; triangle = other 19 clubs. "
        "90% paired-match intervals. Observational "
        "evidence.",
    ),
]


def public_svg(svg: str) -> str:
    """Keep analytical geometry; omit embedded per-event UUID cohorts from public metadata."""
    return re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)


def public_html(body: str) -> str:
    """Remove cohort UUID metadata in embedded SVGs; retain match-level source footers."""

    def clean(match):
        svg = public_svg(base64.b64decode(match.group(1)).decode())
        filename = "charts/delivery-" + hashlib.sha256(svg.encode()).hexdigest()[:24] + ".svg"
        (config.ROOT / "outputs/club_web" / filename).write_text(svg)
        return filename

    body = re.sub(r"data:image/svg\+xml;base64,([A-Za-z0-9+/=]+)", clean, body)
    return body.replace("<img src=", '<img loading="lazy" src=')


def table(headers, rows) -> str:
    """Accessible, escaped derived-summary table; no raw event rows."""
    import html

    header = "".join('<th scope="col">' + html.escape(str(c)) + "</th>" for c in headers)
    body = "".join(
        "<tr>" + "".join("<td>" + html.escape(str(c)) + "</td>" for c in row) + "</tr>"
        for row in rows
    )
    return (
        '<table class="stat-table"><thead><tr>'
        + header
        + "</tr></thead><tbody>"
        + body
        + "</tbody></table>"
    )


def main() -> None:
    """Build all 20 real club views into an allowlisted, dependency-free Vercel upload folder."""
    data = PresentationData()
    stage5 = json.loads((config.DERIVED / "stage5/presentation.json").read_text())
    if stage5["source_runs"] != {str(k): v["run_id"] for k, v in data.runs.items()}:
        raise ValueError("Analytical snapshot changed. Rebuild make report first.")
    inputs = [data.derived / f"stage{stage}/{name}.csv" for stage, name in data.TABLES.values()]
    inputs += [
        config.DERIVED / "stage5/presentation.json",
        TEMPLATES / "club_palettes.json",
        TEMPLATES / "club_web.html",
        TEMPLATES / "club_web.css",
        TEMPLATES / "club_web.js",
    ]
    if data.validation is not None:
        inputs += [
            config.DERIVED / f"stage6/{name}"
            for name in ("run.json", "cluster_stability.csv", "press_stability.csv")
        ]
    run = AnalysisRun(
        "club_web",
        {
            "publication": "NONCOMMERCIAL_DERIVED_RESEARCH",
            "raw_event_exports": False,
            "kit_season": "2015/16",
            "synthetic_observations": False,
        },
        inputs,
    )
    out = config.ROOT / "outputs/club_web"
    out.mkdir(parents=True, exist_ok=True)
    (out / "data").mkdir(exist_ok=True)
    (out / "charts").mkdir(exist_ok=True)
    (out / "briefs").mkdir(exist_ok=True)
    for source, dest in [
        ("club_web.html", "index.html"),
        ("club_web.css", "site.css"),
        ("club_web.js", "site.js"),
    ]:
        shutil.copy2(TEMPLATES / source, out / dest)
    fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
    for font in ["DejaVuSans.ttf", "DejaVuSans-Bold.ttf"]:
        shutil.copy2(fonts / font, out / font)
    shutil.copy2(fonts / "LICENSE_DEJAVU", out / "FONT-LICENSE.txt")
    shutil.copy2(config.RAW / "source_metadata/StatsBomb-logo.png", out / "statsbomb.png")
    (out / "vercel.json").write_text(json.dumps({"version": 2, "cleanUrls": True}) + "\n")
    index = []
    matplotlib.rcParams["svg.hashsalt"] = config.DATA_COMMIT
    catalog = [
        {"id": team, "name": name}
        for team, name in sorted(data.team_names.items(), key=lambda x: x[1])
    ]
    (out / "data/index.json").write_text(json.dumps(catalog, ensure_ascii=False) + "\n")
    with threadpool_limits(limits=1):
        for team, name in sorted(data.team_names.items(), key=lambda x: x[1]):
            brief = data.brief(team)
            record = run.record(run.scope("public_derived_dashboard", team_id=team))
            p = club_theme(team)
            p["accent"] = club_accent(team)
            c = p["colors"][0]
            p["hero_ink"] = (
                "#171B22" if sum(int(c[i : i + 2], 16) for i in (1, 3, 5)) > 600 else "#FFFFFF"
            )
            body = re.sub(
                r'<header class="spm-hero">.*?</header>',
                "",
                overview_html(data, brief, record),
                count=1,
                flags=re.S,
            )
            families = []
            counts = {}
            frame = data.tables["features"]
            own = frame.loc[frame.team_id.eq(team)]
            for kind in config.RESTART_TYPES:
                counts[kind] = {}
                part = own.loc[own.setpiece_type.eq(kind)]
                for method in ("kmeans", "hdbscan"):
                    cards = data.routine_cards(team, method=method, kind=kind)
                    counts[kind][method] = {
                        "total": len(part),
                        "rare": int(part[f"{method}_cluster"].lt(0).sum()),
                    }
                    families.extend(
                        {
                            "kind": kind,
                            "method": method,
                            "n": card["n"],
                            "html": public_html(routine_card_html(data, card, record)),
                        }
                        for card in cards
                    )
            press = []
            for view, title, caption in PRESS:
                path = f"charts/{team}-{view}.svg"
                (out / path).write_text(public_svg(presentation_press(data, team, view)))
                press.append({"file": path, "title": title, "caption": caption})
            defence = f"charts/{team}-defence.svg"
            (out / defence).write_text(public_svg(presentation_defence(data, team)))
            pressure = data.tables["pressures"].loc[data.tables["pressures"].team_id.eq(team)]
            matches = []
            for mid in sorted(
                data.scope_matches(team), key=lambda m: data.matches[m]["match_date"]
            ):
                pressure_part = pressure.loc[pressure.match_id.eq(mid)]
                known = pressure_part.regain_flag.notna()
                n = int(known.sum())
                matches.append(
                    {
                        "id": mid,
                        "label": data.match_label(mid),
                        "restarts": int(own.match_id.eq(mid).sum()),
                        "pressures": len(pressure_part),
                        "known": n,
                        "unknown": int((~known).sum()),
                        "rate": float(pressure_part.loc[known, "regain_flag"].astype(float).mean())
                        if n
                        else None,
                    }
                )
            defensive_rows = [
                [
                    c["kind"],
                    c["zone"].replace("_", " "),
                    display_band(c["shot"], True),
                    c["n"],
                    c["matches"],
                    c["confidence"],
                ]
                for c in data.defensive_cards(team)
            ]
            routes = (
                data.tables["routes"]
                .loc[data.tables["routes"].team_id.eq(team)]
                .sort_values("numerator", ascending=False)
                .head(8)
            )
            route_rows = [
                [
                    r.start_zone.replace("_", " "),
                    r.height,
                    display_band(r._asdict(), True),
                    int(r.n),
                    r.confidence,
                ]
                for r in routes.itertuples(index=False)
            ]
            quality = [
                ["Competition / season", "La Liga 2015/16"],
                ["Actual competition matches", 380],
                ["Club matches", len(matches)],
                ["Recorded team restarts", len(own)],
                ["Missing delivery endpoints", int(own.canonical_end_x.isna().sum())],
                [
                    "Pressures / unknown 5s outcomes",
                    f"{len(pressure)} / {brief['unknown_pressure_windows']}",
                ],
                ["Tracking / 360", "Unavailable for this season"],
                ["Synthetic analytical rows", 0],
                [
                    "Strongest allowed confidence",
                    "Conditional Medium; split-half guards applied; no High",
                ],
            ]
            pdf = f"briefs/{team}.pdf"
            pdf_source = config.ROOT / f"outputs/stage5/brief_{team}_season.pdf"
            source_entry = next(
                b for b in stage5["briefs"] if b["team_id"] == team and b["match_id"] is None
            )
            if (
                hashlib.sha256(pdf_source.read_bytes()).hexdigest()
                != source_entry["files_sha256"][pdf_source.name]
            ):
                raise ValueError("A4 source checksum mismatch")
            shutil.copy2(pdf_source, out / pdf)
            obj = {
                "id": team,
                "name": name,
                "palette": p,
                "overview": public_html(body),
                "metrics_html": metric_tiles_html(brief),
                "families": families,
                "family_counts": counts,
                "restart_types": list(config.RESTART_TYPES),
                "press": press,
                "defence": defence,
                "defence_table": table(
                    ["Restart", "Destination", "Shot rate [90% CI]", "n", "Matches", "Confidence"],
                    defensive_rows,
                ),
                "routes_table": table(
                    [
                        "Start zone",
                        "Pass height",
                        "Progressive completion [90% CI]",
                        "n",
                        "Confidence",
                    ],
                    route_rows,
                ),
                "quality_table": table(["Coverage / availability", "Recorded value"], quality),
                "matches": matches,
                "provenance": record,
                "analytical_commit": stage5["analytical_code_commit"],
                "brief_render_commit": stage5["render_identity"]["code_commit"],
                "pdf": pdf,
                "unknown_pressures": brief["unknown_pressure_windows"],
                "pressure_count": len(pressure),
                "synthetic_analytical_rows": 0,
            }
            (out / f"data/{team}.json").write_text(
                json.dumps(obj, ensure_ascii=False, allow_nan=False) + "\n"
            )
            index.append({"id": team, "name": name})
            LOGGER.info("Built public derived views: %s (%s families)", name, len(families))
    (out / "data/index.json").write_text(json.dumps(index, ensure_ascii=False) + "\n")
    fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
    shutil.copy2(fonts / "LICENSE_DEJAVU", out / "FONT-LICENSE.txt")
    manifest = {
        str(p.relative_to(out)): {
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "bytes": p.stat().st_size,
        }
        for p in sorted(out.rglob("*"))
        if p.is_file() and ".vercel" not in p.parts
    }
    path = run.output / "public_assets.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    run.artifacts["public_assets"] = {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    run.complete(
        checks={
            "clubs": 20,
            "real_competition_matches": 380,
            "raw_event_exports": False,
            "synthetic_analytical_rows": 0,
            "files": len(manifest),
        }
    )
    LOGGER.info(
        "Public dashboard ready: %s files, %.1f MB",
        len(manifest),
        sum(x["bytes"] for x in manifest.values()) / 1e6,
    )


def refresh_shell() -> None:
    """Update only HTML/CSS/JS, verifying and retaining the original analytical lineage."""
    import subprocess

    out = config.ROOT / "outputs/club_web"
    previous = json.loads((config.DERIVED / "club_web/run.json").read_text())
    if previous["status"] != "COMPLETE":
        raise ValueError("A complete public research build is required")
    assets = config.DERIVED / "club_web/public_assets.json"
    expected = previous["artifacts"]["public_assets"]["sha256"]
    if hashlib.sha256(assets.read_bytes()).hexdigest() != expected:
        raise ValueError("Previous asset manifest changed")
    for filename, info in json.loads(assets.read_text()).items():
        if filename in {"index.html", "site.css", "site.js"}:
            continue
        if hashlib.sha256((out / filename).read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("Previously rendered analytical asset changed: " + filename)
    catalog = json.loads((out / "data/index.json").read_text())
    if len(catalog) != 20:
        raise ValueError("Incomplete club build")
    original = json.loads((out / f"data/{catalog[0]['id']}.json").read_text())
    commit = original["provenance"]["code_commit"]
    changed = subprocess.check_output(
        ["git", "diff", "--name-only", commit, "HEAD"], cwd=config.ROOT, text=True
    ).splitlines()
    allowed = {"scripts/club_web.py", "tests/test_real_club_web.py", "README.md"}
    allowed |= {f"src/spm/report/templates/club_web.{ext}" for ext in ("css", "js", "html")}
    if any(path not in allowed and not path.startswith("docs/") for path in changed):
        raise ValueError("Analytical or palette code changed: run the complete public build")
    run = AnalysisRun(
        "club_web_shell",
        {
            "inherited_figure_run": previous["run_id"],
            "original_figure_commit": commit,
            "analytical_values_refit": False,
            "raw_event_exports": False,
        },
        [assets, *(TEMPLATES / f"club_web.{ext}" for ext in ("html", "css", "js"))],
    )
    for ext, filename in (("html", "index.html"), ("css", "site.css"), ("js", "site.js")):
        shutil.copy2(TEMPLATES / f"club_web.{ext}", out / filename)
    fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
    shutil.copy2(fonts / "LICENSE_DEJAVU", out / "FONT-LICENSE.txt")
    manifest = {
        str(p.relative_to(out)): {
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "bytes": p.stat().st_size,
        }
        for p in sorted(out.rglob("*"))
        if p.is_file() and ".vercel" not in p.parts
    }
    path = run.output / "public_assets.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    run.artifacts["public_assets"] = {
        "path": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    run.complete(
        checks={
            "original_analytical_assets_verified": True,
            "clubs": 20,
            "shell_only": True,
            "raw_event_exports": False,
        }
    )
    LOGGER.info("Refreshed shell; original charts and data retain commit %s", commit)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if "--shell-only" in sys.argv:
        refresh_shell()
    else:
        main()
