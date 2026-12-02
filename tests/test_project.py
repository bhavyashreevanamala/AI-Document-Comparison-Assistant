"""Offline tests for PDF extraction, response validation, and DOCX export."""

from io import BytesIO
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from docx import Document
from pypdf import PdfWriter

from comparison import (
    ComparisonServiceError,
    ComparisonValidationError,
    DocumentEvidence,
    Finding,
    KeyDetail,
    ComparisonResult,
    validate_comparison_result,
    validate_input_size,
    compare_documents,
)
from document_reader import DocumentReadError, extract_pdf
from offline_comparison import compare_offline
from report_generator import generate_report


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLES = PROJECT_ROOT / "sample_documents"


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class DocumentReaderTests(unittest.TestCase):
    def test_extracts_sample_pdf_and_page_number(self) -> None:
        data = (SAMPLES / "document_a.pdf").read_bytes()
        document = extract_pdf(data, "document_a.pdf")
        self.assertGreater(document.character_count, 0)
        self.assertEqual(document.page_count, 1)
        self.assertEqual(document.pages[0].page_number, 1)
        self.assertIn("12 weeks", document.text)

    def test_rejects_wrong_extension(self) -> None:
        with self.assertRaisesRegex(DocumentReadError, "PDF file"):
            extract_pdf(b"%PDF-1.4 sample", "notes.txt")

    def test_rejects_empty_file(self) -> None:
        with self.assertRaisesRegex(DocumentReadError, "empty"):
            extract_pdf(b"", "empty.pdf")

    def test_rejects_non_pdf_content(self) -> None:
        with self.assertRaisesRegex(DocumentReadError, "valid PDF"):
            extract_pdf(b"not a pdf", "renamed.pdf")

    def test_rejects_image_only_or_blank_pdf(self) -> None:
        with self.assertRaisesRegex(DocumentReadError, "No readable text"):
            extract_pdf(_blank_pdf_bytes(), "blank.pdf")


class ComparisonValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document_a = extract_pdf(
            (SAMPLES / "document_a.pdf").read_bytes(), "document_a.pdf"
        )
        self.document_b = extract_pdf(
            (SAMPLES / "document_b.pdf").read_bytes(), "document_b.pdf"
        )
        self.result = ComparisonResult(
            summary_a="Document A describes a 12-week internship.",
            summary_b="Document B describes a revised 14-week internship.",
            similarities=[
                Finding(
                    topic="Mentor meetings",
                    description="Both documents schedule a weekly Friday meeting.",
                    document_a_evidence=DocumentEvidence(
                        quote="Mentor meetings take place every Friday.", pages=[1]
                    ),
                    document_b_evidence=DocumentEvidence(
                        quote="Mentor meetings continue every Friday.", pages=[1]
                    ),
                )
            ],
            differences=[
                Finding(
                    topic="Programme duration",
                    description="The duration increased from 12 to 14 weeks.",
                    document_a_evidence=DocumentEvidence(
                        quote="The internship lasts 12 weeks.", pages=[1]
                    ),
                    document_b_evidence=DocumentEvidence(
                        quote="The internship lasts 14 weeks.", pages=[1]
                    ),
                )
            ],
            key_details=[
                KeyDetail(
                    detail="Monthly stipend",
                    document_a_value="INR 10,000 per month",
                    document_b_value="INR 12,500 per month",
                    comparison="The monthly stipend increased.",
                    document_a_evidence=DocumentEvidence(
                        quote="The stipend is INR 10,000 per month.", pages=[1]
                    ),
                    document_b_evidence=DocumentEvidence(
                        quote="The stipend is INR 12,500 per month.", pages=[1]
                    ),
                )
            ],
            overall_conclusion="Document B contains several programme updates.",
            limitations=[],
        )

    def test_validates_exact_page_quotes(self) -> None:
        validated = validate_comparison_result(
            self.result, self.document_a, self.document_b
        )
        self.assertEqual(validated, self.result)

    def test_rejects_quote_not_present_in_source(self) -> None:
        self.result.differences[0].document_a_evidence.quote = (
            "The internship lasts 20 weeks."
        )
        with self.assertRaisesRegex(ComparisonValidationError, "does not match"):
            validate_comparison_result(
                self.result, self.document_a, self.document_b
            )

    def test_rejects_similarity_without_evidence_from_both_documents(self) -> None:
        self.result.similarities[0].document_b_evidence = DocumentEvidence(
            quote="Not found in the provided text.", pages=[]
        )
        with self.assertRaisesRegex(ComparisonValidationError, "Similarity 1"):
            validate_comparison_result(
                self.result, self.document_a, self.document_b
            )


class OfflineComparisonTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document_a = extract_pdf(
            (SAMPLES / "document_a.pdf").read_bytes(), "document_a.pdf"
        )
        self.document_b = extract_pdf(
            (SAMPLES / "document_b.pdf").read_bytes(), "document_b.pdf"
        )

    def test_offline_comparison_returns_page_cited_results(self) -> None:
        result = compare_offline(self.document_a, self.document_b)
        self.assertTrue(result.similarities)
        self.assertTrue(result.differences)
        self.assertTrue(result.key_details)
        self.assertIn("No AI model was used", " ".join(result.limitations))
        self.assertTrue(result.similarities[0].document_a_evidence.pages)

    def test_gemini_requests_are_disabled_by_default(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ComparisonServiceError, "disabled"):
                compare_documents(self.document_a, self.document_b)

    def test_enabled_gemini_path_still_requires_a_key_before_network_access(self) -> None:
        with patch.dict(
            os.environ,
            {"GEMINI_API_ENABLED": "true", "GEMINI_API_KEY": ""},
            clear=True,
        ):
            with self.assertRaisesRegex(ComparisonServiceError, "API key is missing"):
                compare_documents(self.document_a, self.document_b)

    def test_oversized_comparisons_stop_with_a_clear_message(self) -> None:
        with patch.dict(os.environ, {"MAX_COMPARISON_CHARS": "1"}, clear=False):
            with self.assertRaisesRegex(ComparisonServiceError, "character limit"):
                validate_input_size(self.document_a, self.document_b)


class ReportTests(unittest.TestCase):
    def test_docx_contains_required_report_sections(self) -> None:
        document_a = extract_pdf(
            (SAMPLES / "document_a.pdf").read_bytes(), "document_a.pdf"
        )
        document_b = extract_pdf(
            (SAMPLES / "document_b.pdf").read_bytes(), "document_b.pdf"
        )
        result = ComparisonResult(
            summary_a="Summary A",
            summary_b="Summary B",
            similarities=[],
            differences=[],
            key_details=[],
            overall_conclusion="Main changes are described here.",
            limitations=[],
        )
        data = generate_report(
            result,
            document_a.filename,
            document_b.filename,
            ["A test limitation."],
        )
        exported = Document(BytesIO(data))
        paragraphs = "\n".join(item.text for item in exported.paragraphs)
        for required_heading in (
            "Document A",
            "Document B",
            "Similarities",
            "Differences",
            "Key Details Comparison",
            "Overall Conclusion",
            "Limitations",
        ):
            self.assertIn(required_heading, paragraphs)
        self.assertIn("A test limitation.", paragraphs)


if __name__ == "__main__":
    unittest.main()
