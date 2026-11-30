"""Heuristic bank-statement parser for plain text extracted from a digital PDF."""

from __future__ import annotations

import re
from typing import Optional

from .numbers import detect_currency, parse_date, parse_number
from . import statement_table

STATEMENT_HINTS = (
    "bank statement", "account statement", "выписка", "банктік көшірме",
    "statement of account", "opening balance", "closing balance",
    "входящий остаток", "исходящий остаток",
    "kontoauszug", "umsatzübersicht", "umsatzuebersicht", "rekeningafschrift", "relevé de compte", "releve de compte",
    "estratto conto", "extracto de cuenta", "kontoutdrag", "шот үзіндісі",
    "anfangssaldo", "endsaldo", "beginsaldo", "eindsaldo",
    "бастапқы қалдық", "соңғы қалдық",
    "extracto bancário", "extracto bancario", "bankafschrift",
    "account activity", "current account statement",
    "solde d'ouverture", "solde de clôture", "saldo inicial", "saldo final",
    "saldo iniziale", "saldo finale", "ingående saldo", "utgående saldo",
    "saldo de abertura", "остаток на начало", "остаток на конец",
)
BAL_RE = re.compile(
    r"(opening\s+balance|closing\s+balance|starting\s+balance|ending\s+balance|"
    r"входящ\w*\s+остаток|исходящ\w*\s+остаток|"
    r"начальн\w*\s+остаток|конечн\w*\s+остаток|"
    r"anfangssaldo|endsaldo|beginsaldo|eindsaldo|"
    r"бастапқы\s+қалдық|соңғы\s+қалдық|"
    r"solde\s+d['’]ouverture|solde\s+de\s+cl[ôo]ture|solde\s+initial|solde\s+final|"
    r"saldo\s+iniziale|saldo\s+finale|saldo\s+di\s+(?:apertura|chiusura)|"
    r"saldo\s+inicial|saldo\s+final|saldo\s+de\s+(?:apertura|cierre|abertura|encerramento)|"
    r"ing[åa]ende\s+saldo|utg[åa]ende\s+saldo|"
    r"остаток\s+на\s+начало(?:\s+периода)?|остаток\s+на\s+конец(?:\s+периода)?)\s*[:\-]?\s*([^\n]+)",
    re.IGNORECASE,
)
IBAN_RE = re.compile(r"\b([A-Z]{2}\d{2}[A-Z0-9]{10,30})\b")
ACCOUNT_RE = re.compile(r"(account|iban|счет|счёт|шот)\s*(?:no\.?|number|№)?\s*[:#]?\s*([A-Z0-9][A-Z0-9 ]{5,})", re.I)
HOLDER_RE = re.compile(r"(account\s+holder|client|клиент|держатель)\s*[:\-]?\s*(.+)", re.I)


_EXTRA_MARKERS = ("statement", "выписка", "остаток", "үзінді", "қалдық", "kontoauszug", "rekeningafschrift",
                  "relevé de compte", "releve de compte", "estratto conto", "extracto de cuenta",
                  "kontoutdrag", "anfangssaldo", "endsaldo", "beginsaldo", "eindsaldo",
                  "extracto bancário", "extracto bancario", "bankafschrift",
                  "account activity", "current account statement")

# Titles that, when they appear at the top of a page, should win over a later
# "Rechnung" / "factuur" mention in a booking description.
_STRONG_TITLES = (
    "bank statement", "account statement", "statement of account",
    "kontoauszug", "umsatzübersicht", "umsatzuebersicht", "rekeningafschrift", "relevé de compte", "releve de compte",
    "estratto conto", "extracto de cuenta", "extracto bancário", "extracto bancario",
    "kontoutdrag", "выписка", "шот үзіндісі", "банктік көшірме",
    "bankafschrift", "account activity", "current account statement",
)


def has_statement_marker(text: str) -> bool:
    low = text.lower()
    return any(hint in low for hint in STATEMENT_HINTS + _EXTRA_MARKERS)


