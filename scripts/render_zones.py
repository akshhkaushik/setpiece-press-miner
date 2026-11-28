"""Render the Stage 2 draft zone diagram with complete geometry provenance."""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from spm.config import (  # noqa: E402
    COMPETITION_ID,
    DATA_COMMIT,
    DERIVED,
    FIGURE_DPI,
    RAW,
    RAW_BASE,
    ROOT,
    SEASON_ID,
    ZONE_REGIONS,
    ZONE_SCHEMA,
)
from spm.data.provenance import code_identity, record_provenance  # noqa: E402
from spm.viz.pitch import draw_pitch  # noqa: E402
from spm.viz.theme import BACKGROUND, FONT, INK, ZONE_COLOURS  # noqa: E402


def main() -> None:
    """Write PNG/SVG, accessible description, and a provenance sidecar."""
    output = ROOT / "outputs"
    output.mkdir(exist_ok=True)
    manifest = json.loads((RAW / "manifest.json").read_text())
    spec = RAW / "source_metadata/specifications/Open Data Events v4.0.0.pdf"
    identity = code_identity()
    pid = record_provenance(
        DERIVED / "provenance.sqlite",
        artifact="draft_zone_geometry",
        competition_id=COMPETITION_ID,
        season_id=SEASON_ID,
        match_ids=[],
        retrieved_at_utc=manifest["retrieved_at_utc"],
        source_url=f"{RAW_BASE}/doc/Open%20Data%20Events%20v4.0.0.pdf",
        input_sha256=hashlib.sha256(spec.read_bytes()).hexdigest(),
        identity=identity,
    )
    plt.rcParams.update({"font.family": FONT, "text.color": INK, "font.size": 13})
    fig = plt.figure(figsize=(16, 11), facecolor=BACKGROUND)
    fig.text(0.055, 0.945, "SET-PIECE ZONES", size=26, weight="bold")
    fig.text(0.055, 0.91, "Draft v1 · geometry for review · no match statistics", size=14)
    ax = fig.add_axes((0.04, 0.16, 0.47, 0.69))
    draw_pitch(ax)
    ax.set_xlim(78, 123)
    ax.set_ylim(82, -5)
    for number, ((name, (x0, x1, y0, y1)), colour) in enumerate(
        zip(ZONE_REGIONS, ZONE_COLOURS, strict=True), 1
    ):
        ax.add_patch(
            Rectangle(
                (x0, y0),
                x1 - x0,
                y1 - y0,
                facecolor=colour,
                alpha=0.48,
                edgecolor=INK,
                lw=0.7,
                zorder=1,
            )
        )
        ax.text(
            (x0 + x1) / 2,
            (y0 + y1) / 2,
            str(number),
            ha="center",
            va="center",
            weight="bold",
            size=13,
            zorder=5,
            bbox={"facecolor": "white", "edgecolor": INK, "boxstyle": "circle,pad=0.25"},
        )
        legend_y = 0.81 - (number - 1) * 0.078
        fig.text(
            0.55,
            legend_y,
            f"{number:02d}  {name.replace('_', ' ').title()}",
            size=16,
            weight="bold",
        )
        detail = f"x [{x0:g}, {x1:g})   y [{y0:g}, {y1:g})"
        if name == "six_yard_box":
            detail += "  · central core"
        if name == "back_zone":
            detail += "  · far-side deep strip"
        fig.text(0.588, legend_y - 0.027, detail, size=12)
    ax.annotate("Attack →", xy=(118, -3), xytext=(87, -3), size=13, weight="bold")
    ax.plot(120, 0, marker="o", color=INK, ms=6, zorder=6)
    fig.text(
        0.55,
        0.22,
        "Near / far refer to a top-side corner. Bottom-side\n"
        "corners are mirrored across y = 40 for comparison.\n"
        "Pitch edge 120 is included. Uncoloured areas are\n"
        "other attacking space. These are analysis regions,\n"
        "not universal tactical definitions.",
        size=12,
        linespacing=1.5,
        va="top",
    )
    footer = (
        f"Source: StatsBomb Open Data · competition_id={COMPETITION_ID} · season_id={SEASON_ID} · "
        "match_ids=[] (geometry only; no sample / interval)\n"
        f"Data commit: {DATA_COMMIT} · retrieved UTC: {manifest['retrieved_at_utc']}\n"
        f"Code commit: {identity['code_commit']} · dirty={identity['code_dirty']} · "
        f"provenance_id={pid}"
    )
    fig.text(0.055, 0.05, footer, size=8.2, linespacing=1.6)
    for extension in ("png", "svg"):
        fig.savefig(output / f"stage2_zones.{extension}", dpi=FIGURE_DPI, facecolor=BACKGROUND)
    plt.close(fig)
    description = (
        "Draft attacking-end zone map, attack left to right. "
        + "; ".join(
            f"{number}: {name.replace('_', ' ')} bounds {bounds}"
            for number, (name, bounds) in enumerate(ZONE_REGIONS, 1)
        )
        + ". Numbers identify zones independently of colour. "
        "Near/far are relative to the top take side."
    )
    (output / "stage2_zones.alt.txt").write_text(description + "\n")
    (output / "stage2_zones.provenance.json").write_text(
        json.dumps(
            {
                "provenance_id": pid,
                "zone_schema": ZONE_SCHEMA,
                "match_ids": [],
                "competition_id": COMPETITION_ID,
                "season_id": SEASON_ID,
                "data_commit": DATA_COMMIT,
                "retrieved_at_utc": manifest["retrieved_at_utc"],
                **identity,
                "kind": "GEOMETRY_NOT_EMPIRICAL_PATTERN",
                "zone_regions": ZONE_REGIONS,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"Rendered draft zones; provenance_id={pid}")


if __name__ == "__main__":
    main()
