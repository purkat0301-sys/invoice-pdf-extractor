"""Heuristic invoice parser for text extracted from a digital PDF.

The text is expected to come from pypdf's layout mode, where columns are kept apart by
runs of spaces. The parser:

* finds labelled fields (invoice number, date, subtotal, VAT, total) in English, Russian,
  Dutch, German and French, reading the value either after the label on the same line or
  in the same column on the next line;
* finds a line-item table by its header row, maps the numeric cells of each row to the
  header's columns, joins continuation lines into the description and stops at the totals;
* checks the arithmetic and reports a status: ``ok``, ``NO_ROWS`` or ``NEEDS_REVIEW``.

It is a heuristic. It only works on layouts similar to the ones in the test suite.
"""

from __future__ import annotations

import re
from typing import Optional

from .numbers import detect_currency, parse_date, parse_number

STATUS_OK = "ok"
STATUS_NO_ROWS = "NO_ROWS"
STATUS_NEEDS_REVIEW = "NEEDS_REVIEW"

INVOICE_HINTS = re.compile(
    r"\b(invoice|tax invoice|factuur|rechnung|facture|fattura|factura|faktura|receipt|"
    r"инвойс|сч[её]т|счет-фактура|шот-фактура|төлем\s+шоты)\b",
    re.IGNORECASE,
)

# --- column keywords for the line-item table header --------------------------------------
_COLS = [
    ("amount", r"line\s*total|total|amount|bedrag|zeilenbetrag|betrag|montant|сумма|"
               r"prijs\s+incl\.?(?:\s*btw)?|price\s+incl\.?|сомасы"),
    ("price", r"unit\s*price|price|prijs(?:\s+per\s+stuk)?|vk-preis|preis|rate|p\.\s*u\.(?:\s*ht)?|"
              r"prix(?:\s+unitaire)?|цена|тариф|бағасы"),
    ("qty", r"qty|quantity|aantal|hoeveelheid|menge|anzahl|nombre|qt[ée]|quantit[ée]|"
            r"кол-?во|количество|саны|units?|nights?|hours?"),
    ("desc", r"description|omschrijving|beschreibung|bezeichnung|d[ée]signation|libell[ée]|"
             r"artikel|article|product|item|service|title|наименование|описание|товар|атауы"),
    ("other", r"tax(?:\(%\))?|taxes|vat|btw|mwst|tva|ндс|disc\.?\s*%?|discount|rabatt\s*%?|korting|"
              r"pos\.?|no\.|sku|code|unit|ед\.?\s*изм\.?|өлш\.?|%"),
]
_COL_RE = re.compile("|".join(f"(?P<{k}>\\b(?:{v})(?![\\w]))" for k, v in _COLS), re.IGNORECASE)

