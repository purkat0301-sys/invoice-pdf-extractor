"""Pull plain text from a digital (text-layer) PDF."""

from __future__ import annotations

from io import BytesIO
from typing import Optional

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError


class PdfError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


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
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    text = "\n".join(pages).strip()
    chars = sum(1 for ch in text if ch.isalpha() or ch.isdigit())
    return {
        "pages": len(reader.pages),
        "text": text,
        "has_text_layer": chars >= 40,
    }
