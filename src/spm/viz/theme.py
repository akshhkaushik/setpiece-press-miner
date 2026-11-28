"""Shared plotting defaults and complete source footers."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from matplotlib.figure import Figure

    from spm.data.provenance import AnalysisRun

FONT = "DejaVu Sans"
INK = "#172E40"
BACKGROUND = "#FAFBFC"
ZONE_COLOURS = ("#56B4E9", "#E69F00", "#009E73", "#CC79A7", "#0072B2", "#D55E00", "#F0E442")


def analysis_figure(
    record: dict, title: str, *, plot_height: float = 6.5
) -> tuple["Figure", float, float]:
    """Allocate a legible footer containing every underlying match ID, not just a hash."""
    import json
    import textwrap

    import matplotlib.pyplot as plt

    from spm.config import RAW

    matches = json.loads(record["match_ids"])
    footer = [
        f"Source: {record['source']} | competition_id={record['competition_id']} | "
        f"season_id={record['season_id']} "
        f"| provenance_id={record['provenance_id']}"
    ]
    footer += textwrap.wrap(
        f"match_ids (n={len(matches)}): {json.dumps(matches)}",
        width=170,
        break_long_words=False,
        break_on_hyphens=False,
    )
    footer += [
        f"Data commit: {record['data_commit']} | retrieval UTC: {record['retrieved_at_utc']}",
        f"Code commit: {record['code_commit']} | dirty={bool(record['code_dirty'])} | local "
        f"research only",
    ]
    footer_height = 0.17 * len(footer) + 0.38
    header_height = 1.2
    height = plot_height + footer_height + header_height
    plt.rcParams.update(
        {
            "font.family": FONT,
            "font.size": 11,
            "text.color": INK,
            "axes.labelcolor": INK,
            "axes.titlecolor": INK,
        }
    )
    fig = plt.figure(figsize=(16, height), facecolor=BACKGROUND)
    fig.suptitle(title, x=0.04, y=1 - 0.12 / height, ha="left", fontsize=21, fontweight="bold")
    logo = RAW / "source_metadata/StatsBomb-logo.png"
    if logo.exists():
        brand = fig.add_axes((0.84, 1 - 0.65 / height, 0.13, 0.5 / height))
        brand.imshow(plt.imread(logo))
        brand.axis("off")
    fig.text(
        0.035,
        0.15 / height,
        "\n".join(footer),
        fontsize=7.6,
        family="DejaVu Sans Mono",
        va="bottom",
        linespacing=1.4,
    )
    bottom = (footer_height + 0.25) / height
    top = 1 - header_height / height
    return fig, bottom, top


def save_analysis_figure(
    fig: "Figure", run: "AnalysisRun", stem: str, record: dict, alt_text: str
) -> None:
    """Save native scientific graphics and an exact source/alt-text sidecar."""
    import hashlib
    import json

    import matplotlib.pyplot as plt

    from spm.config import FIGURE_DPI, ROOT

    folder = ROOT / "outputs" / run.stage
    folder.mkdir(exist_ok=True)
    hashes = {}
    for extension in ("png", "svg"):
        path = folder / f"{stem}.{extension}"
        fig.savefig(path, dpi=FIGURE_DPI, facecolor=BACKGROUND)
        hashes[extension] = hashlib.sha256(path.read_bytes()).hexdigest()
    plt.close(fig)
    (folder / f"{stem}.alt.txt").write_text(alt_text + "\n")
    (folder / f"{stem}.provenance.json").write_text(
        json.dumps(
            {
                **record,
                "alt_text": alt_text,
                "artifact_sha256": hashes,
                "interval": "90% observed-match block bootstrap; conditional on fitted definitions",
                "synthetic_observations": False,
            },
            indent=2,
        )
        + "\n"
    )


# Stage 5 uses the same accessible palette and locally embedded DejaVu font.
ACCENT = ZONE_COLOURS[4]
MUTED = "#526579"
BORDER = "#DCE4EC"
SURFACE = "#FFFFFF"
DASHBOARD_CSS_PATH = "report/templates/dashboard.css"


def dashboard_styles() -> str:
    """Return self-contained CSS with the same locally embedded regular/bold font."""
    import base64
    from pathlib import Path

    import matplotlib

    font_dir = Path(matplotlib.get_data_path()) / "fonts/ttf"
    css = (Path(__file__).resolve().parents[1] / DASHBOARD_CSS_PATH).read_text()
    return css.replace(
        "FONT_DATA", base64.b64encode((font_dir / "DejaVuSans.ttf").read_bytes()).decode()
    ).replace(
        "FONT_BOLD_DATA", base64.b64encode((font_dir / "DejaVuSans-Bold.ttf").read_bytes()).decode()
    )


def chart_html(svg: str, record: dict, caption: str) -> str:
    """Wrap a native scientific SVG with accessible alt text and full printed lineage."""
    import base64
    import html

    payload = base64.b64encode(svg.encode()).decode()
    match_ids = record["match_ids"]
    details = (
        f"Source: {record['source']} | competition_id={record['competition_id']} | "
        f"season_id={record['season_id']} | match_ids={match_ids} | "
        f"data_commit={record['data_commit']} | retrieved_UTC={record['retrieved_at_utc']} | "
        f"render_code_commit={record['code_commit']} | provenance_id={record['provenance_id']}"
    )
    return (
        f'<figure class="spm-chart"><img src="data:image/svg+xml;base64,{payload}" '
        f'alt="{html.escape(caption, quote=True)}"><figcaption>{html.escape(caption)}'
        f"<details><summary>StatsBomb source and complete match provenance</summary>"
        f"{html.escape(details)}</details></figcaption></figure>"
    )


def club_theme(team: int) -> dict:
    """Published digital club colours, with explicit kit-season and uncertainty sources."""
    import json
    from pathlib import Path

    palettes = json.loads(
        (Path(__file__).resolve().parents[1] / "report/templates/club_palettes.json").read_text()
    )
    return palettes[str(team)]


def club_accent(team: int) -> str:
    """Choose a chart colour with readable contrast; preserve kit swatches separately."""
    from matplotlib.colors import to_rgb

    for color in club_theme(team)["colors"]:
        rgb = to_rgb(color)
        linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
        luminance = sum(v * w for v, w in zip(linear, (0.2126, 0.7152, 0.0722), strict=True))
        if 1.05 / (luminance + 0.05) >= 3:
            return color
    return "#414750"  # Neutral ink for white/silver kits, never labelled a kit colour.


def club_cmap(team: int):
    """Sequential count/rate scale from white to the team's legible chart ink."""
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list("club", ["#FFFFFF", club_accent(team)])


