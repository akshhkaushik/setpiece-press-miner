"""Observed delivery examples, defensive targets and comparable league families."""

import math

import matplotlib

matplotlib.use("Agg")
import numpy as np
import pandas as pd

from spm.config import FOCUS_TEAM_ID
from spm.data.provenance import AnalysisRun
from spm.viz.pitch import draw_pitch
from spm.viz.theme import INK, ZONE_COLOURS, analysis_figure, save_analysis_figure


def _interval(row: pd.Series, *, percent: bool = False) -> str:
    multiplier = 100 if percent else 1
    if not math.isfinite(float(row.estimate)):
        return "NA (missing evidence)"
    estimate = (
        f"{float(row.estimate) * multiplier:.1f}" if percent else f"{float(row.estimate):.3f}"
    )
    if not math.isfinite(float(row.ci_low)):
        return estimate + ("%" if percent else "") + " [CI unavailable; Low]"
    low = f"{float(row.ci_low) * multiplier:.1f}" if percent else f"{float(row.ci_low):.3f}"
    high = f"{float(row.ci_high) * multiplier:.1f}" if percent else f"{float(row.ci_high):.3f}"
    return f"{estimate}{'%' if percent else ''} [{low}, {high}] · {row.confidence}"


def _error_point(ax, row: pd.Series, y: float, *, baseline: bool = False) -> None:
    value = float(row.baseline if baseline else row.estimate)
    low = float(row.baseline_low if baseline else row.ci_low)
    high = float(row.baseline_high if baseline else row.ci_high)
    if not math.isfinite(value):
        return
    marker, colour = ("^", ZONE_COLOURS[1]) if baseline else ("o", ZONE_COLOURS[4])
    ax.plot(value, y, marker=marker, color=colour, ms=7)
    if math.isfinite(low) and math.isfinite(high):
        ax.plot([low, high], [y, y], color=colour, lw=2)


def routine_examples(run: AnalysisRun, data: pd.DataFrame, stats: pd.DataFrame) -> None:
    """Highlight real source events; never draw a centroid as if it were observed."""
    examples = pd.read_csv(run.output / "actual_examples.csv")
    focus = stats.loc[
        (stats.team_id == FOCUS_TEAM_ID) & stats.method.eq("kmeans") & stats.cluster.ge(0)
    ]
    shares = focus.loc[focus.metric.eq("frequency_share")].copy()
    shares["priority"] = shares.setpiece_type.map(
        {"Corner": 0, "Free Kick": 1, "Goal Kick": 2, "Throw-in": 3}
    )
    selected = shares.sort_values(["priority", "n_deliveries"], ascending=[True, False]).head(3)
    pid = run.scope("routine_plot", team_id=FOCUS_TEAM_ID)
    record = run.record(pid)
    fig, bottom, top = analysis_figure(
        record, "Real delivery examples · Barcelona 2015/16", plot_height=7
    )
    grid = fig.add_gridspec(
        2,
        3,
        left=0.04,
        right=0.97,
        bottom=bottom,
        top=top,
        height_ratios=[3, 2],
        hspace=0.12,
        wspace=0.18,
    )
    for position, share in enumerate(selected.itertuples()):
        ax = fig.add_subplot(grid[0, position])
        detail = fig.add_subplot(grid[1, position])
        detail.axis("off")
        part = data.loc[
            (data.team_id == FOCUS_TEAM_ID)
            & data.setpiece_type.eq(share.setpiece_type)
            & data.kmeans_cluster.eq(share.cluster)
        ]
        actual = (
            examples.loc[
                (examples.team_id == FOCUS_TEAM_ID)
                & examples.setpiece_type.eq(share.setpiece_type)
                & examples.kmeans_cluster.eq(share.cluster)
            ]
            .iloc[0]
            .actual_example_event_id
        )
        representative = part.loc[part.restart_event_id.eq(actual)].iloc[0]
        draw_pitch(ax)
        for row in part.itertuples():
            ax.plot(
                [row.canonical_start_x, row.canonical_end_x],
                [row.canonical_start_y, row.canonical_end_y],
                color=ZONE_COLOURS[position],
                alpha=0.15,
                lw=1,
            )
        ax.annotate(
            "",
            xy=(representative.canonical_end_x, representative.canonical_end_y),
            xytext=(representative.canonical_start_x, representative.canonical_start_y),
            arrowprops={"arrowstyle": "->", "color": INK, "lw": 2.8},
        )
        ax.set_title(
            f"{share.setpiece_type} K{int(share.cluster):02d}\nn={share.n_deliveries} · "
            f"{share.n_cluster_matches} "
            f"matches · {share.confidence}",
            fontsize=13,
        )
        ax.text(
            0.02, -0.07, "Attack → · corners mirrored to top", transform=ax.transAxes, fontsize=9
        )
        metrics = focus.loc[
            focus.setpiece_type.eq(share.setpiece_type) & focus.cluster.eq(share.cluster)
        ].set_index("metric")
        text = [
            "Delivery-family hypothesis",
            f"Share: {_interval(metrics.loc['frequency_share'], percent=True)}",
            f"Shot rate: {_interval(metrics.loc['shot_rate'], percent=True)}",
            f"xG / restart: {_interval(metrics.loc['xg_per_restart'])}",
            f"Goal rate: {_interval(metrics.loc['goal_rate'], percent=True)}",
            f"Method ARI: {share.adjusted_rand_all:.2f}",
            "Actual highlighted event:",
            str(actual),
            "90% match-bootstrap intervals.",
            "No unseen off-ball routine inferred.",
        ]
        detail.text(0, 0.98, "\n".join(text), fontsize=10.5, va="top", linespacing=1.5)
    save_analysis_figure(
        fig,
        run,
        "routine_examples",
        record,
        "Three observed Barcelona delivery-family hypotheses, "
        "selected by frequency rather than outcomes. "
        "Every pale line is an actual delivery; each dark arrow is a "
        "real source event, with ID shown. "
        "Sample sizes, method agreement and 90% conditional match-bootstrap intervals are printed.",
    )


