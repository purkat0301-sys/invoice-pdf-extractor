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

from .numbers import _WORD, _month, detect_currency, find_dates, parse_date, parse_number

STATUS_OK = "ok"
STATUS_NO_ROWS = "NO_ROWS"
STATUS_NEEDS_REVIEW = "NEEDS_REVIEW"
STATUS_MISMATCH = "MISMATCH"  # embedded e-invoice XML and printed page disagree

INVOICE_HINTS = re.compile(
    r"\b(invoice|tax invoice|factuur|rechnung|facture|fattura|factura|faktura|receipt|"
    r"инвойс|сч[её]т|счет-фактура|шот-фактура|төлем\s+шоты)\b",
    re.IGNORECASE,
)

# --- column keywords for the line-item table header --------------------------------------
_COLS = [
    # longest aliases first inside each group; German compounds are listed in full because
    # "Nettobetrag" does not contain the word "betrag" at a word boundary
    ("amount", r"total\s+price(?:\s+with\s+tax)?|celkov[áa]\s+cena(?:\s+s\s+dan[íi])?|celkem|"
               r"pre[çc]o\s+total|valor\s+total|importe(?:\s+total)?|importo(?:\s+totale)?|"
               r"line\s*total|line\s*amount|ext(?:ended|\.)?\s*(?:price|amount)|total\s+(?:ht|net|ttc)|"
               r"nettobetrag|bruttobetrag|gesamtbetrag|gesamtpreis|gesamt|positionsbetrag|positionssumme|"
               r"zeilenbetrag|zeilensumme|betrag(?:\s+(?:netto|brutto|eur|€))?|summe|"
               r"montant(?:\s+(?:ht|ttc|total))?|prix\s+total(?:\s+ht)?|total|amount|"
               r"bedrag(?:\s+(?:excl|incl)\.?)?|totaal|prijs\s+incl\.?(?:\s*btw)?|price\s+incl\.?|"
               r"сумма(?:\s+(?:с|без)\s+ндс)?|стоимость|сомасы|құны"),
    ("price", r"unit\s*price|price\s+per\s+(?:unit|one)|cena\s+za\s+(?:jednotku|m\.?\s*j\.?)|jedn\.?\s*cena|cena|"
              r"pre[çc]o\s+unit[áa]rio|valor\s+unit[áa]rio|pre[çc]o|precio(?:\s+unitario)?|prezzo(?:\s+unitario)?|price|nettopreis|einzelpreis|st[üu]ckpreis|e-?preis|"
              r"preis(?:\s*(?:/|pro|je)\s*(?:einheit|stk\.?|st[üu]ck))?|vk-preis|"
              r"prix\s+unitaire(?:\s+ht)?|prix(?:\s+u\.?)?|p\.\s*u\.(?:\s*ht)?|pu\s+ht|"
              r"prijs(?:\s+per\s+(?:stuk|eenheid))?|stuksprijs|eenheidsprijs|rate|"
              r"цена(?:\s+за\s+ед\.?(?:иницу)?)?|тариф|бағасы"),
    ("qty", r"jednotek|mno[žz]stv[íi]|po[čc]et|unidades|uds\.?|quantidade|qtde?\.?|cantidad|quantit[àa]|"
            r"qty|quantity|aantal|hoeveelheid|menge|anzahl|st[üu]ck|stk\.?|nombre|qt[ée]|quantit[ée]|"
            r"кол-?во|количество|саны|q\.?\s*t[àa]?\.?|qtd\.?|units|nights?|hours?"),
    ("desc", r"produit|prodotto|producto|popis|polo[žz]ka|descri[çc][ãa]o|descripci[óo]n|descrizione|concepto|produto|"
             r"description|omschrijving|artikelbeschreibung|leistungsbeschreibung|beschreibung|"
             r"bezeichnung|artikelbezeichnung|leistung|d[ée]signation|libell[ée]|"
             r"artikel|article|product|produkt|item|service|title|"
             r"наименование(?:\s+товара)?|описание|товары?(?:\s*\(работы,\s*услуги\))?|атауы|сипаттама"),
    ("other", r"tax(?:\(%\))?|taxes|vat(?:\s*%)?|btw(?:\s*%)?|mwst\.?(?:\s*%)?|ust\.?(?:\s*%)?|"
              r"dph|iva|taxe|sazba(?:\s+dph)?|"
              r"steuersatz|steuer|tva(?:\s*%)?|taux|ндс|ққс|disc\.?\s*%?|discount|rabatt\s*%?|korting|"
              r"pos\.?|position|nr\.?|no\.|sku|code|unit|einheit|me|art\.?-?nr\.?|r[ée]f\.?|"
              r"ед\.?\s*изм\.?|өлш\.?|%"),
]
_COL_RE = re.compile("|".join(f"(?P<{k}>\\b(?:{v})(?![\\w]))" for k, v in _COLS), re.IGNORECASE)

