"""Downloadable PDF & CSV report exporters (using real DB records only)."""
import csv
from io import BytesIO, StringIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_application_validation_pdf(app_obj, latest_run, initial_run, corrections, banking, payments) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleSS", parent=styles["Heading1"], textColor=colors.HexColor("#354B43"), fontSize=18)
    h2_style = ParagraphStyle("H2SS", parent=styles["Heading2"], textColor=colors.HexColor("#354B43"), fontSize=13, spaceBefore=12)
    body_style = ParagraphStyle("BodySS", parent=styles["BodyText"], textColor=colors.HexColor("#303633"), fontSize=9.5, leading=13)
    note_style = ParagraphStyle("NoteSS", parent=styles["Italic"], textColor=colors.HexColor("#C76B50"), fontSize=8.5, leading=11)

    story = [
        Paragraph("SevaSetu AI — Validation & Readiness Report", title_style),
        Paragraph("Smarter Validation. Better Public Services. | PS-INFRA-03", body_style),
        Spacer(1, 6),
        Paragraph("Disclaimer: AI assists, applicants confirm, and government authorities decide. Readiness score reflects pre-submission checks only — NOT official approval or eligibility.", note_style),
        Spacer(1, 12),
    ]

    meta = [
        ["Reference No", app_obj.reference_no, "Status", app_obj.status.replace("_", " ").title()],
        ["Service", app_obj.service.name_en if app_obj.service else "", "Readiness Score", f"{round(app_obj.readiness_score or 0, 1)} / 100"],
        ["Applicant", app_obj.applicant.full_name if app_obj.applicant else "", "Initial Issues", str(initial_run.total_issues if initial_run else 0)],
        ["Synthetic Demo", "Yes" if app_obj.is_synthetic_demo else "No", "Remaining Issues", str(latest_run.total_issues if latest_run else 0)],
    ]
    t = Table(meta, colWidths=[95, 175, 100, 145])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEEDE7")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#EEEDE7")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#303633")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE5DC")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)

    # Comparison breakdown
    if latest_run:
        story.append(Paragraph("Readiness Breakdown", h2_style))
        import json
        bd = json.loads(latest_run.breakdown_json or "{}")
        bd_rows = [
            ["Component", "Score (%)"],
            ["Application Completeness", str(bd.get("completeness", 0))],
            ["Document Availability", str(bd.get("document_availability", 0))],
            ["Document Readability", str(bd.get("document_readability", 0))],
            ["Information Consistency", str(bd.get("information_consistency", 0))],
            ["Required Validations", str(bd.get("required_validations", 0))],
        ]
        bt = Table(bd_rows, colWidths=[300, 215])
        bt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#354B43")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5DC")),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(bt)

        story.append(Paragraph(f"Remaining Validation Issues ({len(latest_run.issues)})", h2_style))
        if latest_run.issues:
            iss_rows = [["Field", "Severity", "Method", "Rule", "Explanation"]]
            for iss in latest_run.issues[:30]:
                iss_rows.append([
                    iss.field_name,
                    iss.severity.upper(),
                    iss.detection_method,
                    iss.rule_code,
                    Paragraph(iss.explanation_en, body_style),
                ])
            it = Table(iss_rows, colWidths=[80, 52, 78, 95, 210])
            it.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#354B43")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5DC")),
                ("FONTSIZE", (0, 0), (-1, -1), 7.8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(it)
        else:
            story.append(Paragraph("No open validation issues detected in the latest run.", body_style))

    # Applicant-confirmed corrections
    story.append(Paragraph(f"Applicant-Confirmed Corrections ({len(corrections)})", h2_style))
    if corrections:
        c_rows = [["Field", "Action", "Original Value", "Confirmed Value"]]
        for ch in corrections[:25]:
            c_rows.append([ch.field_name, ch.action, str(ch.original_value or ""), str(ch.confirmed_value or "")])
        ct = Table(c_rows, colWidths=[100, 80, 165, 170])
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#303633")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5DC")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(ct)
    else:
        story.append(Paragraph("No manual or AI-assisted corrections recorded yet.", body_style))

    # Banking summary
    if banking:
        story.append(Paragraph("Banking Validation Status (Masked)", h2_style))
        b_rows = [
            ["Account Holder", banking.account_holder_name or ""],
            ["Masked Account", banking.account_number_masked or ""],
            ["IFSC / Bank", f"{banking.ifsc_code or ''} — {banking.bank_name or ''}"],
            ["Basic Format Check", banking.basic_format_status],
            ["Verification Status", f"{banking.verification_status} ({'SIMULATED' if banking.is_simulated_mode else 'SANDBOX PROVIDER'})"],
        ]
        bkt = Table(b_rows, colWidths=[150, 365])
        bkt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EEEDE7")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5DC")),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(bkt)

    # Payments summary
    if payments:
        story.append(Paragraph("Payment Transactions", h2_style))
        p_rows = [["Receipt", "Order ID", "Amount (INR)", "Status", "Mode"]]
        for p in payments:
            p_rows.append([p.receipt_no, p.razorpay_order_id or "", f"INR {p.amount_inr:.2f}", p.status.upper(), "Simulated" if p.is_simulated else "Razorpay Test"])
        pt = Table(p_rows, colWidths=[110, 145, 80, 90, 90])
        pt.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#354B43")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5DC")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(pt)

    doc.build(story)
    return buf.getvalue()


def generate_analytics_csv(stats_rows: list[dict]) -> str:
    buf = StringIO()
    if not stats_rows:
        return "reference_no,service,status,readiness_score,initial_issues,latest_issues,banking_status,created_at\n"
    writer = csv.DictWriter(buf, fieldnames=list(stats_rows[0].keys()))
    writer.writeheader()
    writer.writerows(stats_rows)
    return buf.getvalue()


def generate_analytics_pdf(summary: dict, service_breakdown: list[dict]) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("T", parent=styles["Heading1"], textColor=colors.HexColor("#354B43"), fontSize=18)
    h2_style = ParagraphStyle("H", parent=styles["Heading2"], textColor=colors.HexColor("#354B43"), fontSize=12.5, spaceBefore=12)
    note_style = ParagraphStyle("N", parent=styles["Italic"], textColor=colors.HexColor("#C76B50"), fontSize=8.5)

    story = [
        Paragraph("SevaSetu AI — System Analytics Report", title_style),
        Paragraph("Computed strictly from live database records (no fabricated metrics).", note_style),
        Spacer(1, 10),
    ]
    rows = [["Metric", "Value"]] + [[k.replace("_", " ").title(), str(v)] for k, v in summary.items()]
    t = Table(rows, colWidths=[300, 215])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#354B43")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5DC")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)

    story.append(Paragraph("Service-wise Distribution", h2_style))
    s_rows = [["Service", "Applications", "Avg Readiness", "Open Issues"]]
    for item in service_breakdown:
        s_rows.append([item["service_name"], str(item["count"]), f"{item['avg_readiness']}%", str(item["open_issues"])])
    st = Table(s_rows, colWidths=[240, 90, 95, 90])
    st.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#303633")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE5DC")),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(st)
    doc.build(story)
    return buf.getvalue()
