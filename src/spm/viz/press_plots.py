"""Real pressure counts, observed regains and guarded escape-proxy graphics."""

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from spm import config
from spm.data.provenance import AnalysisRun
from spm.viz.pitch import draw_pitch
from spm.viz.setpiece_plots import _error_point, _interval
from spm.viz.theme import INK, ZONE_COLOURS, analysis_figure, save_analysis_figure


def pressure_locations(run: AnalysisRun, tables: dict[str, pd.DataFrame]) -> None:
    """Bin observed pressure points without smoothing, interpolation or guessed locations."""
    metrics = (
        tables["league_metrics"]
        .loc[tables["league_metrics"].team_id.eq(config.FOCUS_TEAM_ID)]
        .set_index("metric")
    )
    points = tables["pressures"].loc[tables["pressures"].team_id.eq(config.FOCUS_TEAM_ID)]
    located = points.loc[points.x.notna() & points.y.notna()]
    record = run.record(run.scope("pressure_locations_plot"))
    fig, bottom, top = analysis_figure(
        record, "Barcelona · recorded pressure locations", plot_height=6
    )
    grid = fig.add_gridspec(
        1, 2, left=0.04, right=0.96, bottom=bottom, top=top, wspace=0.28, width_ratios=[1.45, 1]
    )
    ax = fig.add_subplot(grid[0, 0])
    bins, xs, ys = np.histogram2d(
        located.x,
        located.y,
        bins=(config.PRESS_GRID_X_BINS, config.PRESS_GRID_Y_BINS),
        range=((0, 120), (0, 80)),
    )
    mesh = ax.pcolormesh(xs, ys, bins.T, cmap="Blues", shading="flat", zorder=0)
    draw_pitch(ax)
    ax.set_title(
        f"{len(located):,} located pressures · {points.match_id.nunique()} matches"
        "\nActual counts in 10 × 10 unit bins; no smoothing",
        fontsize=13,
    )
    ax.text(
        0.5,
        -0.07,
        "Attack →     Unknown locations: " + str(len(points) - len(located)),
        transform=ax.transAxes,
        ha="center",
    )
    fig.colorbar(
        mesh,
        ax=ax,
        orientation="horizontal",
        fraction=0.045,
        pad=0.15,
        label="Recorded pressure count / bin",
    )
    ax = fig.add_subplot(grid[0, 1])
    ax.set_title("Press height vs other 19 teams\n90% match-block intervals", fontsize=13)
    row = metrics.loc["press_height"]
    _error_point(ax, row, 1)
    _error_point(ax, row, 0, baseline=True)
    ax.set_yticks([0, 1], ["Other 19 teams", "Barcelona"])
    ax.set_xlim(0, 120)
    ax.set_ylim(-2.6, 1.7)
    ax.set_xlabel("Mean x · actor attacks left to right")
    ax.grid(axis="x", alpha=0.2)
    ax.text(
        0.03,
        0.47,
        f"Mean height: {_interval(row)}\nn={int(row.n):,}; unknown={int(row.unknown_n)}",
        transform=ax.transAxes,
        fontsize=11,
    )
    for i, third in enumerate(("defensive", "middle", "attacking")):
        row = metrics.loc[f"pressure_share_{third}_third"]
        ax.text(
            0.03,
            0.34 - i * 0.1,
            f"{third.title()} third: {_interval(row, percent=True)}",
            transform=ax.transAxes,
            fontsize=10.5,
        )
    intensity = metrics.loc["intensity_outside_own_third"]
    ax.text(
        0.03,
        0.01,
        f"Intensity estimate: {_interval(intensity)}"
        "\npressures / opponent live minute · Low confidence"
        "\nEvent clock estimate; excludes unresolved time.",
        transform=ax.transAxes,
        fontsize=10,
    )
    save_analysis_figure(
        fig,
        run,
        "pressure_locations",
        record,
        f"Real recorded Barcelona pressure counts, n={len(located)}, no smoothing. "
        "Mean height and pitch-third shares with 90% observed-match bootstrap intervals. "
        "Defensive-minute intensity is a low-confidence event-clock estimate, "
        "not tracking-derived time.",
    )