# --- labels ------------------------------------------------------------------------------
_INV_NO_LABELS = [
    r"invoice\s*(?:no\.?|number|num\.?|nr\.?|#|id)",
    r"(?:rechnung\w*|gutschrift|invoice|facture|avoir|factuur|creditnota|credit\s+note)\s*\(\d{3}\)\s*(?:nr|no|n[°º])\.?",
    r"(?:rechnungs|gutschrifts|(?<!ursprungs)(?<!ursprungs-)beleg)-?\s*(?:nummer|nr\.?)|gutschrift\s*(?:nr\.?|nummer)",
    r"num[ée]ro\s+de\s+(?:la\s+)?(?:facture|l.avoir)|avoir\s*n[°ºo]\.?|credit\s*note\s*(?:no\.?|number|#)",
    r"(?<![\w])номер(?:\s+сч[её]та)?(?=\s*[:№])|№\s*сч[её]та",
    r"factuur\s*(?:nummer|nr\.?|no\.?)|factuurnummer|factuurnr\.?",
    r"rechnungs\s*(?:nummer|nr\.?)|rechnung\s*(?:nr\.?|nummer)",
    r"facture\s*n[°ºo]\.?|n[°ºo]\s*(?:de\s*)?facture",
    r"сч[её]т(?:-фактура)?(?:\s+на\s+оплату)?\s*№|инвойс\s*№|шот-фактура\s*№|(?:төлем\s+)?шоты?\s*№",
    r"(?:da[ňn]ov[ýy]\s+doklad|faktura|doklad)\s*(?:č\.|č[íi]slo)|č[íi]slo\s+(?:faktury|dokladu)",
    r"(?:fatura|factura|fattura|nota\s+fiscal)\s*(?:num\.?|n[úu]mero|numero|nr\.?|n\.?\s?[º°o]\.?|n\.)(?=\s*[:#]?\s*[A-Za-z]*[-/]?\d)",
    r"n[úu]mero\s+(?:de\s+|da\s+)?(?:la\s+)?(?:factura|fatura)|numero\s+(?:della\s+)?fattura|n\.\s*fattura|n[º°]\s*(?:de\s+)?factura",
    r"bill\s*(?:no\.?|number)|receipt\s*(?:no\.?|number|#)|document\s*(?:no\.?|number)",
    r"\b(?:factuur|invoice|rechnung|facture|gutschrift|avoir)\b(?!\s*(?:datum|date|totaal|total|adres|address|amount|bedrag|betrag))",
    r"booking\s*id|order\s*(?:no\.?|number|id)",
    r"нөмір|(?:шот|фактура)\s*нөмірі",
    r"^\s*(?:invoice\s+)?number\s*:",
    r"^\s*n[úu]mero\s*:",
    r"(?<![\w.\-])(?:nr|no|n[°º])\.(?=\s*[A-Za-z0-9_\-/.]*\d)",
    r"(?<![\w.\-])n[°º](?=\s*[A-Za-z]*[-/]?\d)",
    r"^\s*#",
]
_DATE_LABELS = [
    r"invoice\s*date|date\s+of\s+issue|issue\s+date|date\s+issued|issued\s+on|belegdatum|ausstellungsdatum|"
    r"data\s+(?:della\s+)?fattura|data\s+(?:di\s+)?emissione|data\s+documento|fecha\s+(?:de\s+)?(?:la\s+)?factura|"
    r"fecha\s+de\s+(?:emisi[óo]n|expedici[óo]n)|data\s+de\s+emiss[ãa]o|data\s+da\s+fatura|datum\s+vystaven[íi]|"
    r"data\s+wystawienia|"
    r"date\s+d.[ée]mission|date\s+de\s+facturation|дата\s+(?:составления|выставления)|"
    r"(?:gutschrifts?|credit\s+note)\s*-?datum|date\s*of\s*invoice|factuur\s*datum|factuurdatum|rechnungsdatum|"
    r"date\s*de\s*(?:la\s*)?facture|bill\s*date|дата\s*сч[её]та",
    r"(?<!due )(?<!order )(?<!delivery )(?<!ship )\b(?:date|datum|дата|fecha|data|күні)\b"
    r"(?!\s*(?:limite|d.[ée]ch[ée]ance|of\s+(?:birth|delivery|supply|service)|de\s+(?:livraison|vencimiento|vencimento|entrega|scadenza)|"
    r"migration|protection|sheet|center|centre|privacy|processing))(?=\s*[:.\-]?\s*(?:\d|[«\"]|" + _WORD + r"\s+\d))",
]
_SUBTOTAL = re.compile(
    r"\b(sub-?\s?tota?al|net\s+total(?:\s+amount)?|bez\s+dph|z[áa]klad\s+dan[ěe]|base\s+imponible|imponibile|"
    r"total\s+(?:sem|sin|senza)\s+(?:impostos?|iva|impuestos)|invoice\s+taxable\s+amount|total\s+ht|montant\s+(?:eur\s+)?ht|total\s+(?:excl\.?|excluding|before\s+tax|net)|"
    r"exclusief\s+btw|excl\.?\s+btw|totaal\s+excl\.?|(?<!tagen )(?<!tage )netto(?:betrag)?(?!\s+(?:bis|innerhalb|ab|zahlbar|kasse))|nettosumme|zwischensumme|"
    r"untaxed|(?:rechnungs|gesamt)?summe\s+(?:ohne|exkl\.?|excl\.?)\s+(?:ust|mwst)\.?|summe\s+netto|"
    r"gesamtbetrag\s+netto|total\s+hors\s+taxes?|total\s+excl\.?\s+(?:vat|tax)|"
    r"сумма\s+без\s+ндс|итого\s+без\s+ндс|барлығы\s+ққс-сыз|"
    r"net(?:\s+amount|\s+total)?(?!\s+(?:days?|30|60|90|terms?|weight|wt\b|tonnage))|"
    r"аралық\s+жиыны|аралық\s+сома)(?!\w)",
    re.IGNORECASE,
)
# invoice total (this invoice, VAT included)
_TOTAL_INVOICE = re.compile(
    r"\b(grand\s+total|gross\s+total(?:\s+amount)?|celkem\s+s\s+dph|celkem\s+v[čc]etn[ěe]\s+dph|"
    r"total\s+(?:da\s+)?fatura|total\s+(?:de\s+la\s+)?factura|totale\s+(?:fattura|documento)|importe\s+total|total\s+con\s+iva|"
    r"invoice\s+total|total\s+(?:incl\.?|including)\s+(?:vat|tax)|total\s+amount(?!\s+due)|"
    r"factuur\s*totaal|totaal\s+incl\.?(?:\s+btw)?|total\s+ttc|montant\s+ttc|montant\s+total(?:\s+ttc)?|"
    r"total\s+g[ée]n[ée]ral|rechnungsbetrag|gesamtbetrag(?!\s+(?:der|netto))|bruttobetrag|endbetrag|"
    r"(?:rechnungs|gesamt)?summe\s+(?:inkl\.?|mit|incl\.?)\s+(?:ust|mwst)\.?|(?:rechnungs|gesamt)summe\s+brutto|"
    r"gesamtsumme|summe\s+brutto|brutto(?:summe)?|итого\s+с\s+ндс|всего\s+с\s+ндс)\b",
    re.IGNORECASE,
)
# amount to pay (may include previous balance, prepayments or deductions)
_TOTAL_DUE = re.compile(
    r"\b(total\s+amount\s+due|amount\s+due|total\s+payable(?:\s+amount)?|celkem\s+k\s+[úu]hrad[ěe]|k\s+[úu]hrad[ěe]|"
    r"total\s+a\s+pagar|totale\s+da\s+pagare|montant\s+[àa]\s+payer|total\s+due|balance\s+due|amount\s+payable|total\s+to\s+pay|"
    r"te\s+betalen|somme\s+[àa]\s+payer|net\s+[àa]\s+payer|reste\s+[àa]\s+payer|zahlbetrag|zu\s+zahlen(?:der\s+betrag)?|"
    r"f[äa]lliger\s+betrag|итого\s+к\s+оплате|всего\s+к\s+оплате|к\s+оплате|барлығы\s+төлеуге|төленетін\s+сома|төлеуге)\b",
    re.IGNORECASE,
)
_TOTAL_STRONG = re.compile(f"{_TOTAL_INVOICE.pattern}|{_TOTAL_DUE.pattern}", re.IGNORECASE)
_CREDIT_NOTE = re.compile(
    r"\b(credit\s*note|credit\s*memo|gutschrift|avoir|facture\s+d.avoir|"
    r"creditnota|creditfactuur|кредит-?нота)\b",
    re.IGNORECASE,
)
_TOTAL_WEAK = re.compile(r"\b(total|totaal|totale|gesamt|summe|celkem|итого|всего|барлығы)\b", re.IGNORECASE)
_VAT = re.compile(r"\b(vat|tax|btw|mwst|ust|tva|gst|dph|iva|steuerbetrag|mehrwertsteuer|ндс|qqs|ққс)(?!\w)(?!-)", re.IGNORECASE)
_VAT_NOT = re.compile(
    r"(with\s+(?:tax|vat)|\bs\s+dph|bez\s+dph|taxable|imponibile|imponible|"
    r"excl|incl|exclusief|inclusief|number|nummer|n[°o]|id\b|reg|code|tin\b|registration|"
    r"invoice|identification|ohne|zone|итого|всего|барлығы|\bс\s+ндс|без\s+ндс|к\s+оплате)", re.IGNORECASE)
