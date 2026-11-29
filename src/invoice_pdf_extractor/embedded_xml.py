"""Read the e-invoice XML embedded in a hybrid PDF (ZUGFeRD / Factur-X CII, or UBL) and compare it
with what was read from the printed page.

The XML and the page are supposed to say the same thing, but sample files and real invoices sometimes
disagree. When they do, the document must not be reported as "ok": the caller gets status MISMATCH and
both values.
"""
from __future__ import annotations

import re
from io import BytesIO
from typing import Optional
from xml.etree import ElementTree as ET

KEY_FIELDS = ("invoice_no", "invoice_date", "currency", "total", "subtotal")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _all(el, name):
    return [e for e in el.iter() if _local(e.tag) == name] if el is not None else []


def _first(el, name):
    found = _all(el, name)
    return found[0] if found else None


def _text(el) -> Optional[str]:
    return (el.text or "").strip() or None if el is not None else None


def _num(s: Optional[str]) -> Optional[float]:
    try:
        return float(s) if s is not None else None
    except ValueError:
        return None


def parse_invoice_xml(data: bytes) -> Optional[dict]:
    """Key fields from a CII (ZUGFeRD / Factur-X) or UBL invoice; None if it is neither."""
    if b"<!DOCTYPE" in data[:4096] or b"<!ENTITY" in data[:4096]:
        return None  # no DTDs or entities in e-invoices; refuse instead of expanding them
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    kind = _local(root.tag)
    if kind in ("CrossIndustryInvoice", "CrossIndustryDocument"):
        doc = _first(root, "ExchangedDocument")
        if doc is None:
            doc = _first(root, "HeaderExchangedDocument")
        summ = _first(root, "SpecifiedTradeSettlementHeaderMonetarySummation")
        if summ is None:
            summ = _first(root, "SpecifiedTradeSettlementMonetarySummation")
        if doc is None:
            return None
        raw = _text(_first(_first(doc, "IssueDateTime"), "DateTimeString"))
        iso = f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}" if raw and re.fullmatch(r"\d{8}", raw) else None
        return {"format": "CII", "invoice_no": _text(_first(doc, "ID")), "type_code": _text(_first(doc, "TypeCode")),
                "invoice_date": iso, "currency": _text(_first(root, "InvoiceCurrencyCode")),
                "total": _num(_text(_first(summ, "GrandTotalAmount"))), "subtotal": _num(_text(_first(summ, "TaxBasisTotalAmount")))}
    if kind in ("Invoice", "CreditNote"):
        kids = {_local(c.tag): c for c in root}
        lmt = kids.get("LegalMonetaryTotal")
        return {"format": "UBL", "invoice_no": _text(kids.get("ID")),
                "type_code": _text(kids.get("InvoiceTypeCode")) or _text(kids.get("CreditNoteTypeCode")),
                "invoice_date": _text(kids.get("IssueDate")), "currency": _text(kids.get("DocumentCurrencyCode")),
                "total": _num(_text(_first(lmt, "TaxInclusiveAmount"))), "subtotal": _num(_text(_first(lmt, "TaxExclusiveAmount")))}
    return None


def read_embedded_invoice(data: bytes, password: Optional[str] = None) -> Optional[dict]:
    """The first embedded XML file that parses as an invoice, or None."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            reader.decrypt(password or "")
        attachments = reader.attachments
    except Exception:
        return None
    for name in sorted(attachments, key=lambda n: (not n.lower().endswith(".xml"), n)):
        if not name.lower().endswith(".xml"):
            continue
        for blob in attachments[name]:
            parsed = parse_invoice_xml(blob)
            if parsed:
                parsed["file"] = name
                return parsed
    return None


def _norm_no(s) -> str:
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def compare(page: dict, xml: dict) -> dict:
    """Fields where both sides have a value and they differ: {field: {"page": ..., "xml": ...}}."""
    diff = {}
    for field in KEY_FIELDS:
        p, x = page.get(field), xml.get(field)
        if p in (None, "") or x in (None, ""):
            continue
        if field == "invoice_no":
            same = _norm_no(p) == _norm_no(x)
        elif field in ("total", "subtotal"):
            same = abs(abs(float(p)) - abs(float(x))) <= 0.011  # credit notes: magnitudes (EN 16931)
        elif field == "currency":
            same = str(p).upper() == str(x).upper()
        else:
            same = str(p) == str(x)
        if not same:
            diff[field] = {"page": p, "xml": x}
    return diff