def regains_and_predecessors(run: AnalysisRun, tables: dict[str, pd.DataFrame]) -> None:
    """Plot distinct observed regain proxies separately from pressure-window associations."""
    post = tables["post_regain"]
    high = post.loc[
        post.team_id.eq(config.FOCUS_TEAM_ID) & post.default_window & post.high_regain.eq(True)
    ]
    bursts = tables["bursts"].loc[tables["bursts"].team_id.eq(config.FOCUS_TEAM_ID)]
    metrics = (
        tables["league_metrics"]
        .loc[tables["league_metrics"].team_id.eq(config.FOCUS_TEAM_ID)]
        .set_index("metric")
    )
    record = run.record(run.scope("regains_and_predecessors_plot", team_id=config.FOCUS_TEAM_ID))
    fig, bottom, top = analysis_figure(
        record, "Barcelona · regain proxies and burst predecessors", plot_height=7.2
    )
    grid = fig.add_gridspec(
        1, 2, left=0.04, right=0.95, bottom=bottom + 1.1 / fig.get_figheight(), top=top, wspace=0.32
    )
    ax = fig.add_subplot(grid[0, 0])
    draw_pitch(ax)
    no = high.loc[~high.shot_flag.eq(True)]
    yes = high.loc[high.shot_flag.eq(True)]
    ax.scatter(
        no.x,
        no.y,
        c=ZONE_COLOURS[4],
        s=24,
        alpha=0.65,
        marker="o",
        label="No recorded shot in bounded 10s chain",
    )
    ax.scatter(yes.x, yes.y, c=ZONE_COLOURS[5], s=65, marker="*", label="Recorded shot within 10s")
    ax.axvline(config.HIGH_REGAIN_X, ls="--", color=INK, lw=1)
    ax.set_title(
        f"{len(high)} distinct high-regain proxies · x ≥ 80"
        f"\n{high.match_id.nunique()} matches; no inferred pressure causation",
        fontsize=13,
    )
    shot = metrics.loc["high_regain_shot_10s"]
    xg = metrics.loc["high_regain_xg_10s"]
    ax.text(
        0.5,
        -0.08,
        f"Shot rate: {_interval(shot, percent=True)}"
        f"\nxG / regain: {_interval(xg)} · n={int(xg.n)}\nAttack →",
        transform=ax.transAxes,
        ha="center",
        fontsize=10,
    )
    ax.legend(loc="upper left", fontsize=8, frameon=False)
    ax = fig.add_subplot(grid[0, 1])
    labels = ["back_pass", "bad_touch", "throw_in", "goal_kick", "other_pass", "unidentified"]
    for i, label in enumerate(labels):
        row = metrics.loc[f"burst_preceded_by_{label}"]
        ax.barh(i, row.estimate, color=ZONE_COLOURS[i % len(ZONE_COLOURS)], alpha=0.7)
        if math.isfinite(row.ci_low):
            ax.plot([row.ci_low, row.ci_high], [i, i], color=INK, lw=2)
        count = int(bursts.trigger_label.eq(label).sum())
        ax.text(
            0.98,
            i,
            f"n={count} · {row.confidence}",
            transform=ax.get_yaxis_transform(),
            ha="right",
            va="center",
            fontsize=10,
        )
    ax.set_yticks(range(len(labels)), [label.replace("_", " ") for label in labels])
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of all observed bursts · 90% interval")
    ax.set_title(
        f"Nearest recorded preceding action · {len(bursts)} bursts"
        "\n≥3 pressures; gaps ≤2s; span ≤5s",
        fontsize=13,
    )
    ax.text(
        0.5,
        -0.17,
        "Association only: no claim of a tactical trigger.\nUnidentified "
        "predecessors remain in the denominator.",
        transform=ax.transAxes,
        ha="center",
        fontsize=10,
    )
    save_analysis_figure(
        fig,
        run,
        "regains_and_predecessors",
        record,
        f"Locations of {len(high)} distinct real high-regain proxies. "
        "Stars show recorded shots in bounded ten-second same-possession chains. "
        f"Burst-predecessor bars include all {len(bursts)} observed bursts, "
        "unknown category retained, 90% match-bootstrap intervals, no causal trigger inference.",
    )


