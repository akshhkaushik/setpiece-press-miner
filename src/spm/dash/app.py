"""Local-only coach analysis desk over verified real Stage 3–5 artifacts."""

import hashlib
import json
import subprocess
import sys

import pandas as pd
import streamlit as st

from spm import config
from spm.data.loader import EventLoader
from spm.data.provenance import code_identity
from spm.report.brief import PresentationData, metric_tiles_html, overview_html, routine_card_html
from spm.viz.press_plots import presentation_press
from spm.viz.setpiece_plots import presentation_defence
from spm.viz.theme import chart_html, dashboard_styles


@st.cache_resource(show_spinner="Verifying real analytical snapshot...")
def load_data(snapshot: str) -> PresentationData:
    """Cache only a checksummed actual source snapshot, never replacement data."""
    return PresentationData()


@st.cache_data(show_spinner=False)
def chart_svg(snapshot: str, team: int, view: str) -> str:
    """Cache deterministic scientific SVGs against actual analysis run identities."""
    data = load_data(snapshot)
    if view == "defence":
        return presentation_defence(data, team)
    return presentation_press(data, team, view)


def snapshot_key() -> str:
    """Invalidate cached views when analytical or presentation manifests change."""
    paths = [config.DERIVED / f"stage{stage}/run.json" for stage in (3, 4, 5)]
    return hashlib.sha256(b"".join(p.read_bytes() for p in paths)).hexdigest()


def show_chart(data, manifest, snapshot, team, view, caption) -> None:
    """Attach the complete actual input scope as the accessible figure footer."""
    record = (
        manifest["comparison_record"]
        if view in ("height", "comparison", "triggers")
        else manifest["team_records"][str(team)]
    )
    st.html(chart_html(chart_svg(snapshot, team, view), record, caption))


def download_existing(manifest, team, match_id=None) -> bool:
    """Offer a verified real-scope brief; never serve a stale or other-club PDF."""
    entry = next(
        (b for b in manifest["briefs"] if b["team_id"] == team and b["match_id"] == match_id), None
    )
    if entry is None:
        return False
    folder = config.ROOT / "outputs/stage5"
    path = folder / f"{entry['stem']}.pdf"
    if not path.exists():
        return False
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != entry["files_sha256"][path.name]:
        st.error("Brief checksum changed. Rebuild make report before downloading.")
        return False
    st.download_button(
        "Download A4 opposition brief",
        payload,
        file_name=path.name,
        mime="application/pdf",
        key=f"pdf_{team}_{match_id}",
    )
    return True


