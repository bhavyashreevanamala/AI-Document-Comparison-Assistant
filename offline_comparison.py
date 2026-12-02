"""Transparent offline comparison for running the project without an LLM."""

from __future__ import annotations

import re

from comparison import (
    ComparisonResult,
    DocumentEvidence,
    Finding,
    KeyDetail,
    validate_comparison_result,
)
from document_reader import ExtractedDocument, ExtractedPage


NOT_FOUND = "Not found in the provided text."
KEY_LABEL_WORDS = (
    "date",
    "period",
    "duration",
    "eligib",
    "stipend",
    "pay",
    "attendance",
    "deadline",
    "due",
    "amount",
    "price",
    "requirement",
    "work arrangement",
    "mode",
    "location",
    "project",
    "published",
    "start",
    "end",
    "schedule",
    "frequency",
    "term",
    "fee",
    "name",
)


def _normalize(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", text.casefold(), flags=re.UNICODE))


def _sentences(document: ExtractedDocument) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    for page in document.pages:
        joined = " ".join(line.strip() for line in page.text.splitlines() if line.strip())
        for candidate in re.split(r"(?<=[.!?])\s+", joined):
            sentence = candidate.strip(" \t\r\n•-")
            if len(_normalize(sentence).split()) >= 4:
                found.append((sentence, page.page_number))
    return found


def _labelled_sections(document: ExtractedDocument) -> dict[str, tuple[str, int]]:
    sections: dict[str, tuple[str, int]] = {}
    for page in document.pages:
        current_label: str | None = None
        current_parts: list[str] = []

        def save_current() -> None:
            if current_label and current_parts:
                value = " ".join(part.strip() for part in current_parts if part.strip())
                sections[current_label.casefold()] = (
                    f"{current_label}: {value}",
                    page.page_number,
                )

        for line in page.text.splitlines():
            match = re.match(r"^\s*([^:]{2,55}):\s*(.*?)\s*$", line)
            if match:
                save_current()
                current_label = match.group(1).strip()
                current_parts = [match.group(2).strip()]
            elif current_label and line.strip():
                current_parts.append(line.strip())
        save_current()
    return sections


def _is_key_label(label: str) -> bool:
    normalized = label.casefold()
    return any(word in normalized for word in KEY_LABEL_WORDS)


def _evidence(quote: str, page_number: int | None) -> DocumentEvidence:
    if page_number is None:
        return DocumentEvidence(quote=NOT_FOUND, pages=[])
    return DocumentEvidence(quote=quote, pages=[page_number])


def _summary(document: ExtractedDocument, sentences: list[tuple[str, int]]) -> str:
    useful = [
        sentence
        for sentence, _ in sentences
        if "fictional sample for testing" not in sentence.casefold()
        and sentence.casefold() != "ai engineering internship programme guidelines"
    ]
    excerpt = " ".join(useful[:3]) or "No summary text was extracted."
    return f"Offline summary (first extracted statements): {excerpt}"


def compare_offline(
    document_a: ExtractedDocument, document_b: ExtractedDocument
) -> ComparisonResult:
    """Compare exact sentence text and simple labeled fields; no model is called."""
    sentences_a = _sentences(document_a)
    sentences_b = _sentences(document_b)
    normalized_a = {_normalize(text) for text, _ in sentences_a}
    normalized_b = {_normalize(text) for text, _ in sentences_b}

    first_page_a: dict[str, tuple[str, int]] = {}
    first_page_b: dict[str, tuple[str, int]] = {}
    for sentence, page_number in sentences_a:
        first_page_a.setdefault(_normalize(sentence), (sentence, page_number))
    for sentence, page_number in sentences_b:
        first_page_b.setdefault(_normalize(sentence), (sentence, page_number))

    similarities: list[Finding] = []
    for normalized, (sentence_a, page_a) in first_page_a.items():
        if normalized in first_page_b:
            sentence_b, page_b = first_page_b[normalized]
            similarities.append(
                Finding(
                    topic="Exact shared text",
                    description="This sentence appears in both documents with matching wording.",
                    document_a_evidence=_evidence(sentence_a, page_a),
                    document_b_evidence=_evidence(sentence_b, page_b),
                )
            )
            if len(similarities) >= 12:
                break

    differences: list[Finding] = []
    for normalized, (sentence, page_number) in first_page_a.items():
        if normalized not in normalized_b:
            differences.append(
                Finding(
                    topic="Text unique to Document A",
                    description=(
                        "This sentence appears in Document A and was not found verbatim "
                        "in Document B."
                    ),
                    document_a_evidence=_evidence(sentence, page_number),
                    document_b_evidence=_evidence(NOT_FOUND, None),
                )
            )
            if len(differences) >= 20:
                break
    for normalized, (sentence, page_number) in first_page_b.items():
        if normalized not in normalized_a:
            differences.append(
                Finding(
                    topic="Text unique to Document B",
                    description=(
                        "This sentence appears in Document B and was not found verbatim "
                        "in Document A."
                    ),
                    document_a_evidence=_evidence(NOT_FOUND, None),
                    document_b_evidence=_evidence(sentence, page_number),
                )
            )
            if len(differences) >= 20:
                break

    sections_a = _labelled_sections(document_a)
    sections_b = _labelled_sections(document_b)
    key_details: list[KeyDetail] = []
    labels = list(dict.fromkeys([*sections_a, *sections_b]))
    for label in labels:
        if not _is_key_label(label):
            continue
        item_a = sections_a.get(label)
        item_b = sections_b.get(label)
        quote_a, page_a = item_a if item_a else (NOT_FOUND, None)
        quote_b, page_b = item_b if item_b else (NOT_FOUND, None)
        value_a = quote_a.split(":", 1)[1].strip() if item_a else NOT_FOUND
        value_b = quote_b.split(":", 1)[1].strip() if item_b else NOT_FOUND
        if not item_a or not item_b:
            comparison = "This labeled detail appears in only one document."
        elif _normalize(value_a) == _normalize(value_b):
            comparison = "The extracted values match exactly."
        else:
            comparison = (
                "The extracted values differ. Review both quotes for the specific change."
            )
        key_details.append(
            KeyDetail(
                detail=label.replace("_", " ").title(),
                document_a_value=value_a,
                document_b_value=value_b,
                comparison=comparison,
                document_a_evidence=_evidence(quote_a, page_a),
                document_b_evidence=_evidence(quote_b, page_b),
            )
        )
        if len(key_details) >= 20:
            break

    only_a = sum(1 for text, _ in sentences_a if _normalize(text) not in normalized_b)
    only_b = sum(1 for text, _ in sentences_b if _normalize(text) not in normalized_a)
    conclusion = (
        f"Offline text comparison found {len(similarities)} sentence(s) with matching "
        f"wording, {only_a} sentence(s) in Document A not found verbatim in Document B, "
        f"and {only_b} sentence(s) in Document B not found verbatim in Document A. "
        "It does not infer whether differently worded statements mean the same thing."
    )
    result = ComparisonResult(
        summary_a=_summary(document_a, sentences_a),
        summary_b=_summary(document_b, sentences_b),
        similarities=similarities,
        differences=differences,
        key_details=key_details,
        overall_conclusion=conclusion,
        limitations=[
            "Offline mode uses exact sentence matches and simple labeled-field checks; "
            "it does not detect paraphrases or understand context.",
            "No AI model was used for this comparison.",
        ],
    )
    return validate_comparison_result(result, document_a, document_b)