_ANY_TOTAL = re.compile(f"{_SUBTOTAL.pattern}|{_TOTAL_STRONG.pattern}|{_TOTAL_WEAK.pattern}", re.IGNORECASE)

PARTY = re.compile(
    r"^(seller|from|vendor|supplier|поставщик|продавец|buyer|bill\s*to|sold\s*to|customer|"
    r"покупатель|заказчик)\s*[:\-]\s*(.+)$",
    re.IGNORECASE,
)

_PERCENT = re.compile(r"^-?\d+(?:[.,]\d+)?\s?%$")
_QTY_UNIT = re.compile(r"^(-?\d+(?:[.,]\d+)?)\s*([A-Za-zА-Яа-я]{1,6}\.?)$")
_MONEY_HINT = re.compile(r"[₸$€₽£¥₹]|\b(?:USD|EUR|KZT|RUB|GBP|CNY|INR|BRL|CZK|SAR|PLN|CHF|Rs)\b|K[čc](?!\w)|z[łl](?!\w)|\d[.,]\d{2}(?!\d)")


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
                # "Receipt # No.: 2468", "Rechnung Nr. 17": skip a second number word after the label
                rest = re.sub(r"^(?:no|nr|number|num|nummer|n[°º])\b\.?(?=[\s:.#№])[\s:.#№]+", "", rest, flags=re.IGNORECASE)
                value = accept(rest[:60]) if rest else None
                if value:
                    return value
                below = _value_below(lines, i, m.start(), m.end())
                if below:
                    value = accept(below)
                    if value:
                        return value
    return None