def main() -> None:
    """Render genuine team selectors, source evidence and drill-downs with local controls."""
    st.set_page_config(
        page_title="Opposition desk | Set-piece / Press Miner", page_icon=None, layout="wide"
    )
    st.html("<style>" + dashboard_styles() + "</style>")
    try:
        snapshot = snapshot_key()
        data = load_data(snapshot)
        meta = json.loads((config.DERIVED / "stage5/run.json").read_text())
        manifest = json.loads((config.DERIVED / "stage5/presentation.json").read_text())
        if meta["status"] != "COMPLETE":
            raise ValueError("Presentation build has not completed")
        expected = meta["artifacts"]["presentation"]["sha256"]
        if (
            hashlib.sha256((config.DERIVED / "stage5/presentation.json").read_bytes()).hexdigest()
            != expected
        ):
            raise ValueError("Presentation manifest checksum mismatch")
        if code_identity()["code_tree_sha256"] != manifest["render_identity"]["code_tree_sha256"]:
            raise ValueError("Presentation code changed. Commit changes and run make report.")
        if manifest["source_runs"] != {str(k): v["run_id"] for k, v in data.runs.items()}:
            raise ValueError("Analytical data changed after presentation build. Run make report.")
    except (OSError, ValueError, KeyError) as error:
        st.error(str(error))
        st.info("Run make report from the clean local project. No sample data is substituted.")
        st.stop()
    names = sorted(data.team_names, key=lambda team: data.team_names[team])
    with st.sidebar:
        st.markdown("### SET-PIECE /\nPRESS MINER")
        st.caption("LOCAL OPPOSITION DESK")
        st.selectbox("Competition", ["La Liga"], key="competition")
        st.selectbox("Season", ["2015/2016"], key="season")
        team = st.selectbox(
            "Club",
            names,
            index=names.index(config.FOCUS_TEAM_ID),
            format_func=lambda t: data.team_names[t],
            key="club",
        )
        st.caption(
            "Only the analysed competition and season are enabled. All "
            "20 clubs use real source matches."
        )
        st.divider()
        st.markdown(f"**{len(data.team_matches[team])} real matches for this club**")
        st.caption(
            "Historical evidence. Family hypotheses. Medium / Low "
            "confidence only. No tracking or 360 for this season."
        )
        st.caption("Source: StatsBomb Open Data")
        st.caption("Everything runs on this machine. No telemetry or publication.")
    from spm.viz.theme import club_styles

    st.html("<style>" + club_styles(team) + "</style>")
    brief = data.brief(team)
    record = manifest["team_records"][str(team)]
    tabs = st.tabs(
        ["Overview", "Set pieces", "Pressing", "Match drill-down", "Data quality", "Validation"],
        key="analysis_view",
        on_change="rerun",
    )
    # Native tabs lazily execute expensive views; controls retain proper accessible tab semantics.
    with tabs[0]:
        if tabs[0].open:
            download_existing(manifest, team)
            st.html(overview_html(data, brief, record))
    with tabs[1]:
        if tabs[1].open:
            st.title(data.team_names[team] + " / Set pieces")
            st.caption(
                "Real deliveries and observed outcomes. Clusters are "
                "hypotheses; no unseen player movement is inferred."
            )
            left, right = st.columns(2)
            kind = left.selectbox("Restart type", config.RESTART_TYPES, key="restart_type")
            method = right.selectbox(
                "Clustering method",
                ["kmeans", "hdbscan"],
                format_func=lambda s: "KMeans" if s == "kmeans" else "HDBSCAN",
                key="routine_method",
            )
            cards = data.routine_cards(team, method=method, kind=kind)
            all_rows = data.tables["features"]
            part = all_rows.loc[all_rows.team_id.eq(team) & all_rows.setpiece_type.eq(kind)]
            count = int(part[f"{method}_cluster"].lt(0).sum())
            st.info(
                f"{len(part)} real {kind.lower()} events; {count} "
                f"rare/unclassified. Every retained season family has at "
                f"least 5 observations. All intervals are conditional on the "
                f"declared model."
            )
            if not cards:
                st.warning(
                    "No retained families. Rare observations remain in the event drill-down."
                )
            for i in range(0, len(cards), 2):
                columns = st.columns(2)
                for col, card in zip(columns, cards[i : i + 2], strict=False):
                    with col:
                        st.html(routine_card_html(data, card, record))
            with st.expander("Underlying delivery UUIDs and family assignments"):
                st.dataframe(
                    part[
                        [
                            "match_id",
                            "restart_event_id",
                            "setpiece_type",
                            "kmeans_cluster",
                            "hdbscan_cluster",
                            "shot_event_ids",
                            "sequence_event_ids",
                            "cluster_eligibility_reason",
                            "provenance_id",
                        ]
                    ],
                    hide_index=True,
                    width="stretch",
                )
                st.download_button(
                    "Download actual deliveries for this restart type",
                    part.to_csv(index=False, na_rep="NaN").encode(),
                    file_name=f"deliveries_{team}_{kind.replace(' ', '_')}.csv",
                    mime="text/csv",
                )
            show_chart(
                data,
                manifest,
                snapshot,
                team,
                "defence",
                (
                    "Actual conceded corner endpoints; circle = no recorded "
                    "shot, triangle = shot. Colour indicates observed "
                    "target-zone shot rate; consult confidence and n below."
                ),
            )
            d = data.tables["defence"]
            d = d.loc[d.team_id.eq(team) & d.setpiece_type.eq("Corner")]
            st.dataframe(
                d[
                    [
                        "target_zone",
                        "metric",
                        "estimate",
                        "ci_low",
                        "ci_high",
                        "n",
                        "n_matches",
                        "confidence",
                        "marking_style",
                        "marking_style_reason",
                        "provenance_id",
                    ]
                ],
                hide_index=True,
                width="stretch",
            )
    with tabs[2]:
        if tabs[2].open:
            st.title(data.team_names[team] + " / Pressing")
            st.html(metric_tiles_html(brief))
            st.info(
                f"Five-second regain outcome unknown for "
                f"{brief['unknown_pressure_windows']} of "
                f"{brief['pressure_count']:,} pressures. Known-only rates "
                f"exclude these cases. Intensity estimates opponent "
                f"possession time and remains Low confidence."
            )
            cols = st.columns(2)
            with cols[0]:
                show_chart(
                    data,
                    manifest,
                    snapshot,
                    team,
                    "locations",
                    (
                        "Actual pressure counts in fixed bins; no smoothing, "
                        "interpolation or generated locations."
                    ),
                )
            with cols[1]:
                show_chart(
                    data,
                    manifest,
                    snapshot,
                    team,
                    "height",
                    (
                        "Mean pressure location vs other 19 clubs, with 90% "
                        "paired-season match intervals; not defensive-line height."
                    ),
                )
            cols = st.columns(2)
            with cols[0]:
                show_chart(
                    data,
                    manifest,
                    snapshot,
                    team,
                    "regains",
                    (
                        "Distinct source-owned live regain proxies. Stars identify "
                        "recorded shots in the same-possession 10s chain; not a "
                        "causal pressure-win claim."
                    ),
                )
            with cols[1]:
                show_chart(
                    data,
                    manifest,
                    snapshot,
                    team,
                    "triggers",
                    (
                        "Nearest recorded action before real pressure bursts. "
                        "Unidentified predecessors stay in the denominator. Category "
                        "repeats below 20 remain Low."
                    ),
                )
            show_chart(
                data,
                manifest,
                snapshot,
                team,
                "zones",
                (
                    "Known-window regain rates by actual pressure start zone. "
                    "Unknown windows are counted separately. Several pressures "
                    "can share one regain."
                ),
            )
            show_chart(
                data,
                manifest,
                snapshot,
                team,
                "comparison",
                (
                    "Circle = selected club; triangle = other 19 clubs. Dumbbell "
                    "comparison with 90% paired-match intervals. Evidence is "
                    "observational."
                ),
            )
            st.subheader("Observed progressive-completion routes")
            st.caption(
                "Opponent own-third pressure-flagged passes completed with "
                "≥10 units forward progress. Ranked by successful observed "
                "count. Not proved line breaks or tactical escapes."
            )
            routes = data.tables["routes"]
            routes = routes.loc[routes.team_id.eq(team)].sort_values("numerator", ascending=False)
            st.dataframe(
                routes[
                    [
                        "start_zone",
                        "height",
                        "pass_mode",
                        "numerator",
                        "n",
                        "n_matches",
                        "estimate",
                        "ci_low",
                        "ci_high",
                        "confidence",
                        "meets_minimum",
                        "event_ids",
                        "provenance_id",
                    ]
                ],
                hide_index=True,
                width="stretch",
            )
            metrics = data.tables["press_metrics"]
            metrics = metrics.loc[metrics.team_id.eq(team)]
            with st.expander("All metric definitions, known samples and league intervals"):
                st.dataframe(metrics, hide_index=True, width="stretch")
    with tabs[3]:
        if tabs[3].open:
            match_drilldown(data, manifest, team)
    with tabs[4]:
        if tabs[4].open:
            data_quality(data, manifest)
    with tabs[5]:
        if tabs[5].open:
            validation_panel(data, team)


