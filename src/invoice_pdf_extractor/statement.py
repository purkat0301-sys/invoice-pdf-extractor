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
)
BAL_RE = re.compile(
    r"(opening\s+balance|closing\s+balance|входящ\w*\s+остаток|исходящ\w*\s+остаток|"
    r"начальн\w*\s+остаток|конечн\w*\s+остаток)\s*[:\-]?\s*([^\n]+)",
    re.IGNORECASE,
)
IBAN_RE = re.compile(r"\b([A-Z]{2}\d{2}[A-Z0-9]{10,30})\b")
ACCOUNT_RE = re.compile(r"(account|iban|счет|счёт|шот)\s*(?:no\.?|number|№)?\s*[:#]?\s*([A-Z0-9][A-Z0-9 ]{5,})", re.I)
HOLDER_RE = re.compile(r"(account\s+holder|client|клиент|держатель)\s*[:\-]?\s*(.+)", re.I)


_EXTRA_MARKERS = ("statement", "выписка", "остаток", "үзінді", "қалдық", "kontoauszug", "rekeningafschrift",
                  "relevé de compte", "releve de compte")


def has_statement_marker(text: str) -> bool:
    low = text.lower()
    return any(hint in low for hint in STATEMENT_HINTS + _EXTRA_MARKERS)


def looks_like_statement(text: str) -> int:
    score = 0
    low = text.lower()
    for hint in STATEMENT_HINTS:
        if hint in low:
            score += 3
    if IBAN_RE.search(text.replace(" ", "")):
        score += 2
    if re.search(r"\b(debit|credit|дебет|кредит)\b", low):
        score += 1
    if re.search(r"\b(opening balance|closing balance|остаток)\b", low):
        score += 2
    return score


def _balance_kind(label: str) -> Optional[str]:
    low = label.lower()
    if re.search(r"opening|входящ|начальн", low):
        return "opening"
    if re.search(r"closing|исходящ|конечн", low):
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


def parse_statement(text: str, plain_text: Optional[str] = None) -> dict:
    """Parse a statement. `text` is layout-mode text; `plain_text` (optional) is used by the
    older line-by-line reader when no table header is recognised."""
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
                    issues.append(f"tx {i}: printed balance {tx['balance']} looks wrong; "
                                  f"previous {running} + amount {amt} = {expected} and the next row agrees")
                else:
                    issues.append(
                        f"tx {i}: previous {running} + amount {amt} != printed balance {tx['balance']}"
                    )
                tx["ok"] = False
            else:
                tx["ok"] = True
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
