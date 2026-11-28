"""Pull text from a digital (text-layer) PDF, keeping the column layout."""

from __future__ import annotations

import re
from io import BytesIO
from typing import Optional

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError


class PdfError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _plain_text(page) -> str:
    try:
        return page.extract_text() or ""
    except Exception:
        return ""


def _page_text(page) -> str:
    """Layout-mode text (columns separated by spaces); plain mode as a fallback."""
    try:
        text = page.extract_text(extraction_mode="layout") or ""
    except Exception:
        text = ""
    if not text.strip():
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
    # drop blank runs that layout mode inserts between rows
    return re.sub(r"\n\s*\n+", "\n", text)


def read_pdf_text(data: bytes, password: Optional[str] = None) -> dict:
    try:
        reader = PdfReader(BytesIO(data))
    except PdfReadError as exc:
        raise PdfError("invalid_pdf", f"Could not read PDF: {exc}") from exc

    if reader.is_encrypted:
        ok = False
        try:
            ok = bool(reader.decrypt(password or ""))
        except FileNotDecryptedError as exc:
            raise PdfError("password_required", "PDF is encrypted. Pass --password.") from exc
        if not ok:
            raise PdfError("password_required", "PDF is encrypted. Pass --password.")

    pages = []
    plain = []
    for page in reader.pages:
        pages.append(_page_text(page))
        plain.append(_plain_text(page))
    text = "\n".join(pages).strip()
    chars = sum(1 for ch in text if ch.isalpha() or ch.isdigit())
    return {
        "pages": len(reader.pages),
        "text": text,
        "plain_text": "\n".join(plain).strip(),
        "has_text_layer": chars >= 40,
    }