def validation_panel(data, team) -> None:
    """Expose actual split-half diagnostics and the local source-UUID video review queue."""
    st.title("Validation / La Liga 2015/16")
    st.caption("First 19 vs last 19 actual club fixtures, ordered by source date and ID.")
    if data.validation is None:
        st.error("Run make validate then make report; no placeholder diagnostics are shown.")
        return
    st.subheader("Independently fitted delivery partitions")
    frame = data.validation["cluster_stability"]
    st.dataframe(frame.loc[frame.team_id.eq(team)], hide_index=True, width="stretch")
    st.subheader("Pressing metrics / real-match bootstrap differences")
    frame = data.validation["press_stability"]
    st.dataframe(frame.loc[frame.team_id.eq(team)], hide_index=True, width="stretch")
    st.info(
        "No detected shift is not proof of equivalence. Partition agreement does not "
        "validate off-ball routines. Unstable/unsupported families and flagged shifts "
        "are downgraded in the presentation. No High confidence is assigned."
    )
    st.subheader("Ten flagged patterns for optional video review")
    audit = pd.read_csv(config.DERIVED / "stage6/manual_video_audit.csv")
    st.dataframe(audit, hide_index=True, width="stretch")
    st.download_button(
        "Download actual video-audit event IDs",
        audit.to_csv(index=False).encode(),
        file_name="manual_video_audit.csv",
        mime="text/csv",
    )
    st.warning(
        "Video review has not been performed. No video was supplied; no verification is fabricated."
    )
    st.caption(
        "Human-coded event timestamps may differ from true action timing. "
        "Operational 3/5/8-second windows do not support sub-second claims."
    )


