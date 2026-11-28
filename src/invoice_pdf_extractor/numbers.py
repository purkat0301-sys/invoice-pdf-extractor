"""Parse mixed European / US / CIS number and date formats."""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

CURRENCY_MAP = {
    "KZT": "KZT",
    "₸": "KZT",
    "ТГ": "KZT",
    "ТЕНГЕ": "KZT",
    "ТЕҢГЕ": "KZT",
    "USD": "USD",
    "$": "USD",
    "EUR": "EUR",
    "€": "EUR",
    "RUB": "RUB",
    "₽": "RUB",
    "РУБ": "RUB",
    "GBP": "GBP",
    "£": "GBP",
    "CNY": "CNY",
    "¥": "CNY",
}

_CURRENCY_RE = re.compile(
    r"[₸$€₽£¥]|\b(?:KZT|USD|EUR|RUB|GBP|CNY|тг|руб)\b\.?",
    re.IGNORECASE,
)

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "мая": 5, "май": 5,
    "июн": 6, "июл": 7, "авг": 8, "сен": 9, "окт": 10, "ноя": 11, "дек": 12,
}


def strip_currency(token: str) -> tuple[str, Optional[str]]:
    found = None
    for raw, code in CURRENCY_MAP.items():
        if raw in token or raw.lower() in token.lower():
            found = code
            break
    cleaned = _CURRENCY_RE.sub("", token).strip()
    return cleaned, found


def parse_number(token) -> Optional[float]:
    """Parse 1,234.56 / 1 234,56 / 1.234,56 / (1,234.56) / -1 234,56."""
    if token is None:
        return None
    s, _ = strip_currency(str(token))
    if not s:
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1]
    if s[:1] in "-−–":
        neg, s = True, s[1:]
    elif s[:1] == "+":
        s = s[1:]
    if s.endswith(("-", "−")):
        neg, s = True, s[:-1]
    s = s.replace("\u00a0", "").replace("\u202f", "").replace(" ", "").replace("'", "")
    if not s or not re.fullmatch(r"[\d.,]+", s):
        return None
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        th = "." if dec == "," else ","
        s = s.replace(th, "").replace(dec, ".")
    elif "," in s:
        if re.fullmatch(r"\d{1,3}(,\d{3})+", s):
            s = s.replace(",", "")
        else:
            parts = s.split(",")
            s = "".join(parts[:-1]) + "." + parts[-1]
    elif "." in s:
        if re.fullmatch(r"\d{1,3}(\.\d{3}){2,}", s):
            s = s.replace(".", "")
        elif s.count(".") > 1:
            parts = s.split(".")
            s = "".join(parts[:-1]) + "." + parts[-1]
    try:
        value = float(s)
    except ValueError:
        return None
    return -value if neg else value


def detect_currency(text: str) -> Optional[str]:
    for raw, code in CURRENCY_MAP.items():
        if raw == "$" and "$" in text:
            return "USD"
        if len(raw) == 1 and raw in text:
            return code
        if re.search(r"\b" + re.escape(raw) + r"\b", text, re.IGNORECASE):
            return code
    return None


def parse_date(text: str) -> Optional[str]:
    """Return first ISO date found in text, or None."""
    patterns = [
        (re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b"), "dmy"),
        (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), "ymd"),
        (re.compile(r"\b(\d{1,2})\s+([A-Za-zА-Яа-яё]{3,})\.?\s+(\d{4})\b"), "dMy"),
    ]
    for rx, kind in patterns:
        m = rx.search(text)
        if not m:
            continue
        try:
            if kind == "dmy":
                d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            elif kind == "ymd":
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            else:
                d, y = int(m.group(1)), int(m.group(3))
                mo = _MONTHS.get(m.group(2).lower().rstrip("."))
                if not mo:
                    continue
            return date(y, mo, d).isoformat()
        except ValueError:
            continue
    return None
