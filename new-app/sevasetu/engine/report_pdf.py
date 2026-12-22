"""Professional PDF Validation Report Generator using ReportLab."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


NAVY = colors.HexColor("#0f2544")
INDIGO = colors.HexColor("#1e3a8a")
TEAL = colors.HexColor("#0d9488")
LIGHT_BG = colors.HexColor("#f1f5f9")
RED = colors.HexColor("#b91c1c")
AMBER = colors.HexColor("#b45309")
GREEN = colors.HexColor("#15803d")

DISCLAIMER = (
    "This report is an automated pre-submission validation assessment. "
    "It does not represent official government approval or guarantee application acceptance."
)


def generate_validation_pdf(application, session, report_number: str, output_path: str) -> str:
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("Title", parent=styles["Heading1"], textColor=NAVY, fontSize=18, spaceAfter=4)
    sub_style = ParagraphStyle("Sub", parent=styles["Normal"], textColor=TEAL, fontSize=9.5, spaceAfter=10)
    h2_style = ParagraphStyle("H2", parent=styles["Heading2"], textColor=INDIGO, fontSize=12, spaceBefore=12, spaceAfter=5)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=8.5, leading=11)
    small = ParagraphStyle("Small", parent=styles["Normal"], fontSize=7.5, textColor=colors.HexColor("#475569"), leading=10)

    story = []
    story.append(Paragraph("SevaSetu AI — Pre-Submission Validation Report", title_style))
    story.append(Paragraph("Smarter Validation. Better Applications. Zero Avoidable Errors.", sub_style))

    # Metadata box
    meta_rows = [
        ["Report Number", report_number, "Application Ref", application.reference_number],
        ["Selected Service", application.service.name, "Rule Version", f"v{session.rule_version_number}"],
        ["Validation Date", session.created_at.strftime("%Y-%m-%d %H:%M UTC"), "Readiness Score", f"{session.readiness_score}/100 ({session.readiness_category})"],
    ]
    meta_tbl = Table(meta_rows, colWidths=[32 * mm, 57 * mm, 32 * mm, 57 * mm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
        ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 8))

    # Score breakdown
    story.append(Paragraph("1. Application Readiness Score Breakdown", h2_style))
    breakdown = session.score_breakdown_json or {}
    deductions = breakdown.get("deductions", [])
    if deductions:
        d_rows = [["Category", "Count", "Points", "Details"]]
        for d in deductions:
            d_rows.append([d.get("category", ""), str(d.get("count", 0)), str(d.get("points", 0)), Paragraph(str(d.get("reason", "")), small)])
        dt = Table(d_rows, colWidths=[48 * mm, 14 * mm, 16 * mm, 100 * mm])
        dt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.8),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(dt)
    else:
        story.append(Paragraph("No point deductions — all evaluated checks passed cleanly.", body))

    # Field validation results
    story.append(Paragraph("2. Issues & Field Validation Summary", h2_style))
    non_valid = [r for r in session.results if r.status != "valid"]
    if non_valid:
        v_rows = [["Severity", "Status", "Issue", "Recommended Action"]]
        for r in non_valid:
            v_rows.append([
                r.severity.upper(),
                r.status.upper(),
                Paragraph(f"<b>{r.title}</b><br/>{r.message}", small),
                Paragraph(r.recommended_action or "", small),
            ])
        vt = Table(v_rows, colWidths=[20 * mm, 20 * mm, 78 * mm, 60 * mm])
        vt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(vt)
    else:
        story.append(Paragraph("No missing fields, format failures, or critical errors detected.", body))

    # Document quality
    story.append(Paragraph("3. Uploaded Document Quality", h2_style))
    if application.documents:
        q_rows = [["Document", "Format", "Quality", "OCR Engine", "Confidence"]]
        for d in application.documents:
            q_rows.append([
                Paragraph(f"{d.doc_type.replace('_', ' ').title()}<br/>{d.original_filename}", small),
                d.mime_type.split("/")[-1].upper(),
                f"{d.quality_status.upper()} ({d.quality_score or 0})",
                d.ocr_engine or "n/a",
                f"{d.ocr_confidence or 0}%",
            ])
        qt = Table(q_rows, colWidths=[68 * mm, 18 * mm, 34 * mm, 34 * mm, 24 * mm])
        qt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(qt)
    else:
        story.append(Paragraph("No supporting documents uploaded yet.", body))

    # Cross-document comparisons
    story.append(Paragraph("4. Semantic Field Comparisons (Manual vs Document & Cross-Document)", h2_style))
    if session.comparisons:
        c_rows = [["Canonical Field", "Source A", "Source B", "Result"]]
        for c in session.comparisons:
            c_rows.append([
                Paragraph(f"{c.canonical_key}<br/><i>v{c.alias_version}</i>", small),
                Paragraph(f"<b>{c.source_a_name}</b><br/>{c.source_a_label}: {c.source_a_value}", small),
                Paragraph(f"<b>{c.source_b_name}</b><br/>{c.source_b_label}: {c.source_b_value}", small),
                c.result.upper(),
            ])
        ct = Table(c_rows, colWidths=[30 * mm, 64 * mm, 64 * mm, 20 * mm])
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ct)
    else:
        story.append(Paragraph("No cross-document comparisons executed yet.", body))

    # Correction history
    story.append(Paragraph("5. Correction History (User-Controlled Decisions)", h2_style))
    if application.correction_history:
        h_rows = [["Field", "Previous", "Updated", "Decision", "Timestamp"]]
        for h in application.correction_history[:15]:
            h_rows.append([
                h.field_key,
                str(h.previous_value or ""),
                str(h.updated_value or ""),
                h.decision.upper(),
                h.created_at.strftime("%Y-%m-%d %H:%M"),
            ])
        ht = Table(h_rows, colWidths=[30 * mm, 42 * mm, 42 * mm, 28 * mm, 36 * mm])
        ht.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.3),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ht)
    else:
        story.append(Paragraph("No correction decisions recorded yet.", body))

    story.append(Spacer(1, 12))
    disc_tbl = Table([[Paragraph(f"<b>IMPORTANT DISCLAIMER:</b> {DISCLAIMER}", small)]], colWidths=[178 * mm])
    disc_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.6, TEAL),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(disc_tbl)

    doc.build(story)
    return output_path