_ID_CHARS = r"A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі0-9"

def _accept_invoice_no(text: str) -> Optional[str]:
    tokens = text.replace("#", " ").split()
    if not tokens:
        return None
    tok = tokens[0].strip(".,;:")
    if parse_date(tok):
        return None
    # "FAT 4481": a letter prefix and a following numeric token are one identifier
    if (
        len(tokens) >= 2
        and not re.search(r"\d", tok)
        and re.fullmatch(rf"[{_ID_CHARS}]+", tok)
        and re.fullmatch(r"\d{2,}", tokens[1].strip(".,;:"))
    ):
        tok = f"{tok} {tokens[1].strip('.,;:')}"
    if len(tok) >= 3 and re.search(r"\d", tok) and re.fullmatch(rf"[{_ID_CHARS}][{_ID_CHARS}_\-/. ]*", tok):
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
                if re.fullmatch(r"\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d{2}-\d{2}", tok.rstrip(".,")):
                    continue  # a date in a sentence ("netto bis 04.04.2018") is not an amount
                if _is_money(tok) and not re.match(r"\s*%", tail[mm.end():]):
                    in_cell = parse_number(tok)
                    break
            continue
        if _PERCENT.match(txt) or re.fullmatch(r"\d{1,2}[./]\d{1,2}[./]\d{2,4}", txt.strip()) or txt.strip() in ("=", ":", "-") or re.fullmatch(r"(?:EUR|USD|GBP|CHF|CZK|PLN|BRL|SAR|KZT|RUB)\.?|[€$£]", txt.strip()):
            continue
        value = parse_number(txt)
        if value is not None:
            return value
        break
    return in_cell