def defensive_targets(run: AnalysisRun, data: pd.DataFrame, defence: pd.DataFrame) -> None:
    """Plot observed conceded corner destinations and uncertain shot rates."""
    opponent_mask = np.array(
        [
            run.opponents[(int(mid), int(team))] == FOCUS_TEAM_ID
            for mid, team in zip(data.match_id, data.team_id, strict=True)
        ]
    )
    part = data.loc[opponent_mask & data.setpiece_type.eq("Corner")]
    rates = defence.loc[
        (defence.team_id == FOCUS_TEAM_ID)
        & defence.setpiece_type.eq("Corner")
        & defence.metric.eq("shot_rate_against")
    ].sort_values("deliveries", ascending=False)
    record = run.record(run.scope("defence_plot", team_id=FOCUS_TEAM_ID))
    fig, bottom, top = analysis_figure(
        record, "Conceded corners · observed targets, not marking style", plot_height=6.8
    )
    grid = fig.add_gridspec(1, 2, left=0.04, right=0.88, bottom=bottom + 0.08, top=top, wspace=0.55)
    ax, bar = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1])
    draw_pitch(ax)
    for mask, marker, colour, label in (
        (
            part.outcome_eligible & part.shot_flag.eq(False),
            "o",
            ZONE_COLOURS[4],
            "Observed no-shot chain",
        ),
        (
            part.outcome_eligible & part.shot_flag.eq(True),
            "^",
            ZONE_COLOURS[5],
            "Observed shot chain",
        ),
        (~part.outcome_eligible, "+", "#666666", "Incomplete outcome"),
    ):
        points = part.loc[mask]
        ax.scatter(
            points.canonical_end_x,
            points.canonical_end_y,
            marker=marker,
            color=colour,
            alpha=0.6,
            s=30,
            label=label,
        )
    ax.legend(loc="lower left", fontsize=9, frameon=False)
    ax.set_title(
        f"Opponents attack → · n={len(part)} corners / 38 matches"
        f"\nMissing endpoints: {int(part.canonical_end_x.isna().sum())}",
        fontsize=13,
    )
    for y, (_, row) in enumerate(rates.iterrows()):
        _error_point(bar, row, y)
        bar.text(
            1.03,
            y,
            f"n={int(row.n)} · {row.confidence}",
            transform=bar.get_yaxis_transform(),
            va="center",
            fontsize=9,
        )
    bar.set_yticks(range(len(rates)), [zone.replace("_", " ") for zone in rates.target_zone])
    bar.invert_yaxis()
    bar.set_xlim(-0.03, 1.03)
    bar.set_xlabel("Shot rate · 90% match-bootstrap interval")
    bar.set_title("By recorded destination zone", fontsize=13)
    bar.grid(axis="x", alpha=0.2)
    fig.text(
        0.05,
        bottom - 0.005,
        "True first-contact wins and zonal/man marking: not "
        "determinable. Recorded action-actor proxies are exported "
        "separately.",
        fontsize=11,
    )
    save_analysis_figure(
        fig,
        run,
        "defensive_targets",
        record,
        "Conceded Barcelona corner destinations. Circles show "
        "complete no-shot chains, triangles shot chains, "
        "and plus signs incomplete outcomes. Right panel shows "
        "destination-zone shot rates with sample sizes, "
        "90% match-bootstrap intervals and Low/Medium evidence "
        "labels. No physical contact win or marking style is "
        "asserted.",
    )