# --- labels ------------------------------------------------------------------------------
_INV_NO_LABELS = [
    r"invoice\s*(?:no\.?|number|num\.?|nr\.?|#|id)",
    r"factuur\s*(?:nummer|nr\.?|no\.?)|factuurnummer|factuurnr\.?",
    r"rechnungs\s*(?:nummer|nr\.?)|rechnung\s*(?:nr\.?|nummer)",
    r"facture\s*n[°ºo]\.?|n[°ºo]\s*(?:de\s*)?facture",
    r"сч[её]т(?:-фактура)?(?:\s+на\s+оплату)?\s*№|инвойс\s*№|шот-фактура\s*№|(?:төлем\s+)?шоты?\s*№",
    r"bill\s*(?:no\.?|number)|receipt\s*(?:no\.?|number|#)|document\s*(?:no\.?|number)",
    r"\b(?:factuur|invoice|rechnung|facture)\b(?!\s*(?:datum|date|totaal|total|adres|address|amount|bedrag|betrag))",
    r"booking\s*id|order\s*(?:no\.?|number|id)",
    r"^\s*#",
]
_DATE_LABELS = [
    r"(?<=\d)\s+du(?=\s+\d{1,2}\s)|invoice\s*date|date\s*of\s*invoice|factuur\s*datum|factuurdatum|rechnungsdatum|"
    r"date\s*de\s*(?:la\s*)?facture|bill\s*date|дата\s*сч[её]та",
    r"(?<!due )(?<!order )(?<!delivery )(?<!ship )\b(?:date|datum|дата)\b(?!\s*(?:limite|d.[ée]ch[ée]ance|of\s+(?:birth|delivery)))",
]
_SUBTOTAL = re.compile(
    r"\b(sub-?\s?total|total\s+ht|montant\s+(?:eur\s+)?ht|total\s+(?:excl\.?|excluding|before\s+tax|net)|"
    r"exclusief\s+btw|excl\.?\s+btw|totaal\s+excl\.?|netto(?:betrag)?|nettosumme|zwischensumme|"
    r"untaxed|сумма\s+без\s+ндс|итого\s+без\s+ндс|барлығы\s+ққс-сыз)(?!\w)",
    re.IGNORECASE,
)
_TOTAL_STRONG = re.compile(
    r"\b(grand\s+total|total\s+amount\s+due|amount\s+due|total\s+due|balance\s+due|invoice\s+total|"
    r"total\s+to\s+pay|factuur\s*totaal|te\s+betalen|total\s+ttc|montant\s+ttc|somme\s+[àa]\s+payer|"
    r"net\s+[àa]\s+payer|rechnungsbetrag|gesamtbetrag|endbetrag|итого\s+к\s+оплате|всего\s+к\s+оплате|"
    r"барлығы\s+төлеуге)\b",
    re.IGNORECASE,
)
_TOTAL_WEAK = re.compile(r"\b(total|totaal|gesamt|summe|итого|всего|барлығы)\b", re.IGNORECASE)
_VAT = re.compile(r"\b(vat|tax|btw|mwst|ust|tva|gst|ндс|qqs|ққс)(?!\w)(?!-)", re.IGNORECASE)
_VAT_NOT = re.compile(
    r"(excl|incl|exclusief|inclusief|number|nummer|n[°o]|id\b|reg|code|tin\b|registration|"
    r"invoice|identification|ohne|zone)", re.IGNORECASE)
_ANY_TOTAL = re.compile(f"{_SUBTOTAL.pattern}|{_TOTAL_STRONG.pattern}|{_TOTAL_WEAK.pattern}", re.IGNORECASE)

PARTY = re.compile(
    r"^(seller|from|vendor|supplier|поставщик|продавец|buyer|bill\s*to|sold\s*to|customer|"
    r"покупатель|заказчик)\s*[:\-]\s*(.+)$",
    re.IGNORECASE,
)

_PERCENT = re.compile(r"^-?\d+(?:[.,]\d+)?\s?%$")
_QTY_UNIT = re.compile(r"^(-?\d+(?:[.,]\d+)?)\s*([A-Za-zА-Яа-я]{1,6}\.?)$")
_MONEY_HINT = re.compile(r"[₸$€₽£¥₹]|\b(?:USD|EUR|KZT|RUB|GBP|CNY|INR|Rs)\b|\d[.,]\d{2}(?!\d)")


def looks_like_invoice(text: str) -> int:
    score = 3 * min(3, len(INVOICE_HINTS.findall(text)))
    if _SUBTOTAL.search(text) or _VAT.search(text):
        score += 1
    if _TOTAL_STRONG.search(text) or _TOTAL_WEAK.search(text):
        score += 1
    return score


def _segments(line: str) -> list[tuple[int, int, str]]:
    """Split a layout line into cells separated by 2+ spaces: (start, end, text)."""
    return [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+(?: \S+)*", line)]


def _is_money(seg: str) -> bool:
    return parse_number(seg) is not None and bool(_MONEY_HINT.search(seg))


# --- labelled values ---------------------------------------------------------------------
def _value_below(lines: list[str], i: int, start: int, end: int) -> Optional[str]:
    """Cell in the next non-empty line(s) that sits in the same column as the label."""
    for j in range(i + 1, min(i + 3, len(lines))):
        if not lines[j].strip():
            continue
        best = None
        for s, e, txt in _segments(lines[j]):
            overlap = min(e, end + 12) - max(s, start - 12)
            if overlap > 0 and (best is None or abs(s - start) < abs(best[0] - start)):
                best = (s, txt)
        return best[1] if best else None
    return None


def _find_labelled(lines: list[str], labels: list[str], accept) -> Optional[str]:
    for pattern in labels:
        rx = re.compile(pattern, re.IGNORECASE)
        for i, line in enumerate(lines):
            for m in rx.finditer(line):
                rest = line[m.end():]
                rest = re.sub(r"^[\s:.#№]*", "", rest)
                value = accept(rest[:60]) if rest else None
                if value:
                    return value
                below = _value_below(lines, i, m.start(), m.end())
                if below:
                    value = accept(below)
                    if value:
                        return value
    return None


def _accept_invoice_no(text: str) -> Optional[str]:
    tokens = text.replace("#", " ").split()
    if not tokens:
        return None
    tok = tokens[0].strip(".,;:")
    if parse_date(tok):
        return None
    if len(tok) >= 3 and re.search(r"\d", tok) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_\-/.]*", tok):
        return tok
    return None


