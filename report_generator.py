"""Create a downloadable DOCX comparison report."""

from __future__ import annotations

from io import BytesIO
from typing import Iterable

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor

from comparison import ComparisonResult, DocumentEvidence, Finding, KeyDetail


NAVY = RGBColor(29, 67, 105)
MUTED = RGBColor(92, 105, 119)


def _evidence_text(evidence: DocumentEvidence) -> str:
    if evidence.quote.strip().casefold() == "not found in the provided text.":
        return evidence.quote
    page_label = ", ".join(str(number) for number in evidence.pages)
    return f'“{evidence.quote}” (page {page_label})'


def _add_evidence_lines(
    doc: Document, evidence_a: DocumentEvidence, evidence_b: DocumentEvidence
) -> None:
    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(5)
    run = paragraph.add_run("Document A evidence: ")
    run.bold = True
    paragraph.add_run(_evidence_text(evidence_a))

    paragraph = doc.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(10)
    run = paragraph.add_run("Document B evidence: ")
    run.bold = True
    paragraph.add_run(_evidence_text(evidence_b))


def _add_finding(doc: Document, finding: Finding, index: int) -> None:
    paragraph = doc.add_paragraph(style="List Number")
    paragraph.paragraph_format.space_after = Pt(3)
    run = paragraph.add_run(finding.topic)
    run.bold = True
    doc.add_paragraph(finding.description)
    _add_evidence_lines(
        doc, finding.document_a_evidence, finding.document_b_evidence
    )


def _add_key_detail(doc: Document, detail: KeyDetail, index: int) -> None:
    paragraph = doc.add_paragraph(style="List Number")
    paragraph.paragraph_format.space_after = Pt(3)
    run = paragraph.add_run(detail.detail)
    run.bold = True
    doc.add_paragraph(
        f"Document A: {detail.document_a_value}\n"
        f"Document B: {detail.document_b_value}\n"
        f"Comparison: {detail.comparison}"
    )
    _add_evidence_lines(
        doc, detail.document_a_evidence, detail.document_b_evidence
    )


def _add_findings(
    doc: Document, findings: Iterable[Finding], empty_message: str
) -> None:
    findings = list(findings)
    if not findings:
        doc.add_paragraph(empty_message)
        return
    for index, finding in enumerate(findings, start=1):
        _add_finding(doc, finding, index)


def generate_report(
    result: ComparisonResult,
    filename_a: str,
    filename_b: str,
    limitations: Iterable[str] = (),
    mode: str = "LLM comparison",
) -> bytes:
    """Return the complete comparison report as DOCX bytes."""
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.8)
    section.right_margin = Inches(0.8)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor(45, 53, 61)
    normal.paragraph_format.space_after = Pt(6)
    for style_name in ("Heading 1", "Heading 2"):
        style = doc.styles[style_name]
        style.font.name = "Calibri"
        style.font.color.rgb = NAVY
    doc.styles["Heading 1"].font.size = Pt(16)
    doc.styles["Heading 2"].font.size = Pt(12)

    title = doc.add_heading("AI Document Comparison Report", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    subtitle = doc.add_paragraph(
        f"Mode: {mode}. Page-linked evidence is shown where available."
    )
    subtitle.runs[0].font.color.rgb = MUTED

    doc.add_heading("Document A", level=1)
    doc.add_paragraph(f"File: {filename_a}")
    doc.add_paragraph(result.summary_a)

    doc.add_heading("Document B", level=1)
    doc.add_paragraph(f"File: {filename_b}")
    doc.add_paragraph(result.summary_b)

    doc.add_heading("Similarities", level=1)
    _add_findings(
        doc,
        result.similarities,
        "No shared points were returned with source evidence from both documents.",
    )

    doc.add_heading("Differences", level=1)
    _add_findings(
        doc,
        result.differences,
        "No differences were returned with supporting source evidence.",
    )

    doc.add_heading("Key Details Comparison", level=1)
    if result.key_details:
        for index, detail in enumerate(result.key_details, start=1):
            _add_key_detail(doc, detail, index)
    else:
        doc.add_paragraph("No key details were returned for comparison.")

    doc.add_heading("Overall Conclusion", level=1)
    doc.add_paragraph(result.overall_conclusion)

    doc.add_heading("Limitations", level=1)
    limitation_list = list(dict.fromkeys(item.strip() for item in limitations if item.strip()))
    limitation_list.extend(
        item
        for item in result.limitations
        if item.strip() and item.strip() not in limitation_list
    )
    if limitation_list:
        for item in limitation_list:
            doc.add_paragraph(item, style="List Bullet")
    else:
        doc.add_paragraph(
            "No additional limitations were identified from the supplied text. "
            "Text extraction may miss scanned or image-only content; review the source PDFs."
        )

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run(
        "Informational comparison only. Verify important details in the original documents."
    )
    footer_run.font.size = Pt(8)
    footer_run.font.color.rgb = MUTED

    output = BytesIO()
    doc.save(output)
    return output.getvalue()