def club_svg(svg: str, team: int) -> str:
    """Recolour chart marks without altering geometry, data, labels or source IDs."""
    import colorsys
    import re

    from matplotlib.colors import to_hex, to_rgb

    accent = club_accent(team)
    colors = club_theme(team)["colors"]
    second = next((c for c in colors if c != accent and c.upper() != "#FFFFFF"), "#747B84")
    if team == 220:
        second = "#747B84"

    def replace(match):
        color = match.group(0)
        if color.lower() == INK.lower():
            return color
        r, g, b = to_rgb(color)
        hue, light, saturation = colorsys.rgb_to_hls(r, g, b)
        if saturation > 0.12 and 0.48 <= hue <= 0.75:
            weight = min(1.0, max(0.06, (1 - light) / 0.65))
            return to_hex(tuple(1 - weight * (1 - c) for c in to_rgb(accent)))
        if saturation > 0.3 and color.lower() not in ("#a50044", "#004d98"):
            return second
        return color

    return re.sub(r"#[0-9a-fA-F]{6}\b", replace, svg)


def club_styles(team: int) -> str:
    """Apply kit identity to the local evidence dashboard using explicit CSS."""
    p = club_theme(team)
    a, b = p["colors"][:2]
    accent = club_accent(team)
    light = a.upper() == "#FFFFFF" or sum(int(a[i : i + 2], 16) for i in (1, 3, 5)) > 600
    ink = "#171B22" if light else "#FFFFFF"
    band = f"linear-gradient(90deg,{a} 0 75%,{b} 75% 100%)"
    if p["pattern"] == "hoops":
        band = f"repeating-linear-gradient(0deg,{a} 0 52px,{b} 52px 104px)"
    elif p["pattern"] == "stripes":
        band = f"repeating-linear-gradient(90deg,{a} 0 52px,{b} 52px 104px)"
    elif p["pattern"] == "sash":
        band = f"linear-gradient(135deg,{a} 0 43%,{b} 43% 57%,{a} 57%)"
    return f""".spm-hero{{background:{a};color:{ink};border-radius:0;border-bottom:12px solid {b};
position:relative;overflow:hidden}}
.spm-hero:after{{content:"";position:absolute;right:0;bottom:0;width:28%;height:100%;background:{band};opacity:.18;pointer-events:none}}
.spm-hero h1,.spm-hero p,.spm-hero .spm-eyebrow{{color:{ink}}}
.spm-hero>*{{position:relative;z-index:1}}
.spm-kpi,.spm-card{{border-radius:2px}}
.spm-kpi .value,.spm-card .big{{color:{accent}}}
.spm-meter span{{background:{accent}}}
.spm-card{{border-top:3px solid {accent}}}
a{{text-underline-offset:3px}}
"""