def _labelled_amounts(lines: list[str], rx: re.Pattern, reject: Optional[re.Pattern] = None) -> list[float]:
    out = []
    for line in lines:
        if _header_columns(line):
            continue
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


_TABLE_END = re.compile(
    r"^\s*(umsatzsteuer|steuer)?aufschl[üu]sselung|^\s*belegsummen|^\s*positionssumme|^\s*(?:vat|tax)\s+(?:summary|breakdown|analysis)|"
    r"^\s*breakdown\s+(?:vat|tax)|^\s*rozpis\s+dph|"
    r"^\s*r[ée]capitulatif|^\s*d[ée]tail\s+(?:de\s+la\s+)?tva|^\s*btw-?(?:specificatie|overzicht)|^\s*totaux|"
    r"steuerbetrag|basisbetrag|tax\s+amount|taxable\s+amount|montant\s+tva|base\s+ht|btw-?bedrag|"
    r"^\s*zahlungsbedingungen|^\s*payment\s+terms|^\s*bankverbindung|^\s*bank\s+details|^\s*iban\b",
    re.IGNORECASE,
)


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
        if _TABLE_END.search(line.strip()):
            done = True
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
            elif items and _SUBTOTAL.search(first_text) and not re.match(r"\s*sub-?\s?tota?al\b", first_text, re.IGNORECASE):
                done = True  # a net-total line ("Gesamtbetrag Netto") closes the table; "Subtotal" may close a section only
            continue
        desc_start = min((c[0] for c in cols if c[2] == "desc"), default=0)
        desc_end = max((c[1] for c in cols if c[2] == "desc"), default=0)
        # numeric cells on either side of the description column (qty-first tables put description last)
        right = [c for c in cells if _is_numeric_cell(c[2]) and c[0] > desc_start]
        left = [c for c in cells if _is_numeric_cell(c[2]) and c[0] <= desc_start]
        right_kinds = [c[2] for c in cols if c[0] > desc_end - 1 and c[2] != "desc"]
        left_kinds = [c[2] for c in cols if c[1] <= desc_start and c[2] != "desc"]
        money_right = [c for c in right if _is_money(c[2])]
        money_left = [c for c in left if _is_money(c[2])]
        money = money_right or money_left
        if not money:
            if re.fullmatch(r"\s*[-=*~]{2,}.*[-=*~]{2,}\s*", line):
                continue  # section header such as "--- Food Products ---"
            if items and text_cells:
                extra = " ".join(t for _, _, t in text_cells)
                if len(items[-1]["description"]) < 300:
                    items[-1]["description"] = (items[-1]["description"] + " " + extra).strip()
            continue
        mapped = _assign([c[2] for c in right], right_kinds) if right_kinds else {}
        if left and left_kinds:
            for kind, cell in _assign([c[2] for c in left], left_kinds).items():
                mapped.setdefault(kind, cell)
        if "amount" not in mapped:
            mapped["amount"] = money[-1][2]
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


_SLASH_DATE = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/])")


_DATE_SKIP_LINE = re.compile(
    r"stylesheet|visuali[sz]|generated\s+(?:on|at|by)|printed\s+(?:on|at)|gedruckt|erstellt\s+am|durchf[üu]hrung|"
    r"\bversion\b|\bpage\s+\d|\bseite\s+\d", re.IGNORECASE)