def strong_statement_title(text: str) -> bool:
    """True when one of the first lines is a statement title, not a mid-page booking word."""
    lines = [ln.strip().lower() for ln in text.splitlines() if ln.strip()]
    head = lines[:8]
    for title in _STRONG_TITLES:
        for ln in head:
            if ln == title or ln.startswith(title) or (len(ln) < 40 and title in ln):
                return True
    return False


def looks_like_statement(text: str) -> int:
    score = 0
    low = text.lower()
    for hint in STATEMENT_HINTS:
        if hint in low:
            score += 3
    if strong_statement_title(text):
        score += 6
    if IBAN_RE.search(text.replace(" ", "")):
        score += 2
    if re.search(
        r"\b(debit|debet|d[eé]bit[o]?|credit|cr[eé]dit[o]?|дебет|кредит|soll|haben|"
        r"money\s+out|money\s+in|paid\s+out|paid\s+in|cargo|abono|dare|avere|"
        r"uitgaven|inkomsten|uttag|ins[aä]ttning)\b",
        low,
    ):
        score += 1
    if re.search(
        r"\b(opening balance|closing balance|starting balance|ending balance|"
        r"anfangssaldo|endsaldo|beginsaldo|eindsaldo|остаток|қалдық|"
        r"saldo inicial|saldo final|solde d['’]ouverture|ing[åa]ende saldo)\b",
        low,
    ):
        score += 2
    return score


def _balance_kind(label: str) -> Optional[str]:
    low = label.lower()
    if re.search(
        r"opening|starting|входящ|начальн|anfang|begin|бастапқы|"
        r"ouverture|inicial|iniziale|abertura|ing[åa]ende|на\s+начало",
        low,
    ):
        return "opening"
    if re.search(
        r"closing|ending|исходящ|конечн|endsaldo|eindsaldo|\bend\b|соңғы|"
        r"cl[ôo]ture|cierre|finale|encerramento|utg[åa]ende|на\s+конец",
        low,
    ):
        return "closing"
    return None


def _parse_tx(line: str) -> Optional[dict]:
    date = parse_date(line)
    if not date:
        return None
    tokens = [p for p in re.split(r"\s{2,}|\t", line.strip()) if p]
    if len(tokens) < 2:
        tokens = line.strip().split()
    numbers = []
    for tok in tokens:
        n = parse_number(tok)
        if n is not None and re.search(r"\d", tok) and parse_date(tok) is None:
            numbers.append(n)
    if not numbers:
        return None
    # drop the date digits already consumed if they leaked as numbers? parse_date on a date token returns a date
    debit = credit = amount = balance = None
    if len(numbers) >= 3:
        # debit, credit, balance  or  amount, balance
        if len(numbers) >= 4:
            debit, credit, amount, balance = numbers[-4], numbers[-3], numbers[-2], numbers[-1]
        else:
            a, b, c = numbers[-3], numbers[-2], numbers[-1]
            # typical: debit/credit, amount? or debit, credit, balance
            debit, credit, balance = a, b, c
            if debit and credit:
                amount = credit - debit
            else:
                amount = credit if credit else -debit if debit else None
    elif len(numbers) == 2:
        amount, balance = numbers[0], numbers[1]
        if amount >= 0:
            credit = amount
            debit = 0.0
        else:
            debit = -amount
            credit = 0.0
    else:
        amount = numbers[0]
        if amount >= 0:
            credit, debit = amount, 0.0
        else:
            debit, credit = -amount, 0.0

    # description: strip date and trailing numbers
    desc = line.strip()
    desc = re.sub(r"^\s*\d{1,2}[./-]\d{1,2}[./-]\d{2,4}\s*", "", desc)
    desc = re.sub(r"^\s*\d{4}-\d{1,2}-\d{1,2}\s*", "", desc)
    desc = re.sub(r"([\d\s.,]+)$", "", desc).strip(" -–")
    if not desc:
        desc = "(no description)"
    return {
        "date": date,
        "description": desc,
        "debit": debit,
        "credit": credit,
        "amount": amount,
        "balance": balance,
    }


_ACCT_NO_RE = re.compile(
    r"(?:account|iban|сч[её]т|шот)\s*(?:no\.?|number|№)?\s*[:#]\s*([A-Z0-9][A-Z0-9 \-]{5,})", re.I)


