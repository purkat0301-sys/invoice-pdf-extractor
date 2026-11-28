"""Orchestrate PDF text extraction and document parsing."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

from .invoice import looks_like_invoice, parse_invoice
from .pdf_text import PdfError, read_pdf_text
from .statement import looks_like_statement, parse_statement


class ExtractError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


NO_TEXT_HINT = (
    "This PDF has little or no selectable text (likely a scan or photo). "
    "The lite CLI only reads digital text-layer PDFs. "
    "A hosted OCR/batch version is being published at https://apify.com/forgedatatools "
    "(the Store listing is not public yet)."
)


def extract_bytes(data: bytes, doc_type: str = "auto", password: Optional[str] = None) -> dict:
    try:
        pdf = read_pdf_text(data, password=password)
    except PdfError as exc:
        raise ExtractError(exc.code, exc.message) from exc

    result = {
        "meta": {
            "pages": pdf["pages"],
            "has_text_layer": pdf["has_text_layer"],
            "engine": "invoice-pdf-extractor-lite/0.1.0",
        }
    }
    if not pdf["has_text_layer"]:
        result.update({
            "doc_type": "unknown",
            "error": "no_text_layer",
            "message": NO_TEXT_HINT,
        })
        return result

    text = pdf["text"]
    chosen = doc_type
    if chosen == "auto":
        inv = looks_like_invoice(text)
        stm = looks_like_statement(text)
        if stm > inv and stm >= 3:
            chosen = "bank_statement"
        elif inv >= 3:
            chosen = "invoice"
        else:
            chosen = "invoice" if inv >= stm else "bank_statement"

    if chosen == "bank_statement":
        parsed = parse_statement(text)
    else:
        parsed = parse_invoice(text)
    result.update(parsed)
    return result


def extract_path(path: Union[str, Path], doc_type: str = "auto", password: Optional[str] = None) -> dict:
    data = Path(path).read_bytes()
    result = extract_bytes(data, doc_type=doc_type, password=password)
    result["source"] = str(path)
    return result