def _accept_date(text: str) -> Optional[str]:
    return parse_date(text[:40])


def _number_after(line: str, m: re.Match) -> Optional[float]:
    """Amount that belongs to a label: the next numeric cell, else money inside the label's cell."""
    in_cell = None
    for s, e, txt in _segments(line):
        if e <= m.start():
            continue
        if s <= m.start() < e:  # the cell that holds the label
            tail = txt[m.end() - s:]
            for mm in re.finditer(r"[₸$€₽£¥₹]?\s?-?\d[\d.,\s]*\d(?:\s?[₸$€₽£¥₹])?|[₸$€₽£¥₹]\s?\d", tail):
                tok = mm.group().strip()
                if _is_money(tok) and not re.match(r"\s*%", tail[mm.end():]):
                    in_cell = parse_number(tok)
                    break
            continue
        if _PERCENT.match(txt):
            continue
        value = parse_number(txt)
        if value is not None:
            return value
        break
    return in_cell


def _labelled_amounts(lines: list[str], rx: re.Pattern, reject: Optional[re.Pattern] = None) -> list[float]:
    out = []
    for line in lines:
        for m in rx.finditer(line):
            if reject is not None:
                cell = next((t for s, e, t in _segments(line) if s <= m.start() < e), "")
                if reject.search(cell):
                    continue
            value = _number_after(line, m)
            if value is not None:
                out.append(value)
                break
    return out


def _triplets(lines: list[str]) -> list[tuple[float, float, float]]:
    """Rows like '24.99  5.00  29.99' where the first two numbers add up to the third."""
    found = []
    for line in lines:
        nums = [parse_number(t) for _, _, t in _segments(line) if not _PERCENT.match(t)]
        nums = [n for n in nums if n is not None]
        for k in range(len(nums) - 2):
            a, b, c = nums[k:k + 3]
            if c and abs(a + b - c) <= 0.011 and a > 0 and b >= 0:
                found.append((a, b, c))
    return found


# --- line items --------------------------------------------------------------------------
def _header_columns(line: str) -> Optional[list[tuple[int, int, str]]]:
    cols = []
    for m in _COL_RE.finditer(line):
        kind = m.lastgroup
        cols.append((m.start(), m.end(), kind))
    kinds = [c[2] for c in cols]
    if "desc" not in kinds:
        return None
    if "amount" not in kinds and "price" not in kinds:
        return None
    if sum(k in ("qty", "price", "amount") for k in kinds) < 2 and "amount" not in kinds:
        return None
    # header rows are short labels, not sentences
    if len(re.findall(r"[A-Za-zА-Яа-яÀ-ÿ]{3,}", line)) > 14:
        return None
    return cols


def _assign(cells: list[str], kinds: list[str]) -> dict:
    """Map numeric cells (left to right) onto column kinds (left to right)."""
    out: dict = {}
    if len(cells) == len(kinds):
        for cell, kind in zip(cells, kinds):
            out.setdefault(kind, cell)
        return out
    core_cells = [c for c in cells if not _PERCENT.match(c)]
    core_kinds = [k for k in kinds if k != "other"]
    if len(core_cells) == len(core_kinds):
        for cell, kind in zip(core_cells, core_kinds):
            out.setdefault(kind, cell)
        return out
    money = [c for c in core_cells if _is_money(c)]
    if money:
        out["amount"] = money[-1]
    rest = core_cells[:core_cells.index(money[-1])] if money else core_cells
    if "qty" in core_kinds and rest:
        out["qty"] = rest.pop(0)
    if "price" in core_kinds and rest:
        out["price"] = rest[0]
    return out


