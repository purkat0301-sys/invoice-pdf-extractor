"""Parse mixed European / US / CIS number and date formats."""

from __future__ import annotations

import re
from datetime import date
from typing import Optional

CURRENCY_MAP = {
    # multi-letter markers that contain a single-character symbol come first ("R$" before "$")
    "R$": "BRL",
    "BRL": "BRL",
    "KČ": "CZK",
    "CZK": "CZK",
    "SAR": "SAR",
    "PLN": "PLN",
    "ZŁ": "PLN",
    "CHF": "CHF",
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
    r"R\$|[₸$€₽£¥₹]|(?<![^\W\d_])(?:KZT|USD|EUR|RUB|GBP|CNY|INR|BRL|CZK|SAR|PLN|CHF|Kč|zł|Rs|тг|руб)(?![^\W\d_])\.?",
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
    # Italian
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6, "luglio": 7,
    "settembre": 9, "ottobre": 10, "dicembre": 12, "gen": 1, "mag": 5, "giu": 6, "lug": 7, "ago": 8,
    "set": 9, "ott": 10, "dic": 12,
    # Spanish
    "enero": 1, "febrero": 2, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12, "ene": 1, "abr": 4,
    # Portuguese
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "maio": 5, "junho": 6, "julho": 7,
    "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12, "fev": 2, "out": 10, "dez": 12,
    # Russian (genitive and nominative stems are covered by the 3-letter keys above)
    "января": 1, "февраля": 2, "марта": 3, "апреля": 4, "июня": 6, "июля": 7, "августа": 8,
    "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12,
    # Kazakh
    "қаңтар": 1, "ақпан": 2, "наурыз": 3, "сәуір": 4, "мамыр": 5, "маусым": 6, "шілде": 7,
    "тамыз": 8, "қыркүйек": 9, "қазан": 10, "қараша": 11, "желтоқсан": 12,
    # Czech and Polish (genitive forms used in dates)
    "ledna": 1, "února": 2, "března": 3, "dubna": 4, "května": 5, "června": 6, "července": 7,
    "srpna": 8, "září": 9, "října": 10, "listopadu": 11, "prosince": 12,
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6, "lipca": 7,
    "sierpnia": 8, "września": 9, "października": 10, "listopada": 11, "grudnia": 12,
}
# words that look like a month name in one language but are common words in another
_NOT_MONTHS = {"data", "date", "datum", "total", "summe", "fecha"}


def strip_currency(token: str) -> tuple[str, Optional[str]]:
    found = None
    for raw, code in CURRENCY_MAP.items():
        if len(raw) == 1 or not raw.isalpha():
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
            n = text.count(raw) - (text.count("R$") if raw == "$" else 0)
        elif not raw.isalpha():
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
    (re.compile(r"(?<![\d.])(\d{4})([-./])(\d{1,2})\2(\d{1,2})(?![\d])"), "ymd"),
    (re.compile(r"(?<![\d.,])(\d{1,2})([./-])(\d{1,2})\2(\d{4})(?!\d)"), "dmy"),
    (re.compile(r"(?<![\d.,])(\d{1,2})\.\s(\d{1,2})\.\s(\d{4})(?!\d)"), "dmy_spaced"),
    (re.compile(r"(?<![\d.,/-])(\d{1,2})([./-])(\d{1,2})\2(\d{2})(?![\d./-])"), "dmy2"),
    (re.compile(r"(?<!\d)[«\"“]?(\d{1,2})[»\"”]?(?:st|nd|rd|th)?\.?\s+(?:of\s+|de\s+)?(" + _WORD + r")\.?,?\s+(?:de\s+)?(\d{4})\b"), "dMy"),
    (re.compile(r"\b(" + _WORD + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\s*,?\s+(\d{4})\b"), "Mdy"),
]


def find_dates(text: str) -> list[dict]:
    """Every date in text, in order: {"pos", "end", "iso", "sep", "ambiguous", "two_digit_year", "raw"}.

    Numeric dates are read day-first; if that is impossible and month-first is possible
    (03/20/2023) the month-first reading is used. A slash or dash date whose two first numbers
    are both 12 or less and differ (04/05/2024) is marked ambiguous: the caller decides with a
    locale signal or flags it. Dotted dates (04.05.2024) are day-first by convention.
    """
    found = []
    taken = []
    for rx, kind in _DATE_PATTERNS:
        for m in rx.finditer(text):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            sep, ambiguous, yy = None, False, False
            try:
                if kind == "ymd":
                    y, mo, d = int(m.group(1)), int(m.group(3)), int(m.group(4))
                    sep = m.group(2)
                elif kind in ("dmy", "dmy2", "dmy_spaced"):
                    if kind == "dmy_spaced":
                        a, b, y, sep = int(m.group(1)), int(m.group(2)), int(m.group(3)), "."
                    else:
                        a, b, y, sep = int(m.group(1)), int(m.group(3)), int(m.group(4)), m.group(2)
                    if kind == "dmy2":
                        y, yy = 2000 + y, True
                    d, mo = a, b
                    if mo > 12 and d <= 12:
                        d, mo = mo, d
                    elif sep in "/-" and a <= 12 and b <= 12 and a != b:
                        ambiguous = True
                elif kind == "dMy":
                    d, y = int(m.group(1)), int(m.group(3))
                    mo = _month(m.group(2))
                else:
                    d, y = int(m.group(2)), int(m.group(3))
                    mo = _month(m.group(1))
                if not mo:
                    continue
                iso = date(y, mo, d).isoformat()
            except ValueError:
                continue
            taken.append((m.start(), m.end()))
            found.append({"pos": m.start(), "end": m.end(), "iso": iso, "sep": sep, "ambiguous": ambiguous,
                          "two_digit_year": yy, "raw": m.group(0)})
    found.sort(key=lambda x: x["pos"])
    return found


def parse_date(text: str) -> Optional[str]:
    """Return the first date found in text as ISO 8601, or None (see find_dates)."""
    found = find_dates(text)
    return found[0]["iso"] if found else None


def _month(word: str) -> Optional[int]:
    w = word.lower().rstrip(".")
    if w in _NOT_MONTHS:
        return None
    return _MONTHS.get(w) or (_MONTHS.get(w[:3]) if len(w) > 3 and w[:3] in _MONTHS and w[:3] not in ("mar", "jun", "jul") else None) or _MONTHS.get(w[:4])
