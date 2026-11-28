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
    "INR": "INR",
    "₹": "INR",
    "RS.": "INR",
    "RS": "INR",
}

_CURRENCY_RE = re.compile(
    r"[₸$€₽£¥₹]|\b(?:KZT|USD|EUR|RUB|GBP|CNY|INR|Rs|тг|руб)\b\.?",
    re.IGNORECASE,
)

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "мая": 5, "май": 5,
    "июн": 6, "июл": 7, "авг": 8, "сен": 9, "окт": 10, "ноя": 11, "дек": 12,
    # Dutch
    "januari": 1, "februari": 2, "maart": 3, "mei": 5, "juni": 6, "juli": 7,
    "augustus": 8, "okt": 10, "oktober": 10,
    # German
    "januar": 1, "jän": 1, "februar": 2, "märz": 3, "mär": 3, "mai": 5, "dez": 12, "dezember": 12,
    # French
    "janvier": 1, "janv": 1, "février": 2, "fevrier": 2, "févr": 2, "mars": 3, "avril": 4,
    "juin": 6, "juillet": 7, "juil": 7, "août": 8, "aout": 8, "septembre": 9,
    "octobre": 10, "novembre": 11, "décembre": 12, "decembre": 12,
}


def strip_currency(token: str) -> tuple[str, Optional[str]]:
    found = None
    for raw, code in CURRENCY_MAP.items():
        if len(raw) == 1:
            hit = raw in token
        else:
            hit = re.search(r"(?<![A-Za-zА-Яа-я])" + re.escape(raw) + r"(?![A-Za-zА-Яа-я])", token, re.IGNORECASE)
        if hit:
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
    """Return the currency whose markers appear most often (ties: first in CURRENCY_MAP)."""
    counts: dict[str, int] = {}
    order: list[str] = []
    for raw, code in CURRENCY_MAP.items():
        if len(raw) == 1:
            n = text.count(raw)
        else:
            n = len(re.findall(r"(?<![A-Za-zА-Яа-я])" + re.escape(raw) + r"(?![A-Za-zА-Яа-я])", text, re.IGNORECASE))
        if code not in counts:
            order.append(code)
            counts[code] = 0
        counts[code] += n
    best = max(order, key=lambda c: (counts[c], -order.index(c)))
    return best if counts[best] else None


_WORD = r"[^\W\d_]{3,}"
_DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b"), "dmy"),
    (re.compile(r"\b(\d{1,2})\.?\s+(" + _WORD + r")\.?,?\s+(\d{4})\b"), "dMy"),
    (re.compile(r"\b(" + _WORD + r")\.?\s+(\d{1,2})\s*,?\s+(\d{4})\b"), "Mdy"),
]


def _month(word: str) -> Optional[int]:
    w = word.lower().rstrip(".")
    return _MONTHS.get(w) or (_MONTHS.get(w[:3]) if len(w) > 3 and w[:3] in _MONTHS and w[:3] not in ("mar", "jun", "jul") else None) or _MONTHS.get(w[:4])


def parse_date(text: str) -> Optional[str]:
    """Return the earliest date found in text as ISO 8601, or None.

    Numeric dates are read day-first (31/12/2017); if that is impossible and month-first
    is possible (03/20/2023) the month-first reading is used. Month names are understood
    in English, Russian, Dutch, German and French.
    """
    found = []
    for rx, kind in _DATE_PATTERNS:
        for m in rx.finditer(text):
            try:
                if kind == "ymd":
                    y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                elif kind == "dmy":
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    if mo > 12 and d <= 12:
                        d, mo = mo, d
                elif kind == "dMy":
                    d, y = int(m.group(1)), int(m.group(3))
                    mo = _month(m.group(2))
                else:
                    d, y = int(m.group(2)), int(m.group(3))
                    mo = _month(m.group(1))
                if not mo:
                    continue
                found.append((m.start(), date(y, mo, d).isoformat()))
            except ValueError:
                continue
    if not found:
        return None
    return min(found)[1]
