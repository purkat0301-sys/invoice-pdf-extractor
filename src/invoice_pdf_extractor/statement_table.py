"""Column-aware transaction reader for bank statements (layout-mode text).

Finds the table header (English, Russian, Kazakh), maps every numeric cell of a row to the
nearest header column by its right edge, joins continuation lines to the description, and
reads statements printed newest-first as well as oldest-first. Returns None when no header
is found, so the caller can fall back to the older line-by-line reader.
"""

from __future__ import annotations

import re
from typing import Optional

from .numbers import parse_date, parse_number

_KINDS = [
    ("value_date", r"value\s+date|дата\s+обработки|дата\s+проводки|өңдеу\s+күні"),
    ("date", r"transaction\s+date|posting\s+date|date|datum|fecha|data|дата|күні"),
    ("debit", r"debit|debet|d[eé]bit[o]?|withdrawals?|money\s+out|paid\s+out|soll|uitgaven|"
              r"cargo|dare|uttag|uttak|расход|дебет|шығыс"),
    ("credit", r"credit|deposits?|d[eé]p[ôo]ts?|money\s+in|paid\s+in|haben|inkomsten|lodgements?|"
               r"cr[eé]dit[o]?|abono|avere|ins[aä]ttning|приход|кредит|кіріс"),
    ("amount", r"amount|сумма|сома"),
    ("balance", r"running\s+balance|balance|saldo|solde|остаток|сальдо|қалдық"),
    ("desc", r"description|details|narration|narrative|reference|libell[ée]|concepto|voce|"
             r"descrizione|descri[çc][ãa]o|buchungs?text|verwendungszweck|beschreibung|"
             r"omschrijving|beskrivning|meddelande|описание(?:\s+операции)?|детали(?:\s+платежа)?|"
             r"назначение(?:\s+платежа)?|сипаттама|мақсаты"),
]
_HEADER_RE = re.compile("|".join(f"(?P<{k}>{v})" for k, v in _KINDS), re.IGNORECASE)
_NUMERIC = ("debit", "credit", "amount", "balance")
_SEG = re.compile(r"\S+(?: \S+)*")
_SKIP = re.compile(r"^\s*(page|стр\.?|страница|бет)\s*\d*\s*(of|из|/)?\s*\d*\s*$", re.IGNORECASE)

_NUM = r"-?\d[\d.,]*(?:[ \u00a0]\d{3}(?:[.,]\d+)?)*"
OPENING_RE = re.compile(
    r"(?:opening\s+balance|starting\s+balance|balance\s+brought\s+forward|входящ\w*\s+остаток|остаток\s+на\s+начало(?:\s+периода)?|"
    r"начальн\w*\s+остаток|бастапқы\s+қалдық|anfangssaldo|beginsaldo|"
    r"solde\s+d['’]ouverture|solde\s+initial|saldo\s+iniziale|saldo\s+inicial|"
    r"saldo\s+di\s+apertura|saldo\s+de\s+(?:apertura|abertura)|ing[åa]ende\s+saldo)\s*[:\-]?\s*(" + _NUM + ")", re.IGNORECASE)
CLOSING_RE = re.compile(
    r"(?:closing\s+balance|ending\s+balance|исходящ\w*\s+остаток|остаток\s+на\s+конец(?:\s+периода)?|"
    r"конечн\w*\s+остаток|соңғы\s+қалдық|endsaldo|eindsaldo|"
    r"solde\s+de\s+cl[ôo]ture|solde\s+final|saldo\s+finale|saldo\s+final|"
    r"saldo\s+di\s+chiusura|saldo\s+de\s+(?:cierre|encerramento)|utg[åa]ende\s+saldo)\s*[:\-]?\s*(" + _NUM + ")", re.IGNORECASE)
HOLDER_RE = re.compile(
    r"(?:account\s+holder|customer|client|клиент|владелец\s+счета|владелец\s+счёта|держатель|шот\s+иесі)"
    r"\s*[:\-]\s*(\S+(?: \S+)*)", re.IGNORECASE)


def _segments(line: str):
    return [(m.start(), m.end(), m.group()) for m in _SEG.finditer(line)]


def find_header(lines: list[str]):
    for i, line in enumerate(lines):
        cols = []
        for m in _HEADER_RE.finditer(line):
            cols.append((m.start(), m.end(), m.lastgroup))
        kinds = {c[2] for c in cols}
        if "date" in kinds and len([k for k in kinds if k in _NUMERIC]) >= 2 and "balance" in kinds:
            return i, cols
    return None


def _is_num_cell(txt: str) -> bool:
    return parse_date(txt) is None and parse_number(txt) is not None and bool(re.search(r"\d", txt))


def _closest(cell_end: int, cell_start: int, cols) -> str:
    # right-aligned numbers: compare right edges, fall back to overlap
    best = min(cols, key=lambda c: abs(c[1] - cell_end))
    return best[2]


def labelled_balances(text: str) -> tuple[Optional[float], Optional[float]]:
    o = OPENING_RE.search(text)
    c = CLOSING_RE.search(text)
    return (parse_number(o.group(1)) if o else None, parse_number(c.group(1)) if c else None)


def holder_of(text: str) -> Optional[str]:
    m = HOLDER_RE.search(text)
    return m.group(1).strip() if m else None


def read_rows(text: str) -> Optional[list[dict]]:
    lines = text.splitlines()
    found = find_header(lines)
    if not found:
        return None
    start, cols = found
    num_cols = [c for c in cols if c[2] in _NUMERIC]
    rows: list[dict] = []
    for line in lines[start + 1:]:
        if not line.strip() or _SKIP.match(line):
            continue
        hdr = find_header([line])
        if hdr:  # header repeated on the next page
            cols = hdr[1]
            num_cols = [c for c in cols if c[2] in _NUMERIC]
            continue
        if CLOSING_RE.search(line) or OPENING_RE.search(line):
            continue
        segs = _segments(line)
        date = parse_date(segs[0][2]) if segs and segs[0][0] < 12 else None
        if not date:
            # continuation of the previous description (e.g. "Ref XFWWMK")
            if rows and not any(_is_num_cell(t) for _, _, t in segs):
                rows[-1]["description"] = (rows[-1]["description"] + " " + " ".join(t for _, _, t in segs)).strip()
            continue
        vals: dict[str, float] = {}
        text_cells = []
        for s, e, t in segs[1:]:
            if parse_date(t) is not None:
                continue  # value / processing date
            if _is_num_cell(t):
                kind = _closest(e, s, num_cols)
                if kind not in vals:
                    vals[kind] = parse_number(t)
            else:
                text_cells.append(t)
        if not vals:
            continue
        debit, credit, amount = vals.get("debit"), vals.get("credit"), vals.get("amount")
        if amount is None:
            amount = round((credit or 0.0) - (debit or 0.0), 2)
        elif debit is None and credit is None:
            debit, credit = (-amount, 0.0) if amount < 0 else (0.0, amount)
        rows.append({
            "date": date,
            "description": " ".join(text_cells).strip() or "(no description)",
            "debit": debit if debit is not None else (0.0 if credit else None),
            "credit": credit if credit is not None else (0.0 if debit else None),
            "amount": amount,
            "balance": vals.get("balance"),
        })
    return rows