_NOT_ISSUE_DATE = re.compile(
    r"\bdue\b|f[äa]llig|zahlbar|[ée]ch[ée]ance|liefer|deliver|leistung|\bservice|period|zeitraum|\border|bestell|commande|"
    r"vervaldatum|scadenza|vencimiento|vencimento|splatnost|срок|поставк|отгруз|associ|origin|ursprung|referen|previous|"
    r"related|\bstart|\bend\b|d[ée]but|\bfin\b|\bvalid|g[üu]ltig|payment|zahlung|paiement|betaling|pagamento|pago",
    re.IGNORECASE)
_ISSUE_CONNECTOR = re.compile(r"\b(?:vom|du|от|dated|del|de|dd|em|dne|date|datum|fecha|data|дата)\b", re.IGNORECASE)
_ENGLISH_HINT = re.compile(r"\b(?:invoice|amount|quantity|total|tax|due|bill\s+to|description|price)\b", re.IGNORECASE)
_OTHER_LANG_HINT = re.compile(
    r"rechnung|betrag|menge|facture|montant|quantit[ée]|factuur|bedrag|aantal|fattura|importo|quantit[àa]|factura|importe|"
    r"cantidad|fatura|valor|quantidade|faktura|částka|množství|сч[её]т|сумма|итого|шот|сомасы", re.IGNORECASE)
_NO_YEAR = re.compile(
    r"^\s*[:.\-]?\s*(?:\d{1,2}[./]\d{1,2}\.?(?![./]?\d)|\d{1,2}\.?\s+(" + _WORD + r")\.?(?!,?\s*\d))")
_WORD_DATE = re.compile(r"^\s*[:.\-]?\s*(?:\d{1,2}\.?\s+(?:de\s+)?(" + _WORD + r")\.?,?\s+(?:de\s+)?\d{4}|(" + _WORD + r")\.?\s+\d{1,2},?\s+\d{4})")


def _page_is_english(text: str) -> bool:
    return len(_ENGLISH_HINT.findall(text)) > len(_OTHER_LANG_HINT.findall(text))


def _numeric_order(text: str, sep: str) -> Optional[str]:
    """'dmy' or 'mdy' when another date on the page with the same separator settles the order."""
    dmy = mdy = False
    for d in find_dates(text):
        if d["sep"] != sep or d["ambiguous"] or not re.fullmatch(r"\d{1,2}\D\d{1,2}\D\d{2,4}", d["raw"]):
            continue
        a, b = (int(x) for x in re.findall(r"\d+", d["raw"])[:2])
        if a > 12 >= b:
            dmy = True
        elif b > 12 >= a:
            mdy = True
    if dmy == mdy:
        return None
    return "dmy" if dmy else "mdy"


def _date_problem(rest: str) -> Optional[str]:
    """Why the text after a date label did not give a date: no year, or a month word we do not know."""
    m = _WORD_DATE.match(rest)
    if m:
        word = m.group(1) or m.group(2)
        if word and not _month(word):
            return f"invoice date month word '{word}' not understood; check it"
    m = _NO_YEAR.match(rest)
    if m and (m.group(1) is None or _month(m.group(1))):
        return f"invoice date '{rest.strip()[:20]}' has no year; check it"
    return None