def league_comparison(run: AnalysisRun, comparisons: pd.DataFrame) -> None:
    """Use a shared codebook and leave-team-out baseline with paired uncertainty."""
    part = comparisons.loc[comparisons.team_id.eq(FOCUS_TEAM_ID)]
    outcomes = part.loc[part.metric.eq("xg_per_restart")].sort_values("setpiece_type")
    mix = part.loc[
        part.metric.eq("reference_frequency_share") & part.setpiece_type.eq("Corner")
    ].sort_values("reference_cluster")
    record = run.record(run.scope("league_plot"))
    fig, bottom, top = analysis_figure(
        record, "Barcelona versus other teams · uncertainty retained", plot_height=6.5
    )
    grid = fig.add_gridspec(1, 2, left=0.10, right=0.96, bottom=bottom + 0.08, top=top, wspace=0.3)
    left, right = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1])
    for y, (_, row) in enumerate(outcomes.iterrows()):
        _error_point(left, row, y - 0.10)
        _error_point(left, row, y + 0.10, baseline=True)
        left.text(
            0.98,
            y,
            f"n={int(row.n)} vs {int(row.baseline_n)} · {row.confidence}",
            transform=left.get_yaxis_transform(),
            ha="right",
            va="center",
            fontsize=9,
        )
    left.set_yticks(range(len(outcomes)), outcomes.setpiece_type)
    left.invert_yaxis()
    left.set_xlabel("Source xG per complete restart chain")
    left.set_title("Outcome comparison · all restart types")
    for y, (_, row) in enumerate(mix.iterrows()):
        _error_point(right, row, y - 0.10)
        _error_point(right, row, y + 0.10, baseline=True)
    right.set_yticks(
        range(len(mix)),
        [
            "Missing/unclassified" if str(value) == "-1" else f"Reference family {value}"
            for value in mix.reference_cluster
        ],
    )
    right.invert_yaxis()
    right.set_xlabel("Corner delivery share")
    right.set_title("Comparable league reference families")
    for ax in (left, right):
        ax.set_xlim(left=0)
        ax.grid(axis="x", alpha=0.2)
        ax.plot([], [], "o", color=ZONE_COLOURS[4], label="Barcelona")
        ax.plot([], [], "^", color=ZONE_COLOURS[1], label="Other 19 teams")
        ax.legend(loc="best", fontsize=9)
    fig.text(
        0.05,
        bottom - 0.005,
        "90% paired match-bootstrap intervals. Exploratory "
        "differences need interval exclusion plus the declared "
        "multiplicity/sample guard.",
        fontsize=11,
    )
    save_analysis_figure(
        fig,
        run,
        "league_comparison",
        record,
        "Barcelona versus the remaining 19 La Liga teams. Circles are"
        " Barcelona, triangles the comparison teams. "
        "Left: xG per complete restart chain with event counts and "
        "match-bootstrap intervals. Right: corner shares "
        "from a common competition reference codebook, avoiding "
        "comparison of unrelated team-local cluster numbers.",
    )


def render_stage3(run: AnalysisRun) -> None:
    """Render exactly three review figures from the saved real-data tables."""
    data = pd.read_csv(run.output / "features_and_assignments.csv", low_memory=False)
    stats = pd.read_csv(run.output / "routine_statistics.csv")
    routine_examples(run, data, stats)
    defensive_targets(run, data, pd.read_csv(run.output / "defensive_outcomes.csv"))
    league_comparison(run, pd.read_csv(run.output / "league_comparisons.csv"))