def _account_on_line(line: str) -> Optional[str]:
    """Account identifier printed on one line: an IBAN, or a labelled number with 6+ digits."""
    iban = IBAN_RE.search(line.replace(" ", ""))
    if iban:
        return iban.group(1)
    m = _ACCT_NO_RE.search(line)
    if m:
        value = re.sub(r"[\s\-]", "", m.group(1))
        if sum(ch.isdigit() for ch in value) >= 6:
            return value
    return None


def split_accounts(text: str) -> list[tuple[str, str]]:
    """Split a statement that covers several accounts into (account, section text) pairs.

    A new section starts on a line that names an account different from the current one,
    and is kept only when every section has its own opening balance. Returns [] for a
    single-account statement (the account number repeated in page headers does not split).
    """
    lines = text.splitlines()
    starts: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        acct = _account_on_line(line)
        if acct and (not starts or starts[-1][1] != acct):
            starts.append((i, acct))
    if len({a for _, a in starts}) < 2:
        return []
    sections = []
    for n, (i, acct) in enumerate(starts):
        begin = 0 if n == 0 else i
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        sections.append((acct, "\n".join(lines[begin:end])))
    if not all(_has_opening(sec) for _, sec in sections):
        return []
    return sections


def _has_opening(section: str) -> bool:
    if statement_table.OPENING_RE.search(section):
        return True
    return any(_balance_kind(m.group(1)) == "opening" for m in BAL_RE.finditer(section))


_RANK = {"ok": 0, "NEEDS_REVIEW": 1, "NO_ROWS": 2}


def parse_statement(text: str, plain_text: Optional[str] = None) -> dict:
    """Parse a statement. `text` is layout-mode text; `plain_text` (optional) is used by the
    older line-by-line reader when no table header is recognised.

    A file with several accounts (one section per account, each with its own opening
    balance) is read section by section; see `accounts` in the result."""
    sections = split_accounts(text)
    if sections:
        return _parse_multi(sections)
    return _parse_single(text, plain_text)


def _parse_multi(sections: list[tuple[str, str]]) -> dict:
    accounts = []
    header = None
    for acct, sec in sections:
        lines = sec.splitlines()
        found = statement_table.find_header(lines)
        if found:
            header = lines[found[0]]
        elif header:
            # table header printed once for the whole file: reuse it for this section
            sec = header + "\n" + sec
        part = _parse_single(sec, None)
        part["account"] = acct
        for tx in part["transactions"]:
            tx["account"] = acct
        accounts.append(part)
    status = max((a["status"] for a in accounts), key=lambda s: _RANK.get(s, 3))
    issues = [f"account {a['account']}: {msg}" for a in accounts for msg in a["validation_issues"]]
    holders = {a["account_holder"] for a in accounts if a.get("account_holder")}
    currencies = {a["currency"] for a in accounts if a.get("currency")}
    dates = [p for a in accounts if a.get("period") for p in (a["period"]["from"], a["period"]["to"])]
    return {
        "doc_type": "bank_statement",
        "status": status,
        "account_holder": holders.pop() if len(holders) == 1 else None,
        "account": "; ".join(a["account"] for a in accounts),
        "currency": currencies.pop() if len(currencies) == 1 else None,
        "period": {"from": min(dates), "to": max(dates)} if dates else None,
        "opening_balance": None,
        "closing_balance": None,
        "accounts": [{k: v for k, v in a.items() if k != "transactions"} | {"transactions": len(a["transactions"])}
                     for a in accounts],
        "transactions": [tx for a in accounts for tx in a["transactions"]],
        "validation_ok": status == "ok",
        "validation_issues": issues,
    }


def _parse_single(text: str, plain_text: Optional[str] = None) -> dict:
    rows = statement_table.read_rows(text)
    if rows:
        opening, closing = statement_table.labelled_balances(text)
        holder, account = _holder_account(text, statement_table.holder_of(text))
        return _finish(text, rows, opening, closing, holder, account)
    return _parse_lines(plain_text or text)


