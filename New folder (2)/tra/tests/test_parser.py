from docx import Document

from project_reviewer.parser import parse_document


def test_parse_docx_extracts_text_tables_and_captions():
    document = Document()
    document.add_heading("Abstract", level=1)
    document.add_paragraph("The system achieved 92% accuracy.")
    document.add_paragraph("Figure 1. Review pipeline")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Accuracy"
    table.cell(1, 1).text = "92%"

    from io import BytesIO

    stream = BytesIO()
    document.save(stream)

    parsed = parse_document(stream.getvalue(), "report.docx")

    assert "The system achieved 92% accuracy." in parsed.text
    assert parsed.tables[0][1][1] == "92%"
    assert "Figure 1. Review pipeline" in parsed.captions
    assert parsed.pages
