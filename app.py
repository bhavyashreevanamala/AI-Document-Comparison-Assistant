"""Streamlit interface for the AI Document Comparison Assistant."""

from __future__ import annotations

import hashlib
import os
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from comparison import (
    ComparisonResult,
    ComparisonServiceError,
    compare_documents,
    validate_input_size,
)
from document_reader import DocumentReadError, ExtractedDocument, extract_pdf
from offline_comparison import compare_offline
from report_generator import generate_report


load_dotenv()
st.set_page_config(
    page_title="AI Document Comparison Assistant",
    page_icon="📄",
    layout="wide",
)


def _init_state() -> None:
    st.session_state.setdefault("upload_version", 0)
    st.session_state.setdefault("comparison_fingerprint", None)
    st.session_state.setdefault("comparison_bundle", None)


def _clear_comparison() -> None:
    st.session_state["comparison_bundle"] = None
    st.session_state["comparison_fingerprint"] = None
    st.session_state["upload_version"] += 1


def _fingerprint(upload_a: Any, upload_b: Any) -> str:
    digest = hashlib.sha256()
    for uploaded in (upload_a, upload_b):
        if uploaded is None:
            digest.update(b"<missing>")
        else:
            digest.update(uploaded.name.encode("utf-8", errors="replace"))
            digest.update(uploaded.getvalue())
    return digest.hexdigest()


def _read_upload(uploaded: Any) -> tuple[ExtractedDocument | None, str | None]:
    if uploaded is None:
        return None, None
    try:
        return extract_pdf(uploaded.getvalue(), uploaded.name), None
    except DocumentReadError as exc:
        return None, str(exc)


def _format_evidence(quote: str, pages: list[int]) -> str:
    if quote.strip().casefold() == "not found in the provided text.":
        return quote
    page_label = ", ".join(str(number) for number in pages)
    return f"“{quote}”  ·  Page {page_label}"


def _render_finding(title: str, description: str, evidence_a: Any, evidence_b: Any) -> None:
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.write(description)
        col_a, col_b = st.columns(2)
        with col_a:
            st.caption("Document A")
            st.write(_format_evidence(evidence_a.quote, evidence_a.pages))
        with col_b:
            st.caption("Document B")
            st.write(_format_evidence(evidence_b.quote, evidence_b.pages))


def _build_limitations(
    result: ComparisonResult,
    document_a: ExtractedDocument,
    document_b: ExtractedDocument,
) -> list[str]:
    limitations: list[str] = []
    for label, document in (("Document A", document_a), ("Document B", document_b)):
        if document.unreadable_pages:
            pages = ", ".join(str(number) for number in document.unreadable_pages)
            limitations.append(
                f"{label} ({document.filename}) had no readable text on page(s) {pages}; "
                "those pages were excluded from the comparison."
            )
    limitations.extend(result.limitations)
    limitations.append(
        "This tool compares extracted text. It may miss context or extraction errors; "
        "verify important points in the original PDFs."
    )
    limitations.append(
        "The comparison is informational and does not decide legal safety, compliance, "
        "or equivalence."
    )
    return list(dict.fromkeys(item.strip() for item in limitations if item.strip()))


def _show_preview(
    label: str,
    uploaded: Any,
    document: ExtractedDocument | None,
    error: str | None,
) -> None:
    if uploaded is None:
        st.caption("Choose a PDF to see its file name and text preview.")
        return
    if error:
        st.error(error)
        return
    if document is None:
        return

    st.success(
        f"{document.filename}  ·  {document.page_count} page(s)  ·  "
        f"{document.character_count:,} readable characters"
    )
    if document.unreadable_pages:
        page_list = ", ".join(str(number) for number in document.unreadable_pages)
        st.warning(
            f"{label} has no readable text on page(s) {page_list}. "
            "Those pages will be listed as a limitation."
        )
    with st.expander(f"Preview {label} extracted text"):
        preview = document.text[:1_500]
        if document.character_count > len(preview):
            preview += "\n\n[Preview shortened. The full readable text will be compared.]"
        st.code(preview, language="text")


def _show_report(bundle: dict[str, Any]) -> None:
    result: ComparisonResult = bundle["result"]
    st.caption(f"Comparison mode: {bundle['mode']}")
    tabs = st.tabs(
        [
            "Summary A",
            "Summary B",
            "Similarities",
            "Differences",
            "Key Details",
            "Conclusion",
            "Limitations",
        ]
    )

    with tabs[0]:
        st.subheader("Document A")
        st.caption(bundle["filename_a"])
        st.write(result.summary_a)

    with tabs[1]:
        st.subheader("Document B")
        st.caption(bundle["filename_b"])
        st.write(result.summary_b)

    with tabs[2]:
        if not result.similarities:
            st.info("No shared points were returned with evidence from both documents.")
        for finding in result.similarities:
            _render_finding(
                finding.topic,
                finding.description,
                finding.document_a_evidence,
                finding.document_b_evidence,
            )

    with tabs[3]:
        if not result.differences:
            st.info("No differences were returned with supporting source evidence.")
        for finding in result.differences:
            _render_finding(
                finding.topic,
                finding.description,
                finding.document_a_evidence,
                finding.document_b_evidence,
            )

    with tabs[4]:
        if not result.key_details:
            st.info("No key details were returned for comparison.")
        for detail in result.key_details:
            with st.container(border=True):
                st.markdown(f"**{detail.detail}**")
                col_a, col_b = st.columns(2)
                with col_a:
                    st.caption("Document A")
                    st.write(detail.document_a_value)
                    st.caption(
                        _format_evidence(
                            detail.document_a_evidence.quote,
                            detail.document_a_evidence.pages,
                        )
                    )
                with col_b:
                    st.caption("Document B")
                    st.write(detail.document_b_value)
                    st.caption(
                        _format_evidence(
                            detail.document_b_evidence.quote,
                            detail.document_b_evidence.pages,
                        )
                    )
                st.write(detail.comparison)

    with tabs[5]:
        st.subheader("Overall Conclusion")
        st.write(result.overall_conclusion)

    with tabs[6]:
        for limitation in bundle["limitations"]:
            st.markdown(f"- {limitation}")

    st.download_button(
        "Download Comparison Report (.docx)",
        data=bundle["report_bytes"],
        file_name="document_comparison_report.docx",
        mime=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        type="primary",
        use_container_width=True,
    )