def _num(cell: Optional[str]) -> Optional[float]:
    if cell is None:
        return None
    m = _QTY_UNIT.match(cell)
    if m and parse_number(cell) is None:
        return parse_number(m.group(1))
    return parse_number(cell)


def _is_numeric_cell(cell: str) -> bool:
    return bool(_PERCENT.match(cell)) or parse_number(cell) is not None or bool(
        _QTY_UNIT.match(cell) and parse_number(_QTY_UNIT.match(cell).group(1)) is not None
        and not re.search(r"\d{4,}", cell))


def _parse_items(lines: list[str]) -> list[dict]:
    items: list[dict] = []
    cols = None
    done = False
    for line in lines:
        if not line.strip():
            continue
        header = _header_columns(line)
        if header:
            cols = header
            done = False
            continue
        if cols is None or done:
            continue
        cells = _segments(line)
        text_cells = [c for c in cells if not _is_numeric_cell(c[2])]
        first_text = text_cells[0][2] if text_cells else ""
        if any(_TOTAL_STRONG.search(c[2]) for c in text_cells):
            done = True
            continue
        if _ANY_TOTAL.search(first_text) or (_VAT.search(first_text) and not _VAT_NOT.search(first_text)):
            if _TOTAL_STRONG.search(first_text) or (_TOTAL_WEAK.search(first_text) and not _SUBTOTAL.search(first_text)):
                done = True
            continue
        desc_start = min((c[0] for c in cols if c[2] == "desc"), default=0)
        desc_end = max((c[1] for c in cols if c[2] == "desc"), default=0)
        # numeric cells on the right of the description column
        right = [c for c in cells if _is_numeric_cell(c[2]) and c[0] > desc_start]
        left = [c for c in cells if _is_numeric_cell(c[2]) and c[0] <= desc_start]
        right_kinds = [c[2] for c in cols if c[0] > desc_end - 1 and c[2] != "desc"]
        left_kinds = [c[2] for c in cols if c[1] <= desc_start and c[2] != "desc"]
        money = [c for c in right if _is_money(c[2])]
        if not money:
            if re.fullmatch(r"\s*[-=*~]{2,}.*[-=*~]{2,}\s*", line):
                continue  # section header such as "--- Food Products ---"
            if items and text_cells:
                extra = " ".join(t for _, _, t in text_cells)
                if len(items[-1]["description"]) < 300:
                    items[-1]["description"] = (items[-1]["description"] + " " + extra).strip()
            continue
        mapped = _assign([c[2] for c in right], right_kinds) if right_kinds else {"amount": money[-1][2]}
        if left and left_kinds:
            for kind, cell in _assign([c[2] for c in left], left_kinds).items():
                mapped.setdefault(kind, cell)
        # text cells under columns to the right of the description (units such as "pcs") are not description
        first_num_col = min((c[0] for c in cols if c[0] > desc_end - 1 and c[2] != "desc"), default=10 ** 6)
        desc_cells = [t for st, _, t in text_cells if st < first_num_col - 2] or [t for _, _, t in text_cells]
        desc = " ".join(desc_cells).strip()
        if not desc or not re.search(r"[A-Za-zА-Яа-яÀ-ÿ]", desc):
            continue
        item = {
            "description": desc,
            "qty": _num(mapped.get("qty")),
            "unit_price": _num(mapped.get("price")),
            "amount": _num(mapped.get("amount")),
        }
        if item["amount"] is None:
            continue
        # "Incl. ..." rows show a charge already included in the previous item's price
        item["included"] = bool(re.match(r"incl(?:\.|usive|usief)?\b", desc, re.IGNORECASE))
        # percentages and extra numeric cells (discount, tax) help the arithmetic check
        item["_pct"] = [parse_number(c[2].replace("%", "")) for c in right if _PERCENT.match(c[2])]
        item["_other"] = [_num(c[2]) for c in right if not _PERCENT.match(c[2])]
        items.append(item)
    return items