def match_drilldown(data, manifest, team) -> None:
    """Inspect actual match IDs, exact event UUIDs, source JSON and a one-match brief."""
    st.title("Match evidence / " + data.team_names[team])
    mids = data.team_matches[team]
    default = mids.index(config.KNOWN_MATCH_AUDIT_ID) if config.KNOWN_MATCH_AUDIT_ID in mids else 0
    mid = st.selectbox(
        "Recorded match", mids, index=default, format_func=data.match_label, key=f"match_{team}"
    )
    st.caption(
        f"competition_id=11 · season_id=27 · actual match_id={mid}. "
        f"One-match summaries are descriptive and Low confidence; "
        f"season family labels are retained."
    )
    f = data.tables["features"]
    p = data.tables["pressures"]
    f = f.loc[f.match_id.eq(mid) & f.team_id.eq(team)]
    p = p.loc[p.match_id.eq(mid) & p.team_id.eq(team)]
    a, b = st.columns(2)
    a.metric("Recorded restarts", len(f))
    b.metric("Recorded pressures", len(p))
    st.subheader("Set-piece sequences")
    st.dataframe(
        f[
            [
                "restart_event_id",
                "setpiece_type",
                "taker",
                "period",
                "timestamp",
                "target_zone",
                "kmeans_cluster",
                "sequence_complete",
                "shot_flag",
                "sequence_xg",
                "goal_flag",
                "sequence_event_ids",
                "provenance_id",
            ]
        ],
        hide_index=True,
        width="stretch",
    )
    st.subheader("Pressure events and known outcomes")
    st.dataframe(
        p[
            [
                "pressure_event_id",
                "player",
                "period",
                "timestamp",
                "x",
                "y",
                "regain_flag",
                "regain_flag_reason",
                "regain_event_id",
                "counterpress",
                "counterpress_reason",
                "pressed_player",
                "pressed_player_reason",
                "provenance_id",
            ]
        ],
        hide_index=True,
        width="stretch",
    )
    events, _ = EventLoader(config.RAW, config.DERIVED / "provenance.sqlite").read_events(mid)
    event_ids = [event["id"] for event in events]
    selected = st.selectbox(
        "Inspect the original event JSON",
        [None, *event_ids],
        format_func=lambda x: "Choose an actual event UUID" if x is None else x,
        key=f"event_{team}_{mid}",
    )
    if selected is not None:
        actual = next(event for event in events if event["id"] == selected)
        st.json(actual)
    st.download_button(
        "Download actual restart rows",
        f.to_csv(index=False, na_rep="NaN").encode(),
        file_name=f"restarts_{team}_{mid}.csv",
        mime="text/csv",
    )
    st.download_button(
        "Download actual pressure rows",
        p.to_csv(index=False, na_rep="NaN").encode(),
        file_name=f"pressures_{team}_{mid}.csv",
        mime="text/csv",
    )
    if not download_existing(manifest, team, mid):
        if st.button("Create this match’s A4 brief", key=f"build_{team}_{mid}"):
            with st.spinner(
                "Generating from the actual match; unavailable intervals stay explicit..."
            ):
                process = subprocess.run(
                    [
                        sys.executable,
                        str(config.ROOT / "scripts/stage5_present.py"),
                        "--team",
                        str(team),
                        "--match-id",
                        str(mid),
                    ],
                    cwd=config.ROOT,
                    capture_output=True,
                    text=True,
                )
                if process.returncode:
                    st.error(process.stderr[-3000:])
                else:
                    path = config.ROOT / f"outputs/stage5_requested/brief_{team}_{mid}.pdf"
                    st.download_button(
                        "Download this match brief",
                        path.read_bytes(),
                        file_name=path.name,
                        mime="application/pdf",
                    )