def escape_and_zone_rates(run: AnalysisRun, tables: dict[str, pd.DataFrame]) -> None:
    """Display known-window zone rates and observed progressive completion routes."""
    zones = tables["pressure_zone_regain_rates"].loc[
        tables["pressure_zone_regain_rates"].team_id.eq(config.FOCUS_TEAM_ID)
    ]
    routes = (
        tables["escape_routes"]
        .loc[
            tables["escape_routes"].team_id.eq(config.FOCUS_TEAM_ID)
            & tables["escape_routes"].meets_minimum
        ]
        .sort_values(["numerator", "n"], ascending=False)
        .head(5)
    )
    metrics = (
        tables["league_metrics"]
        .loc[tables["league_metrics"].team_id.eq(config.FOCUS_TEAM_ID)]
        .set_index("metric")
    )
    record = run.record(run.scope("escape_and_zone_rates_plot"))
    fig, bottom, top = analysis_figure(
        record, "Barcelona · observed outcomes under pressure", plot_height=8
    )
    grid = fig.add_gridspec(
        2,
        2,
        left=0.04,
        right=0.88,
        bottom=bottom,
        top=top,
        hspace=0.65,
        wspace=0.5,
        width_ratios=[1.1, 1],
    )
    ax = fig.add_subplot(grid[:, 0])
    draw_pitch(ax)
    for row in zones.itertuples():
        if row.zone == "unknown":
            continue
        third, channel = row.zone.split("_")
        ix = ("defensive", "middle", "attacking").index(third)
        iy = ("top", "centre", "bottom").index(channel)
        colour = plt.cm.Blues(row.estimate) if math.isfinite(row.estimate) else "#dddddd"
        ax.add_patch(
            Rectangle((ix * 40, iy * 80 / 3), 40, 80 / 3, facecolor=colour, alpha=0.8, zorder=0)
        )
        text = (
            f"{100 * row.estimate:.0f}% [{100 * row.ci_low:.0f}, {100 * row.ci_high:.0f}]"
            if math.isfinite(row.ci_low)
            else "CI unavailable"
        )
        ax.text(
            ix * 40 + 20,
            (iy + 0.5) * 80 / 3,
            f"{text}\nn={row.n}; ?={row.unknown_n}\n{row.confidence}",
            ha="center",
            va="center",
            fontsize=9.5,
            zorder=5,
            bbox={"facecolor": "#FAFBFC", "edgecolor": "none", "alpha": 0.9, "pad": 2},
        )
    ax.set_title(
        "Regain within 5s after a pressure · by zone\nKnown windows only; ? "
        "= excluded unknown windows",
        fontsize=12,
    )
    ax.text(
        0.5,
        -0.07,
        "Attack →     90% match-block intervals\nPressures sharing one "
        "regain are correlated observations.",
        transform=ax.transAxes,
        ha="center",
        fontsize=10,
    )
    ax = fig.add_subplot(grid[0, 1])
    names = [
        "build_up_pass_completion",
        "build_up_long_ball",
        "build_up_loss_before_shot",
        "pressure_regain_5s",
    ]
    labels = [
        "Opp. pass completion",
        "Opp. long pass ≥30",
        "Opp. possession loss\nbefore shot",
        "5s pressure regain",
    ]
    for i, name in enumerate(names):
        row = metrics.loc[name]
        _error_point(ax, row, i - 0.1)
        _error_point(ax, row, i + 0.1, baseline=True)
        ax.text(
            1.02,
            i,
            f"n={int(row.n)}\n{row.confidence}",
            transform=ax.get_yaxis_transform(),
            va="center",
            fontsize=9,
        )
    ax.set_yticks(range(len(names)), labels)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Rate · ● Barcelona    ▲ Other 19 teams")
    ax.set_title(
        "Team vs baseline · 90% intervals\nBuild-up uses flagged own-third actions only",
        fontsize=12,
    )
    ax = fig.add_subplot(grid[1, 1])
    labels = []
    for i, (_, row) in enumerate(routes.iterrows()):
        ax.barh(i, row.estimate, color=ZONE_COLOURS[2], alpha=0.65)
        if math.isfinite(row.ci_low):
            ax.plot([row.ci_low, row.ci_high], [i, i], color=INK, lw=2)
        labels.append(
            f"{str(row.start_zone).replace('defensive_', '')} · {row.height}"
            f"\n{str(row.pass_mode).replace('ordinary_untyped_pass', 'ordinary pass')}"
        )
        ax.text(
            1.02,
            i,
            f"n={int(row.n)}\n{row.confidence}",
            transform=ax.get_yaxis_transform(),
            va="center",
            fontsize=9,
        )
    ax.set_yticks(range(len(labels)), labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Completed + advanced ≥10 units / known flagged passes")
    ax.set_title(
        "Most observed progressive-completion routes\n≥20 known passes and "
        "≥10 matches; no line-break claim",
        fontsize=11,
    )
    save_analysis_figure(
        fig,
        run,
        "escape_and_zone_rates",
        record,
        "Real zone-level pressure-regain rates with unknown windows excluded "
        "and counted. Four team vs other-teams baseline metrics. Top five "
        "observed own-third progressive completion routes ranked by "
        "successful recorded count, minimum twenty known passes and ten "
        "matches; these are pressure-flagged pass proxies, not verified "
        "tactical escapes. All intervals are 90% match bootstrap.",
    )


def render_stage4(run: AnalysisRun) -> None:
    """Render three evidence-led example graphics from the exact saved Stage 4 tables."""
    names = (
        "pressures",
        "league_metrics",
        "post_regain",
        "bursts",
        "pressure_zone_regain_rates",
        "escape_routes",
    )
    tables = {name: pd.read_csv(run.output / f"{name}.csv", low_memory=False) for name in names}
    pressure_locations(run, tables)
    regains_and_predecessors(run, tables)
    escape_and_zone_rates(run, tables)


def presentation_press(data, team: int, view: str) -> str:
    """Compact scientific charts over real source points and audited rate summaries."""
    import io

    frame = data.tables["pressures"].loc[data.tables["pressures"].team_id.eq(team)]
    metrics = (
        data.tables["press_metrics"]
        .loc[data.tables["press_metrics"].team_id.eq(team)]
        .set_index("metric")
    )
    fig, ax = plt.subplots(figsize=(8, 4.4))
    if view == "locations":
        valid = frame.loc[frame.x.notna() & frame.y.notna()]
        hist, xs, ys = np.histogram2d(
            valid.x,
            valid.y,
            bins=(config.PRESS_GRID_X_BINS, config.PRESS_GRID_Y_BINS),
            range=((0, 120), (0, 80)),
        )
        mesh = ax.pcolormesh(xs, ys, hist.T, cmap="Blues", shading="flat")
        draw_pitch(ax)
        fig.colorbar(mesh, ax=ax, fraction=0.025, pad=0.02, label="Actual pressure count / bin")
        ax.set_title("Where recorded pressures occur", loc="left", fontsize=14, fontweight="bold")
        ax.text(
            0.5,
            -0.09,
            f"Attack → · n={len(valid):,}; unknown "
            f"location={len(frame) - len(valid)} · no smoothing",
            ha="center",
            transform=ax.transAxes,
            fontsize=10,
        )
    elif view == "height":
        row = metrics.loc["press_height"]
        _error_point(ax, row, 1)
        _error_point(ax, row, 0, baseline=True)
        ax.set_yticks([0, 1], ["Other 19 teams", "Selected club"])
        ax.set_ylim(-0.6, 1.6)
        ax.set_xlim(0, 120)
        ax.set_xlabel("Mean normalised x · actor attacks left to right")
        ax.set_title("Press height vs league", loc="left", fontsize=14, fontweight="bold")
        ax.text(
            0.02,
            0.04,
            f"n={int(row.n):,} · 90% paired match intervals · {row.confidence}",
            transform=ax.transAxes,
            fontsize=10,
        )
        ax.grid(axis="x", alpha=0.15)
    elif view == "regains":
        post = data.tables["post_regain"]
        part = post.loc[post.team_id.eq(team) & post.default_window & post.high_regain.eq(True)]
        draw_pitch(ax)
        for flag, marker, colour, label in [
            (False, "o", ZONE_COLOURS[4], "No recorded shot"),
            (True, "*", ZONE_COLOURS[5], "Recorded shot in bounded 10s chain"),
        ]:
            selected = part.loc[part.shot_flag.eq(flag)]
            ax.scatter(
                selected.x,
                selected.y,
                s=55 if flag else 20,
                c=colour,
                marker=marker,
                label=label,
                alpha=0.8,
            )
        ax.set_title("Distinct high-regain proxies", loc="left", fontsize=14, fontweight="bold")
        ax.legend(loc="upper left", fontsize=9, frameon=False)
        ax.text(
            0.5,
            -0.08,
            f"Attack → · n={len(part)} actual regains; x ≥80 · association only",
            ha="center",
            transform=ax.transAxes,
            fontsize=10,
        )
    elif view == "triggers":
        labels = ["back_pass", "bad_touch", "throw_in", "goal_kick", "other_pass", "unidentified"]
        bursts = data.tables["bursts"].loc[data.tables["bursts"].team_id.eq(team)]
        for i, label in enumerate(labels):
            row = metrics.loc[f"burst_preceded_by_{label}"]
            ax.barh(i, row.estimate, color=ZONE_COLOURS[4], alpha=0.65)
            if math.isfinite(row.ci_low):
                ax.plot([row.ci_low, row.ci_high], [i, i], color=INK, lw=2)
            ax.text(
                0.98,
                i,
                f"n={bursts.trigger_label.eq(label).sum()} · {row.confidence}",
                transform=ax.get_yaxis_transform(),
                ha="right",
                va="center",
                fontsize=10,
            )
        ax.set_yticks(range(len(labels)), [s.replace("_", " ") for s in labels])
        ax.invert_yaxis()
        ax.set_xlim(0, 1)
        ax.set_xlabel("Share of recorded bursts · 90% match intervals")
        ax.set_title(
            "Recorded burst predecessors, not proven triggers",
            loc="left",
            fontsize=13,
            fontweight="bold",
        )
    elif view == "zones":
        draw_pitch(ax)
        rows = data.tables["zones"].loc[data.tables["zones"].team_id.eq(team)]
        for row in rows.itertuples():
            if row.zone == "unknown":
                continue
            third, channel = row.zone.split("_")
            x = ("defensive", "middle", "attacking").index(third) * 40
            y = ("top", "centre", "bottom").index(channel) * 80 / 3
            ax.add_patch(
                Rectangle(
                    (x, y),
                    40,
                    80 / 3,
                    facecolor=plt.cm.Blues(min(1, row.estimate / 0.3)),
                    alpha=0.7,
                    zorder=0,
                )
            )
            ci = (
                f"{100 * row.ci_low:.0f}-{100 * row.ci_high:.0f}%"
                if math.isfinite(row.ci_low)
                else "CI unavailable"
            )
            ax.text(
                x + 20,
                y + 80 / 6,
                f"{100 * row.estimate:.0f}% [{ci}]\nn={row.n}; "
                f"unknown={row.unknown_n}\n{row.confidence}",
                ha="center",
                va="center",
                fontsize=9,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.9, "pad": 2},
                zorder=5,
            )
        ax.set_title(
            "Regain within 5s by pressure zone", loc="left", fontsize=14, fontweight="bold"
        )
        ax.text(
            0.5,
            -0.08,
            "Attack → · known windows only; overlapping pressures may share a regain",
            ha="center",
            transform=ax.transAxes,
            fontsize=10,
        )
    elif view == "comparison":
        names = [
            "pressure_share_attacking_third",
            "pressure_regain_5s",
            "build_up_pass_completion",
            "build_up_long_ball",
            "high_regain_shot_10s",
        ]
        labels = [
            "Attacking-third pressure share",
            "5s pressure-regain association",
            "Opponent build-up completion",
            "Opponent long-ball rate",
            "High-regain 10s shot rate",
        ]
        for i, name in enumerate(names):
            row = metrics.loc[name]
            ax.plot([row.estimate, row.baseline], [i, i], color="#BAC8D4", lw=2)
            _error_point(ax, row, i - 0.08)
            _error_point(ax, row, i + 0.08, baseline=True)
            ax.text(
                1.01,
                i,
                f"n={int(row.n)}\n{row.confidence}",
                transform=ax.get_yaxis_transform(),
                va="center",
                fontsize=9,
            )
        ax.set_yticks(range(len(names)), labels)
        ax.invert_yaxis()
        ax.set_xlim(0, 1)
        ax.set_xlabel("Rate · circle selected club / triangle other 19 teams · 90% intervals")
        ax.set_title("Team vs competition baseline", loc="left", fontsize=14, fontweight="bold")
    else:
        raise ValueError("Unknown pressing chart view")
    fig.patch.set_facecolor("white")
    fig.subplots_adjust(
        left=0.32
        if view == "comparison"
        else 0.22
        if view == "height"
        else 0.16
        if view == "triggers"
        else 0.04,
        right=0.88 if view == "comparison" else 0.96,
        top=0.88,
        bottom=0.16,
    )
    buffer = io.StringIO()
    fig.savefig(buffer, format="svg", bbox_inches="tight", pad_inches=0.15, metadata={"Date": None})
    plt.close(fig)
    from spm.viz.theme import club_svg

    return club_svg(buffer.getvalue(), team)