def _parse_lines(text: str) -> dict:
    opening = closing = None
    for m in BAL_RE.finditer(text):
        kind = _balance_kind(m.group(1))
        value = parse_number(m.group(2))
        if kind == "opening":
            opening = value
        elif kind == "closing":
            closing = value

    holder = None
    hm = HOLDER_RE.search(text)
    if hm:
        holder = hm.group(2).strip().splitlines()[0].strip()
    holder, account = _holder_account(text, holder)

    txs = []
    started = False
    for ln in text.splitlines():
        low = ln.lower()
        if re.search(r"date.{0,20}(description|narration|назначен).{0,40}(debit|credit|amount|balance|дебет|кредит)", low):
            started = True
            continue
        if not started and parse_date(ln) and parse_number(ln):
            started = True
        if not started:
            continue
        if not ln.strip():
            continue
        if re.search(r"^(opening|closing|входящ|исходящ)", low):
            continue
        tx = _parse_tx(ln)
        if tx:
            txs.append(tx)

    return _finish(text, txs, opening, closing, holder, account)


def _holder_account(text: str, holder: Optional[str]):
    account = None
    iban = IBAN_RE.search(text.replace(" ", ""))
    if iban:
        account = iban.group(1)
    else:
        am = ACCOUNT_RE.search(text)
        if am:
            account = am.group(2).strip()
    return holder, account


def _finish(text, txs, opening, closing, holder, account) -> dict:
    issues = []
    order = txs
    # statements printed newest-first: the first row carries the closing balance
    if (len(txs) > 1 and closing is not None and txs[0].get("balance") is not None
            and abs(txs[0]["balance"] - closing) <= 0.011 and abs(txs[-1]["balance"] - closing) > 0.011):
        order = list(reversed(txs))
    if txs and opening is not None:
        running = opening
        for i, tx in enumerate(order, 1):
            amt = tx["amount"]
            if amt is None:
                credit = tx["credit"] or 0.0
                debit = tx["debit"] or 0.0
                amt = credit - debit
                tx["amount"] = amt
            expected = round(running + amt, 2)
            misprint = False
            if tx["balance"] is not None and abs(expected - round(tx["balance"], 2)) > 0.05:
                nxt = order[i] if i < len(order) else None
                if nxt and nxt.get("balance") is not None and nxt.get("amount") is not None and \
                        abs(round(expected + nxt["amount"], 2) - round(nxt["balance"], 2)) <= 0.05:
                    # the next row continues from the computed balance: only this printed balance is off
                    misprint = True
                    reason = (f"printed balance {tx['balance']} looks wrong; previous {running} + amount {amt}"
                              f" = {expected} and the next row agrees")
                else:
                    reason = f"previous {running} + amount {amt} != printed balance {tx['balance']}"
                issues.append(f"tx {i}: {reason}")
                tx["ok"] = False
                tx["issue"] = reason
            else:
                tx["ok"] = True
                tx["issue"] = ""
            running = expected if misprint else (tx["balance"] if tx["balance"] is not None else expected)
        if closing is not None and abs(round(running, 2) - round(closing, 2)) > 0.05:
            issues.append(f"final running balance ({running}) != closing balance ({closing})")
    elif opening is not None and closing is not None and txs:
        net = round(sum((t["amount"] or 0) for t in txs), 2)
        if abs(round(opening + net, 2) - round(closing, 2)) > 0.05:
            issues.append(f"opening + net movement ({opening + net}) != closing ({closing})")

    dates = [t["date"] for t in txs if t.get("date")]
    period = {"from": min(dates), "to": max(dates)} if dates else None

    if not txs:
        status = "NO_ROWS"
        issues.insert(0, "no transactions found")
    elif issues:
        status = "NEEDS_REVIEW"
    else:
        status = "ok"

    return {
        "doc_type": "bank_statement",
        "status": status,
        "account_holder": holder,
        "account": account,
        "currency": detect_currency(text),
        "period": period,
        "opening_balance": opening,
        "closing_balance": closing,
        "transactions": txs,
        "validation_ok": status == "ok",
        "validation_issues": issues,
    }
