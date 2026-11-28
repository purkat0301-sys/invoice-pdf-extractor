"""Heuristic invoice parser for plain text extracted from a digital PDF."""

from __future__ import annotations

import re
from typing import Optional

from .numbers import detect_currency, parse_date, parse_number

INVOICE_HINTS = (
    "invoice", "инвойс", "счёт", "счет", "faktura", "шот-фактура", "tax invoice",
)
LINE_HEADER = re.compile(
    r"(description|item|наименован|описание).{0,40}(qty|quantity|кол).{0,20}(price|цена).{0,20}(amount|сумма|total)",
    re.IGNORECASE,
)
INV_NO = re.compile(
    r"(?:invoice\s*(?:no\.?|number|#)|счет\s*№?|счёт\s*№?|инвойс\s*№?)\s*[:#№]?\s*([A-Z0-9][A-Z0-9\-/]{2,})",
    re.IGNORECASE,
)
PARTY = re.compile(
    r"^(seller|from|vendor|поставщик|продавец|buyer|bill\s*to|sold\s*to|ship\s*to|покупатель|заказчик)\s*[:\-]\s*(.+)$",
    re.IGNORECASE,
)
TOTAL_LABELS = {
    "subtotal": re.compile(r"\b(subtotal|sub-total|промежуточн\w*|сумма\s+без)\b", re.I),
    "vat": re.compile(r"\b(vat|tax|ндс|qqs)\b", re.I),
    "total": re.compile(r"\b(grand\s+total|amount\s+due|total\s+due|итого|всего|total)\b", re.I),
}


def looks_like_invoice(text: str) -> int:
    score = 0
    low = text.lower()
    for hint in INVOICE_HINTS:
        if hint in low:
            score += 3
    if INV_NO.search(text):
        score += 2
    if LINE_HEADER.search(text):
        score += 2
    if re.search(r"\b(subtotal|ндс|vat)\b", low):
        score += 1
    return score


def _label_value_number(line: str) -> Optional[float]:
    # take the last number-looking token
    tokens = re.split(r"\s{2,}|\t", line.strip())
    if len(tokens) == 1:
        tokens = line.strip().split()
    for tok in reversed(tokens):
        value = parse_number(tok)
        if value is not None:
            return value
    return None


def _parse_line_item(line: str) -> Optional[dict]:
    parts = [p for p in re.split(r"\s{2,}|\t", line.strip()) if p]
    if len(parts) < 3:
        # fall back: description ... qty price amount
        tokens = line.strip().split()
        if len(tokens) < 4:
            return None
        amounts = []
        for i, tok in enumerate(tokens):
            n = parse_number(tok)
            if n is not None and re.search(r"\d", tok):
                amounts.append((i, n, tok))
        if len(amounts) < 3:
            return None
        qty, unit, amount = amounts[-3][1], amounts[-2][1], amounts[-1][1]
        desc = " ".join(tokens[: amounts[-3][0]]).strip()
        if not desc or len(desc) < 2:
            return None
        return {
            "description": desc,
            "qty": qty,
            "unit_price": unit,
            "amount": amount,
        }
    # last 3 fields qty, unit_price, amount if numeric
    qty = parse_number(parts[-3])
    unit = parse_number(parts[-2])
    amount = parse_number(parts[-1])
    if None in (qty, unit, amount):
        return None
    desc = " ".join(parts[:-3]).strip()
    if not desc:
        return None
    return {
        "description": desc,
        "qty": qty,
        "unit_price": unit,
        "amount": amount,
    }


def parse_invoice(text: str) -> dict:
    lines = [ln.rstrip() for ln in text.splitlines()]
    invoice_no = None
    m = INV_NO.search(text)
    if m:
        invoice_no = m.group(1).strip()

    seller = buyer = None
    for ln in lines:
        pm = PARTY.match(ln.strip())
        if not pm:
            continue
        label, value = pm.group(1).lower(), pm.group(2).strip()
        if re.search(r"seller|from|vendor|поставщик|продавец", label):
            seller = value or seller
        elif re.search(r"buyer|bill|покупатель|заказчик|\bto\b", label):
            buyer = value or buyer

    subtotal = vat = total = None
    for ln in lines:
        low = ln.lower()
        value = _label_value_number(ln)
        if value is None:
            continue
        if TOTAL_LABELS["subtotal"].search(low):
            subtotal = value
        elif TOTAL_LABELS["vat"].search(low):
            vat = value
        elif TOTAL_LABELS["total"].search(low):
            total = value

    items = []
    started = False
    for ln in lines:
        if LINE_HEADER.search(ln):
            started = True
            continue
        if not started:
            continue
        if not ln.strip():
            if items:
                break
            continue
        if TOTAL_LABELS["subtotal"].search(ln) or TOTAL_LABELS["total"].search(ln):
            break
        item = _parse_line_item(ln)
        if item:
            items.append(item)

    issues = []
    for i, item in enumerate(items, 1):
        expected = round(item["qty"] * item["unit_price"], 2)
        if abs(expected - round(item["amount"], 2)) > 0.02:
            issues.append(f"line {i}: qty * unit_price ({expected}) != amount ({item['amount']})")
            item["ok"] = False
        else:
            item["ok"] = True

    if items:
        lines_sum = round(sum(i["amount"] for i in items), 2)
        if subtotal is not None and abs(lines_sum - subtotal) > 0.05:
            issues.append(f"sum of lines ({lines_sum}) != subtotal ({subtotal})")
        if subtotal is not None and vat is not None and total is not None:
            if abs(round(subtotal + vat, 2) - round(total, 2)) > 0.05:
                issues.append(f"subtotal + VAT ({subtotal + vat}) != total ({total})")

    return {
        "doc_type": "invoice",
        "invoice_no": invoice_no,
        "invoice_date": parse_date(text),
        "seller": seller,
        "buyer": buyer,
        "currency": detect_currency(text),
        "subtotal": subtotal,
        "vat": vat,
        "total": total,
        "lines": items,
        "validation_ok": not issues,
        "validation_issues": issues,
    }