def _line_ok(item: dict) -> Optional[bool]:
    q, p, a = item["qty"], item["unit_price"], item["amount"]
    if q is None or p is None:
        return None
    base = q * p
    candidates = [base]
    for pct in [p for p in item.get("_pct", []) if p is not None]:
        candidates += [base * (1 - pct / 100), base * (1 + pct / 100)]
    for other in [o for o in item.get("_other", []) if o is not None]:
        candidates += [base + other, base - other, base * (1 - other / 100), base * (1 + other / 100)]
    return any(abs(round(c, 2) - round(a, 2)) <= 0.02 for c in candidates)


def parse_invoice(text: str) -> dict:
    lines = [ln.rstrip() for ln in text.splitlines()]

    invoice_no = _find_labelled(lines, _INV_NO_LABELS, _accept_invoice_no)
    invoice_date = _find_labelled(lines, _DATE_LABELS, _accept_date) or parse_date(text)

    seller = buyer = None
    for ln in lines:
        pm = PARTY.match(ln.strip())
        if not pm:
            continue
        label, value = pm.group(1).lower(), re.split(r"\s{2,}", pm.group(2).strip())[0]
        if re.search(r"seller|from|vendor|supplier|поставщик|продавец", label):
            seller = seller or value
        else:
            buyer = buyer or value

    strong = _labelled_amounts(lines, _TOTAL_STRONG)
    subs = _labelled_amounts(lines, _SUBTOTAL)
    vats = _labelled_amounts(lines, _VAT, reject=_VAT_NOT)
    weak = _labelled_amounts(lines, re.compile(
        r"(?<!sub)(?<!sub-)(?<!sub )\b(total|totaal|gesamt|summe|итого|всего)\b(?!\s+(?:ht|excl|before|net)\b)",
        re.IGNORECASE))
    total = strong[-1] if strong else (weak[-1] if weak else None)
    subtotal = subs[-1] if subs else None
    vat = vats[-1] if vats else None

    trip = [t for t in _triplets(lines) if total is not None and abs(t[2] - total) <= 0.011]
    if trip:
        a, b, _ = trip[-1]
        if subtotal is None or (subtotal is not None and abs(subtotal + (vat or 0) - total) > 0.011):
            subtotal = a
        if vat is None:
            vat = b
    if subtotal is None and total is not None and vat is not None:
        subtotal = round(total - vat, 2)
    if subtotal is None and total is not None and vat is None and not vats:
        # no tax amount anywhere on the document: the untaxed amount equals the total
        subtotal = total

    items = _parse_items(lines)

    issues = []
    for i, item in enumerate(items, 1):
        ok = _line_ok(item)
        item.pop("_pct", None)
        item.pop("_other", None)
        item["ok"] = ok if ok is not None else True
        if ok is False:
            issues.append(f"line {i}: qty * unit_price ({round(item['qty'] * item['unit_price'], 2)}) != amount ({item['amount']})")

    if items:
        lines_sum = round(sum(i["amount"] for i in items if not i.get("included")), 2)
        targets = [t for t in (subtotal, total) if t is not None]
        if targets and not any(abs(lines_sum - t) <= 0.05 for t in targets):
            issues.append(f"sum of lines ({lines_sum}) matches neither subtotal ({subtotal}) nor total ({total})")
    if subtotal is not None and vat is not None and total is not None:
        if abs(round(subtotal + vat, 2) - round(total, 2)) > 0.05:
            issues.append(f"subtotal + VAT ({round(subtotal + vat, 2)}) != total ({total})")
    if total is None:
        issues.append("total not found")

    if not items:
        status = STATUS_NO_ROWS
        issues.insert(0, "no line items found")
    elif issues:
        status = STATUS_NEEDS_REVIEW
    else:
        status = STATUS_OK

    return {
        "doc_type": "invoice",
        "status": status,
        "invoice_no": invoice_no,
        "invoice_date": invoice_date,
        "seller": seller,
        "buyer": buyer,
        "currency": detect_currency(text),
        "subtotal": subtotal,
        "vat": vat,
        "total": total,
        "lines": items,
        "validation_ok": status == STATUS_OK,
        "validation_issues": issues,
    }
