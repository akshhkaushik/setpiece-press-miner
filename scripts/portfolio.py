"""Build the local two-page methods draft and complete handover evidence without publishing it."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from spm import config
from spm.data.provenance import code_identity, utc_now


def main() -> None:
    """Produce exactly two rendered A4 pages with embedded machine-readable source scope."""
    identity = code_identity()
    if identity["code_dirty"]:
        raise RuntimeError("Commit source before portfolio generation")
    folder = config.ROOT / "outputs/portfolio"
    folder.mkdir(exist_ok=True)
    derived = config.DERIVED / "portfolio"
    derived.mkdir(exist_ok=True)
    summary = json.loads((config.DERIVED / "stage6/summary.json").read_text())
    run = json.loads((config.DERIVED / "stage6/run.json").read_text())
    manifest = json.loads((config.RAW / "manifest.json").read_text())
    catalogs = json.loads((config.RAW / "matches/11/27.json").read_text())
    results = json.loads((config.RAW / "results/manifest.json").read_text())
    evidence = {
        **identity,
        "generated_at_utc": utc_now(),
        "source": "StatsBomb Open Data",
        "competition_id": 11,
        "season_id": 27,
        "match_ids": sorted(m["match_id"] for m in catalogs),
        "data_commit": config.DATA_COMMIT,
        "retrieved_at_utc": manifest["retrieved_at_utc"],
        "validation_run": run,
        "validation_summary": summary,
        "results_source_manifest": results,
        "synthetic_analytical_rows": 0,
        "code_licence": "MIT",
        "data_licences": "Separate StatsBomb agreement and OpenFootball CC0",
        "video_review": "NOT_PERFORMED_NO_VIDEO_SUPPLIED",
    }
    (folder / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    fonts = Path(matplotlib.get_data_path()) / "fonts/ttf"
    for name, file in (("Note", "DejaVuSans.ttf"), ("NoteBold", "DejaVuSans-Bold.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(fonts / file)))
    path = folder / "methods-note-draft.pdf"
    canvas = Canvas(str(path), pagesize=A4, invariant=1)
    canvas.setTitle("Opposition Desk - Methods note - local draft")
    w, h = A4
    style = ParagraphStyle(
        "body", fontName="Note", fontSize=9.5, leading=14, textColor=colors.HexColor("#293642")
    )

    def page(number, title, subtitle, sections):
        canvas.setFillColor(colors.HexColor("#004D98"))
        canvas.rect(0, h - 15, w, 15, fill=1, stroke=0)
        canvas.setFillColor(colors.HexColor("#A50044"))
        canvas.rect(40, h - 49, 50, 4, fill=1, stroke=0)
        canvas.setFillColor(colors.HexColor("#26333E"))
        canvas.setFont("NoteBold", 10)
        canvas.drawString(40, h - 72, "OPPOSITION DESK  /  METHODS NOTE  /  LOCAL DRAFT")
        canvas.setFont("NoteBold", 22)
        canvas.drawString(40, h - 111, title)
        canvas.setFont("Note", 10)
        canvas.drawString(40, h - 134, subtitle)
        y = h - 171
        for heading, text in sections:
            canvas.setFont("NoteBold", 11)
            canvas.setFillColor(colors.HexColor("#004D98"))
            canvas.drawString(40, y, heading)
            y -= 19
            paragraph = Paragraph(escape(text), style)
            _, height = paragraph.wrap(w - 80, h)
            paragraph.drawOn(canvas, 40, y - height)
            y -= height + 24
        if y < 109:
            raise AssertionError(f"Methods note page {number} overlaps source footer: y={y}")
        canvas.setStrokeColor(colors.HexColor("#CDD3D8"))
        canvas.line(40, 91, w - 40, 91)
        canvas.setFillColor(colors.HexColor("#58636E"))
        canvas.setFont("Note", 6.5)
        for i, line in enumerate(
            [
                (
                    "StatsBomb Open Data | competition 11 / season 27 | all 380 source "
                    "fixture IDs embedded in evidence.json"
                ),
                "Data: " + config.DATA_COMMIT + " | UTC retrieved: " + manifest["retrieved_at_utc"],
                "Code: "
                + identity["code_commit"]
                + " | full scope, input hashes and source records: attached evidence.json",
            ]
        ):
            canvas.drawString(40, 77 - i * 11, line)
        canvas.setFont("NoteBold", 8)
        canvas.drawRightString(w - 40, 25, f"DRAFT  /  {number} OF 2")
        canvas.showPage()

    page(
        1,
        "From events to review candidates",
        "A reproducible historical analysis tool for coaches and analysts.",
        [
            (
                "1 / Questions and evidence",
                (
                    "The project asks where a club delivers set pieces, how repeated "
                    "delivery shapes are distributed, where recorded pressures occur, and "
                    "what follows observed regain proxies. The fitted event scope is the "
                    "complete La Liga 2015/16 catalog: twenty clubs and 380 fixtures. The "
                    "historical results layer separately covers 2015/16-2024/25 in La Liga "
                    "and the Champions League main tournament, with 5,108 real results. "
                    "Results never substitute for tactical events."
                ),
            ),
            (
                "2 / Measurement and extraction",
                (
                    "Pinned StatsBomb source bytes are checked against Git blobs and SHA256 "
                    "before parsing. Coordinates are source actor-relative, on a 120-by-80 "
                    "pitch; they are not blindly flipped at half-time. Corner-side "
                    "mirroring is separate. Restart chains end at possession change or "
                    "fifteen seconds, with ten/twenty-second sensitivity checks. "
                    "Pressure-regain windows are tested at three, five and eight seconds. "
                    "Missing outcomes stay unknown with reasons; negative durations are not "
                    "corrected or imputed."
                ),
            ),
            (
                "3 / Family hypotheses and pressing",
                (
                    "KMeans candidates use declared silhouette and minimum-size guards; "
                    "HDBSCAN supplies a second partition. Geometry and categorical delivery "
                    "descriptors enter the model, while shots, goals, xG and post-delivery "
                    "contacts are excluded to prevent outcome leakage. Families need five "
                    "real observations. Press height, third shares, known-window regain "
                    "rates and event-estimated intensity are defined explicitly. Possession "
                    "changes, pre-burst actions and escape routes remain observational "
                    "proxies, not proof of intent or causality."
                ),
            ),
            (
                "4 / Uncertainty and provenance",
                (
                    "Rates carry support counts, unknown counts, conditional ninety-percent "
                    "whole-match bootstrap intervals and Medium/Low labels. Rare positives "
                    "need contribution across actual matches. Baselines exclude the focal "
                    "team; exploratory multiple testing is guarded. SQLite provenance "
                    "resolves source name, actual fixture IDs, data/code commits, retrieval "
                    "time and input hashes. Every coaching prompt is a numerical template "
                    "linked to evidence rather than invented tactical prose."
                ),
            ),
        ],
    )
    statuses = summary["cluster_statuses"]
    page(
        2,
        "Validation and responsible use",
        "Repeatability is a diagnostic, not a claim of tactical ground truth.",
        [
            (
                "5 / Chronological repeatability",
                (
                    f"Each club's actual fixture chronology is divided into first nineteen "
                    f"and last nineteen matches. Both halves select and fit their own "
                    f"delivery models. Training-only KMeans codebooks assign the other "
                    f"half's real rows; unseen categories remain unclassified. Bidirectional "
                    f"adjusted Rand agreement is compared without matching label integers. "
                    f"Across {summary['cluster_groups']} club/restart groups, "
                    f"{statuses.get('UNSTABLE_PARTITION', 0)} are unstable and "
                    f"{statuses.get('NOT_COMPARABLE', 0)} are not comparable under the "
                    f"declared support guard. Agreement does not validate off-ball movement. "
                    f"HDBSCAN has no claimed held-out classifier and remains Low confidence."
                ),
            ),
            (
                "6 / Pressing shifts and rebuild checks",
                (
                    f"All {summary['press_comparisons']} club/metric comparisons use the "
                    f"same first/last fixture split, real-match bootstrap differences and a "
                    f"Benjamini-Hochberg exploratory guard. A non-significant difference is "
                    f"not an equivalence result. Unstable families and flagged shifts are "
                    f"downgraded in briefs and dashboards. make all rebuilds extraction, "
                    f"models, validation, reports and the static site. make reproduce runs "
                    f"it in two clean local clones and compares exact scientific CSV cells, "
                    f"normalising only run-specific provenance foreign keys to verified "
                    f"source scopes. Audit UUIDs, "
                    f"timestamps and rendered audit footers legitimately differ."
                ),
            ),
            (
                "7 / Human timing and optional video audit",
                (
                    "Human-coded timestamps can be offset from true actions, so operational "
                    "windows must not become sub-second timing claims. The requested "
                    "SportRxiv DOI could not be resolved during verification and is not "
                    "presented as a read paper. A verified primary alternative is "
                    "Synchronization of passes in event and spatiotemporal soccer data "
                    "(Scientific Reports, 2023, doi:10.1038/s41598-023-39616-2), which "
                    "discusses temporal annotation errors. Ten reproducibly selected "
                    "flagged patterns provide fifty actual source-event examples for "
                    "optional licensed-video review. No video review is claimed because no "
                    "match video was supplied."
                ),
            ),
            (
                "8 / Monday workflow, limits and rights",
                (
                    "Select the historical opponent and scope. Check coverage and "
                    "missingness first, then inspect delivery/pressing summaries and the "
                    "validation flags. Open the underlying match/event IDs locally, review "
                    "the candidate clips, and take the one-page brief to the meeting. These "
                    "are review candidates, not current-team predictions. No tracking, "
                    "complete delivery-time attacker counts, marking style or causal press "
                    "escapes are inferred. Code is MIT by owner approval; StatsBomb's "
                    "separate data agreement and OpenFootball's CC0 terms remain distinct. "
                    "This methods note stays a local draft."
                ),
            ),
        ],
    )
    canvas.save()
    reader = PdfReader(path)
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    writer.add_attachment("evidence.json", json.dumps(evidence, indent=2).encode())
    temporary = path.with_suffix(".tmp.pdf")
    with temporary.open("wb") as f:
        writer.write(f)
    temporary.replace(path)
    assert len(PdfReader(path).pages) == 2
    subprocess.run(
        ["pdftoppm", "-r", "120", "-png", str(path), str(folder / "methods-note-draft")],
        check=True,
        capture_output=True,
    )
    audit = config.DERIVED / "stage6/manual_video_audit.csv"
    import shutil

    shutil.copy2(audit, folder / "manual-video-audit.csv")
    handover = [
        "PROJECT HANDOVER",
        "Code licence: MIT. Data rights remain separate.",
        "Live dashboard: https://setpiece-press-miner.vercel.app",
        "Local analyst app: make dash",
        "Complete offline rebuild: make all",
        "Two clean-clone comparison: make reproduce",
        "Scope: 2015/16-2024/25 results; La Liga 2015/16 event models.",
        json.dumps(summary, indent=2),
        (
            "Video audit is optional and has not been performed; actual "
            "UUIDs/recorded times are in manual-video-audit.csv."
        ),
        "No raw StatsBomb event data or this methods draft is published.",
        "See docs/REPRODUCIBILITY.md, docs/LIMITATIONS.md and docs/COMPLETION.md.",
    ]
    (folder / "handover.txt").write_text("\n\n".join(handover) + "\n")
    files = {
        p.name: {"sha256": hashlib.sha256(p.read_bytes()).hexdigest(), "bytes": p.stat().st_size}
        for p in sorted(folder.iterdir())
        if p.is_file()
    }
    (derived / "manifest.json").write_text(
        json.dumps(
            {
                "status": "COMPLETE",
                **identity,
                "files": files,
                "note_pages": 2,
                "publication": "LOCAL_DRAFT_ONLY",
            },
            indent=2,
        )
        + "\n"
    )
    print("Built two-page local methods draft, rendered pages, audit queue and handover.")


if __name__ == "__main__":
    main()
