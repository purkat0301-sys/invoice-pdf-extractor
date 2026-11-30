"""Orchestrate PDF text extraction and document parsing."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from . import __version__
from .embedded_xml import compare, read_embedded_invoice
from .invoice import STATUS_MISMATCH, looks_like_invoice, parse_invoice
from .pdf_text import PdfError, read_pdf_text
from .statement import has_statement_marker, looks_like_statement, parse_statement, strong_statement_title


class ExtractError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


NO_TEXT_HINT = (
    "This PDF has little or no selectable text (likely a scan or photo). "
    "This tool only reads digital text-layer PDFs; run OCR first (for example ocrmypdf) and try again."
)


def classify(text: str) -> str:
    """Pick invoice or bank_statement.

    An IBAN or the words debit/credit appear on many invoices, so a document is only
    treated as a bank statement when it carries an explicit statement marker (for example
    "bank statement", "opening balance", "выписка") and scores higher than as an invoice.
    """
    inv = looks_like_invoice(text)
    stm = looks_like_statement(text)
    # A clear statement title at the top wins even if a booking line later says "Rechnung" or "factuur".
    if strong_statement_title(text):
        return "bank_statement"
    if has_statement_marker(text) and stm > inv:
        return "bank_statement"
    return "invoice"


def extract_bytes(data: bytes, doc_type: str = "auto", password: Optional[str] = None) -> dict:
    try:
        pdf = read_pdf_text(data, password=password)
    except PdfError as exc:
        raise ExtractError(exc.code, exc.message) from exc

    result = {
        "meta": {
            "pages": pdf["pages"],
            "has_text_layer": pdf["has_text_layer"],
            "engine": f"invoice-pdf-extractor/{__version__}",
        }
    }
    if not pdf["has_text_layer"]:
        result.update({
            "doc_type": "unknown",
            "status": "error",
            "error": "no_text_layer",
            "message": NO_TEXT_HINT,
        })
        return result

    text = pdf["text"]
    chosen = doc_type
    if chosen == "auto":
        chosen = classify(text)

    if chosen == "bank_statement":
        # layout text for the column-aware reader; plain text for the fallback line reader
        parsed = parse_statement(text, pdf["plain_text"] or None)
    else:
        parsed = parse_invoice(text)
        xml = read_embedded_invoice(data, password=password)
        if xml:
            parsed["embedded_xml"] = {k: xml.get(k) for k in ("format", "file", "invoice_no", "invoice_date", "currency", "total", "subtotal", "type_code")}
            diff = compare(parsed, xml)
            if diff:
                parsed["xml_mismatch"] = diff
                parsed["status"] = STATUS_MISMATCH
                parsed["validation_ok"] = False
                parsed["validation_issues"] = [
                    f"embedded {xml['format']} XML disagrees with the printed page on {field}: page={v['page']!r}, xml={v['xml']!r}"
                    for field, v in diff.items()] + list(parsed.get("validation_issues") or [])
    result.update(parsed)
    return result


def extract_path(path: Union[str, Path], doc_type: str = "auto", password: Optional[str] = None) -> dict:
    data = Path(path).read_bytes()
    result = extract_bytes(data, doc_type=doc_type, password=password)
    result["source"] = str(path)
    return result