def _find_invoice_date(lines: list[str], text: str, invoice_no: Optional[str]) -> tuple[Optional[str], bool, list[str]]:
    """Pick the issue date. Returns (iso date, found next to a label, issues)."""
    issues: list[str] = []
    picked = None
    labelled = False
    # 1) the title line: "Rechnung Nr. 123 vom 03.06.2026", "Facture N° 12 du 5 mars 2024", "Invoice 77 dated 1 May 2024"
    if invoice_no:
        for line in lines:
            k = line.find(invoice_no)
            if k < 0 or _DATE_SKIP_LINE.search(line):
                continue
            tail = line[k + len(invoice_no):]
            found = find_dates(tail[:80])
            if found:
                between = tail[:found[0]["pos"]]
                if len(between.strip()) <= 25 and not _NOT_ISSUE_DATE.search(between) and _ISSUE_CONNECTOR.search(between):
                    picked, labelled = found[0], True
                    break
    # 2) labelled dates, strongest label first
    problem = None
    if picked is None:
        for pattern in _DATE_LABELS:
            rx = re.compile(pattern, re.IGNORECASE)
            for i, line in enumerate(lines):
                if _DATE_SKIP_LINE.search(line):
                    continue
                for m in rx.finditer(line):
                    before = line[max(0, m.start() - 20):m.start()]
                    rest = line[m.end():]
                    if _NOT_ISSUE_DATE.search(before.split("  ")[-1]) or re.match(r"\W*(?:associ|d.origine|origin|of\s+(?:delivery|supply|service))", rest, re.IGNORECASE):
                        continue
                    rest = re.sub(r"^[\s:.#№]*", "", rest)
                    found = find_dates(rest[:45])
                    if found and found[0]["pos"] <= 20:
                        picked, labelled = found[0], True
                        break
                    below = _value_below(lines, i, m.start(), m.end())
                    found = find_dates(below or "")
                    if found:
                        picked, labelled = found[0], True
                        break
                    problem = problem or _date_problem(rest[:40])
                if picked:
                    break
            if picked:
                break
    # 3) any date on the invoice-number line
    if picked is None and invoice_no:
        for line in lines:
            if invoice_no in line and not _DATE_SKIP_LINE.search(line):
                found = find_dates(line)
                if found:
                    picked, labelled = found[0], True
                    break
    # 4) first date on the page (flagged: not next to a label)
    if picked is None:
        for line in lines:
            if _DATE_SKIP_LINE.search(line):
                continue
            found = find_dates(line)
            if found:
                picked = found[0]
                break
    if picked is None:
        if problem:
            issues.append(problem)
        return None, False, issues
    iso = picked["iso"]
    if picked["ambiguous"]:
        order = _numeric_order(text, picked["sep"])
        if order is None and not _page_is_english(text):
            order = "dmy"  # the page is in a day-first language
        y, mo, d = (int(x) for x in iso.split("-"))
        if order == "mdy":
            iso = f"{y:04d}-{d:02d}-{mo:02d}"
        elif order is None:
            issues.append(f"invoice date {picked['raw']} could be day-first or month-first; check it")
    if picked["two_digit_year"]:
        issues.append(f"invoice date {picked['raw']} has a two-digit year; check it")
    return iso, labelled, issues