_init_state()
st.title("AI Document Comparison Assistant")
st.write(
    "Compare two text-based PDFs, review their summaries and changes, and download "
    "a report with page-linked evidence."
)
st.caption(
    "Useful for comparing syllabi, policies, project requirements, manuals, and similar documents."
)

gemini_enabled = os.getenv("GEMINI_API_ENABLED", "false").strip().casefold() == "true"
if not gemini_enabled:
    st.info(
        "Offline mode is active. It compares exact sentences and labeled details without "
        "an AI model. Live Gemini requests are disabled in this student project because "
        "Google's current terms require API users to be 18+ and prohibit API clients "
        "directed to or likely accessed by under-18s."
    )
elif not os.getenv("GEMINI_API_KEY", "").strip():
    st.warning(
        "The Gemini integration is enabled but no API key is available. An eligible "
        "adult supervisor must review the current terms and manage any adult-only demo."
    )

version = st.session_state["upload_version"]
col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Document A")
    upload_a = st.file_uploader(
        "Upload the first PDF",
        type=["pdf"],
        key=f"document_a_{version}",
        help="Choose a text-based PDF. The maximum file size is set in the .env file.",
    )
with col_b:
    st.subheader("Document B")
    upload_b = st.file_uploader(
        "Upload the second PDF",
        type=["pdf"],
        key=f"document_b_{version}",
        help="Choose a text-based PDF. The maximum file size is set in the .env file.",
    )

current_fingerprint = _fingerprint(upload_a, upload_b)
previous_fingerprint = st.session_state.get("comparison_fingerprint")
if (
    st.session_state.get("comparison_bundle") is not None
    and previous_fingerprint != current_fingerprint
):
    st.session_state["comparison_bundle"] = None

document_a, error_a = _read_upload(upload_a)
document_b, error_b = _read_upload(upload_b)
preview_a, preview_b = st.columns(2)
with preview_a:
    _show_preview("Document A", upload_a, document_a, error_a)
with preview_b:
    _show_preview("Document B", upload_b, document_b, error_b)

left, right = st.columns([1, 1])
with left:
    compare_clicked = st.button(
        "Compare Documents",
        type="primary",
        use_container_width=True,
    )
with right:
    st.button(
        "Clear and compare again",
        on_click=_clear_comparison,
        use_container_width=True,
    )

if compare_clicked:
    if upload_a is None or upload_b is None:
        st.error("Upload both Document A and Document B before comparing.")
    elif error_a or error_b or document_a is None or document_b is None:
        st.error("Fix the PDF validation message above, then retry the comparison.")
    else:
        try:
            with st.spinner(
                "Comparing the documents..."
            ):
                validate_input_size(document_a, document_b)
                if gemini_enabled:
                    result = compare_documents(document_a, document_b)
                    mode = "Gemini API (adult-supervised configuration)"
                else:
                    result = compare_offline(document_a, document_b)
                    mode = "Offline text comparison (no AI model)"
                limitations = _build_limitations(result, document_a, document_b)
                report_bytes = generate_report(
                    result,
                    filename_a=document_a.filename,
                    filename_b=document_b.filename,
                    limitations=limitations,
                    mode=mode,
                )
            st.session_state["comparison_bundle"] = {
                "result": result,
                "filename_a": document_a.filename,
                "filename_b": document_b.filename,
                "limitations": limitations,
                "report_bytes": report_bytes,
                "mode": mode,
            }
            st.session_state["comparison_fingerprint"] = current_fingerprint
            st.success("Comparison complete.")
        except ComparisonServiceError as exc:
            st.error(str(exc))
        except Exception:
            st.error(
                "The report could not be prepared. Check the PDFs and try again. "
                "If the issue continues, review the setup steps in README.md."
            )

bundle = st.session_state.get("comparison_bundle")
if bundle is not None:
    st.divider()
    st.header("Comparison Results")
    _show_report(bundle)

st.divider()
if gemini_enabled:
    st.caption(
        "Privacy note: if a permitted Gemini configuration is active, extracted PDF text "
        "is sent to Google. Use documents you are allowed to share and check the current "
        "provider data terms before uploading sensitive material."
    )
else:
    st.caption(
        "Offline mode keeps PDF text in this app process and does not send it to an AI provider."
    )
st.caption(
    "Scanned or image-only pages are not read because OCR is not included. "
    "Always verify important points in the original PDFs."
)
