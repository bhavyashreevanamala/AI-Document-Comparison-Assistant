"""PDF validation and page-aware text extraction."""

from __future__ import annotations

import os
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError


DEFAULT_MAX_PDF_MB = 20


class DocumentReadError(ValueError):
    """A safe, user-facing PDF validation or extraction error."""


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int
    text: str


@dataclass(frozen=True)
class ExtractedDocument:
    filename: str
    page_count: int
    pages: list[ExtractedPage]
    character_count: int
    unreadable_pages: list[int]

    @property
    def text(self) -> str:
        """Return readable page text with page labels for traceability."""
        return "\n\n".join(
            f"[Page {page.page_number}]\n{page.text}"
            for page in self.pages
            if page.text
        )


def _max_pdf_bytes() -> int:
    try:
        max_mb = int(os.getenv("MAX_PDF_MB", str(DEFAULT_MAX_PDF_MB)))
    except ValueError:
        max_mb = DEFAULT_MAX_PDF_MB
    return max(1, max_mb) * 1024 * 1024


def extract_pdf(data: bytes, filename: str) -> ExtractedDocument:
    """Validate a PDF and extract readable text while retaining page numbers."""
    if not filename or Path(filename).suffix.lower() != ".pdf":
        raise DocumentReadError("Please choose a PDF file with a .pdf extension.")
    if not data:
        raise DocumentReadError(f"{filename} is empty. Choose a non-empty PDF.")
    if len(data) > _max_pdf_bytes():
        max_mb = _max_pdf_bytes() // (1024 * 1024)
        raise DocumentReadError(
            f"{filename} is larger than the {max_mb} MB limit. Use a smaller PDF."
        )
    if not data.startswith(b"%PDF-"):
        raise DocumentReadError(
            f"{filename} does not appear to be a valid PDF. Please choose another file."
        )

    try:
        reader = PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted and not reader.decrypt(""):
            raise DocumentReadError(
                f"{filename} is password-protected. Upload an unlocked PDF."
            )

        extracted_pages: list[ExtractedPage] = []
        unreadable_pages: list[int] = []
        page_count = len(reader.pages)

        for page_number, page in enumerate(reader.pages, start=1):
            try:
                raw_text = page.extract_text() or ""
            except Exception:
                raw_text = ""
            cleaned_text = "\n".join(
                line.strip() for line in raw_text.splitlines() if line.strip()
            ).strip()
            if cleaned_text:
                extracted_pages.append(
                    ExtractedPage(page_number=page_number, text=cleaned_text)
                )
            else:
                unreadable_pages.append(page_number)

    except DocumentReadError:
        raise
    except (PdfReadError, OSError, ValueError, TypeError) as exc:
        raise DocumentReadError(
            f"{filename} could not be opened as a readable PDF. Try exporting it again."
        ) from exc
    except Exception as exc:
        raise DocumentReadError(
            f"{filename} could not be read. Try exporting it again as a standard PDF."
        ) from exc

    character_count = sum(len(page.text) for page in extracted_pages)
    if not extracted_pages or character_count == 0:
        raise DocumentReadError(
            f"No readable text was found in {filename}. It may be a scanned or image-only "
            "PDF. OCR is not included in this beginner version."
        )

    return ExtractedDocument(
        filename=filename,
        page_count=page_count,
        pages=extracted_pages,
        character_count=character_count,
        unreadable_pages=unreadable_pages,
    )