def data_quality(data, manifest) -> None:
    """Keep measurement gaps, actual coverage and complete audit lineage visible."""
    st.title("Data quality / what we can know")
    st.caption(
        "Every football observation is from the real pinned source. "
        "No generated rows, fake positions or imputed football "
        "outcomes."
    )
    features = data.tables["features"]
    p = data.tables["pressures"]
    quality = [
        {
            "Measurement": "Real analysed matches",
            "Recorded": len(data.match_ids),
            "Meaning": "All selected La Liga 2015/16 catalog matches",
        },
        {
            "Measurement": "Total attackers at delivery unavailable",
            "Recorded": int(features.attackers_in_box.isna().sum()),
            "Meaning": "No 360 / complete contemporary delivery frame; not zero attackers",
        },
        {
            "Measurement": "Required restart geometry missing",
            "Recorded": int(features.cluster_eligibility_reason.str.contains("MISSING_CORE").sum()),
            "Meaning": "Retained as unclassified; no endpoint imputation",
        },
        {
            "Measurement": "Atypical typed restart origins",
            "Recorded": int(features.origin_eligible.eq(False).sum()),
            "Meaning": "Retained and flagged; no coordinate correction",
        },
        {
            "Measurement": "5s pressure outcomes unknown",
            "Recorded": int(p.regain_flag.isna().sum()),
            "Meaning": "Excluded from known-window denominator, not treated as failures",
        },
        {
            "Measurement": "Backwards source timestamp pairs",
            "Recorded": len(data.tables["clock_anomalies"]),
            "Meaning": "Raw clocks unchanged; anomalous intervals quarantined",
        },
    ]
    st.dataframe(pd.DataFrame(quality), hide_index=True, width="stretch")
    st.warning(
        "No tracking or 360 for this season. Marking style, physical "
        "first-contact wins, true defensive minutes and coordinated "
        "press escapes cannot be established. No causal or "
        "current-team claims. Split-half diagnostics are in Validation. "
        "No High labels or external video-validation claims."
    )
    st.subheader("Actual match coverage")
    rows = [
        {
            "match_id": mid,
            "date": m["match_date"],
            "home": m["home_team"]["home_team_name"],
            "away": m["away_team"]["away_team_name"],
            "360": "Not available in selected season",
        }
        for mid, m in sorted(data.matches.items())
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.subheader("Source anomalies - retained, not repaired")
    st.dataframe(data.tables["clock_anomalies"], hide_index=True, width="stretch")
    with st.expander("Full source, code, retrieval UTC and actual match-ID scope"):
        st.json(
            {
                "analysis_runs": {str(k): v["run_id"] for k, v in data.runs.items()},
                "render_identity": manifest["render_identity"],
                "competition_scope": manifest["comparison_record"],
            }
        )
    st.caption(
        "Published analysis needs StatsBomb attribution/logo and a "
        "separate source-rights review. Data/derived-analysis "
        "restrictions and the approved MIT code licence are documented in "
        "LICENSE_NOTES.md. No data is sent by this application."
    )


if __name__ == "__main__":
    main()
