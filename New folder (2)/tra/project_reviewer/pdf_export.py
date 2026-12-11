from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def create_review_pdf(result: dict) -> bytes:
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    story = [
        Paragraph("AI-Based Project Report Review", styles["Title"]),
        Paragraph(escape(result.get("filename", "Report")), styles["Heading2"]),
        Paragraph(
            f"Quality score: {result.get('quality_score', 0)} / 100",
            styles["Heading3"],
        ),
        Paragraph(
            f"Issues found: {result.get('issue_count', 0)}",
            styles["Normal"],
        ),
        Spacer(1, 12),
    ]

    for issue in result.get("issues", []):
        story.append(
            Paragraph(
                f"<b>{escape(issue.get('severity', '').upper())}: "
                f"{escape(issue.get('title', ''))}</b>",
                styles["Heading3"],
            )
        )
        story.append(Paragraph(escape(issue.get("description", "")), styles["Normal"]))
        story.append(
            Paragraph(
                f"<b>Suggested fix:</b> {escape(issue.get('suggestion', ''))}",
                styles["Normal"],
            )
        )
        story.append(Spacer(1, 8))

    fact_verification = result.get("fact_verification", [])
    if fact_verification:
        story.append(Paragraph("Fact Verification", styles["Heading2"]))
        table_data = [["Claim", "Label", "Confidence"]]
        for verdict in fact_verification:
            table_data.append(
                [
                    escape(verdict.get("claim", "")[:180]),
                    escape(verdict.get("label", "")),
                    f"{verdict.get('confidence', 0):.0%}",
                ]
            )
        table = Table(table_data, colWidths=[4.6 * inch, 1.2 * inch, 0.8 * inch])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9EAF7")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(table)

    document.build(story)
    return buffer.getvalue()