def parse_invoice(text: str) -> dict:
    # no-break spaces inside labels ("Rechnungssumme ohne USt.") would split a label into cells
    lines = [ln.replace("\u00a0", " ").replace("\u202f", " ").rstrip() for ln in text.splitlines()]

    invoice_no = _find_labelled(lines, _INV_NO_LABELS, _accept_invoice_no)
    invoice_date, date_labelled, date_issues = _find_invoice_date(lines, text, invoice_no)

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

    inv_totals = _labelled_amounts(lines, _TOTAL_INVOICE)
    due_totals = _labelled_amounts(lines, _TOTAL_DUE)
    strong = inv_totals or due_totals
    subs = _labelled_amounts(lines, _SUBTOTAL)
    vats = _labelled_amounts(lines, _VAT, reject=_VAT_NOT)
    weak = _labelled_amounts(lines, re.compile(
        r"(?<!sub)(?<!sub-)(?<!sub )\b(total|totale|totaal|gesamt|summe|итого|всего|барлығы)\b(?!\s+(?:ht|excl|before|net|ohne|netto|der|hors)\b)",
        re.IGNORECASE))
    total = strong[-1] if strong else (weak[-1] if weak else None)
    subtotal = subs[-1] if subs else None
    vat = vats[-1] if vats else None
    amount_due = due_totals[-1] if due_totals else None
    # TOTAL DUE vs invoice total: when the amount to pay differs from a total that subtotal + VAT
    # explains (previous balance, prepayment), the invoice total is the one that adds up
    if total is not None and subtotal is not None and vat is not None and abs(subtotal + vat - total) > 0.011:
        for cand in reversed(inv_totals + weak):
            if abs(subtotal + vat - cand) <= 0.011:
                total = cand
                break

    trip = [t for t in _triplets(lines) if total is not None and abs(t[2] - total) <= 0.011]
    if trip:
        a, b, _ = trip[-1]
        if subtotal is None or (subtotal is not None and abs(subtotal + (vat or 0) - total) > 0.011):
            subtotal = a
        if vat is None:
            vat = b
    if subtotal is None and total is not None and vat is not None:
        subtotal = round(total - vat, 2)
    items = _parse_items(lines)

    # no subtotal label and no VAT amount next to a label: when the line amounts add up to less
    # than the total (VAT shown only per line or in a rate table), the net lines are the subtotal.
    # This is a derived value, so the document is flagged.
    subtotal_from_lines = None
    if subtotal is None and total is not None and vat is None and not vats and items:
        net = round(sum(i["amount"] for i in items if not i.get("included")), 2)
        if abs(net - total) > 0.05 and 0 < net < total <= net * 1.3:
            subtotal = subtotal_from_lines = net
    if subtotal is None and total is not None and vat is None and not vats:
        # no tax amount anywhere on the document: the untaxed amount equals the total
        subtotal = total

    # credit notes: amounts are reported as positive magnitudes (EN 16931), flagged by document_kind
    head = "\n".join(lines[:40])
    is_credit = bool(_CREDIT_NOTE.search(head)) and not re.search(r"\bcredit\s*card\b", head, re.IGNORECASE)
    if is_credit:
        total = abs(total) if total is not None else None
        subtotal = abs(subtotal) if subtotal is not None else None
        vat = abs(vat) if vat is not None else None
        amount_due = abs(amount_due) if amount_due is not None else None
        if items and all((i["amount"] or 0) <= 0 for i in items):
            for i in items:
                i["amount"] = abs(i["amount"])
                if i.get("unit_price") is not None:
                    i["unit_price"] = abs(i["unit_price"])
                if i.get("qty") is not None:
                    i["qty"] = abs(i["qty"])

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
    if subtotal_from_lines is not None:
        issues.append(f"no subtotal label: subtotal {subtotal_from_lines} is the sum of the lines; VAT amount not found")
    if total is None:
        issues.append("total not found")
    # fail closed: the key fields must be there before a document can be ok
    if not invoice_no:
        issues.append("invoice number not found")
    if invoice_date is None:
        issues.append("invoice date not found")
    elif not date_labelled:
        issues.append(f"invoice date {invoice_date} was not next to a date label; check it")
    elif not ("1990-01-01" <= invoice_date <= "2100-12-31"):
        issues.append(f"implausible invoice date {invoice_date}")
    issues.extend(date_issues)
    if vat is not None and total is not None and abs(total) > 0.011:
        base = subtotal if subtotal is not None else total - vat
        if abs(vat) > 0.011 and (abs(base) < 0.011 or abs(vat) > 0.3 * abs(base)):
            issues.append(f"VAT ({vat}) is implausible for an untaxed amount of {round(base, 2)} (above 30%)")
    if subtotal is not None and total is not None and vat is None and abs(subtotal - total) > 0.011:
        issues.append(f"subtotal ({subtotal}) and total ({total}) differ but no VAT amount was found")
    if items and total is not None and subtotal is None and vat is None:
        lines_sum = round(sum(i["amount"] for i in items if not i.get("included")), 2)
        if abs(lines_sum - total) > max(0.05, abs(total) * 0.001):
            issues.append(f"sum of lines ({lines_sum}) does not match the total ({total}) and no subtotal / VAT explains it")

    if not items:
        status = STATUS_NO_ROWS
        issues.insert(0, "no line items found")
    elif issues:
        status = STATUS_NEEDS_REVIEW
    else:
        status = STATUS_OK

    return {
        "doc_type": "invoice",
        "document_kind": "credit_note" if is_credit else "invoice",
        "status": status,
        "invoice_no": invoice_no,
        "invoice_date": invoice_date,
        "seller": seller,
        "buyer": buyer,
        "currency": detect_currency(text),
        "subtotal": subtotal,
        "vat": vat,
        "total": total,
        "amount_due": amount_due if amount_due is not None and total is not None and abs(amount_due - total) > 0.011 else None,
        "lines": items,
        "validation_ok": status == STATUS_OK,
        "validation_issues": issues,
    }