def presentation_routine(data, card: dict, *, compact: bool = True) -> str:
    """Native SVG of actual family deliveries, observed target bins and frequency bar."""
    import io
    import json

    import matplotlib.pyplot as plt

    from spm.report.brief import display_band

    share = card["share"]
    fig, ax = plt.subplots(figsize=(5, 3.7))
    fig.patch.set_facecolor("white")
    part = data.tables["features"].loc[
        data.tables["features"].restart_event_id.isin(card["event_ids"])
    ]
    valid = part.loc[part.canonical_end_x.notna() & part.canonical_end_y.notna()]
    if len(valid):
        hist, xs, ys = np.histogram2d(
            valid.canonical_end_x, valid.canonical_end_y, bins=(12, 8), range=((0, 120), (0, 80))
        )
        ax.pcolormesh(xs, ys, hist.T, cmap="Blues", alpha=0.55, shading="flat", zorder=0)
    draw_pitch(ax)
    opacity = max(0.08, min(0.65, float(card["share"]["estimate"])))
    for row in valid.itertuples():
        ax.annotate(
            "",
            xy=(row.canonical_end_x, row.canonical_end_y),
            xytext=(row.canonical_start_x, row.canonical_start_y),
            arrowprops={"arrowstyle": "->", "color": INK, "alpha": opacity, "lw": 1},
        )
    ax.text(
        0.02,
        -0.08,
        "Attack →" + (" · corners mirrored to top" if card["kind"] == "Corner" else ""),
        transform=ax.transAxes,
        fontsize=10,
    )
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.1)
    buffer = io.StringIO()
    fig.savefig(
        buffer,
        format="svg",
        metadata={
            "Date": None,
            "Description": f"Actual deliveries: {json.dumps(card['event_ids'])}. Share "
            f"{display_band(share, True)}. No synthetic trajectories.",
        },
    )
    plt.close(fig)
    from spm.viz.theme import club_svg

    return club_svg(buffer.getvalue(), int(part.team_id.iloc[0]))


def presentation_defence(data, team: int, *, kind="Corner") -> str:
    """Observed conceded endpoints, with a fixed zone's known shot rate as colour."""
    import io

    import matplotlib.pyplot as plt

    frame = data.tables["features"]
    frame = frame.loc[frame.defending_team_id.eq(team) & frame.setpiece_type.eq(kind)]
    rates = data.tables["defence"]
    rates = rates.loc[
        rates.team_id.eq(team) & rates.setpiece_type.eq(kind) & rates.metric.eq("shot_rate_against")
    ].set_index("target_zone")
    fig, ax = plt.subplots(figsize=(8, 4.2))
    draw_pitch(ax)
    valid = frame.loc[frame.canonical_end_x.notna() & frame.canonical_end_y.notna()]
    for row in valid.itertuples():
        rate = (
            rates.loc[row.target_zone, "estimate"] if row.target_zone in rates.index else math.nan
        )
        colour = plt.cm.Blues(float(rate)) if math.isfinite(rate) else "#A8A8A8"
        ax.scatter(
            row.canonical_end_x,
            row.canonical_end_y,
            c=[colour],
            s=25,
            edgecolor=INK,
            linewidth=0.5,
            zorder=5,
            marker="^" if pd.notna(row.shot_flag) and bool(row.shot_flag) else "o",
        )
    ax.text(
        0.5,
        -0.08,
        f"Opponent attacks → · {len(valid)} recorded destinations; "
        f"{len(frame) - len(valid)} missing",
        transform=ax.transAxes,
        ha="center",
        fontsize=10,
    )
    ax.set_title(
        "Conceded " + kind.lower() + " destinations", loc="left", fontsize=14, fontweight="bold"
    )
    fig.subplots_adjust(left=0.02, right=0.98, top=0.88, bottom=0.13)
    buffer = io.StringIO()
    fig.savefig(buffer, format="svg", metadata={"Date": None})
    plt.close(fig)
    from spm.viz.theme import club_svg

    return club_svg(buffer.getvalue(), team)


def routine_pitch_png(data, card: dict) -> bytes:
    """A print-size pitch thumbnail using actual observed delivery endpoints only."""
    import io

    import matplotlib.pyplot as plt

    from spm.viz.theme import club_cmap

    part = data.tables["features"].loc[
        data.tables["features"].restart_event_id.isin(card["event_ids"])
    ]
    fig, ax = plt.subplots(figsize=(3.6, 2.4))
    draw_pitch(ax)
    valid = part.loc[part.canonical_end_x.notna() & part.canonical_end_y.notna()]
    if len(valid):
        counts, xs, ys = np.histogram2d(
            valid.canonical_end_x, valid.canonical_end_y, bins=(12, 8), range=((0, 120), (0, 80))
        )
        ax.pcolormesh(
            xs,
            ys,
            counts.T,
            cmap=club_cmap(int(part.team_id.iloc[0])),
            alpha=0.45,
            shading="flat",
            zorder=0,
        )
    opacity = max(0.08, min(0.65, float(card["share"]["estimate"])))
    for row in valid.itertuples():
        ax.annotate(
            "",
            xy=(row.canonical_end_x, row.canonical_end_y),
            xytext=(row.canonical_start_x, row.canonical_start_y),
            arrowprops={"arrowstyle": "->", "color": INK, "alpha": opacity, "lw": 0.75},
        )
    fig.subplots_adjust(left=0.01, right=0.99, top=0.99, bottom=0.01)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=180, facecolor="white")
    plt.close(fig)
    return buffer.getvalue()
