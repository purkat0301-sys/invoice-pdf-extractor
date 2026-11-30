"""Several accounts in one statement file, and per-row failure reasons."""
import csv

import pytest
from fpdf import FPDF

from invoice_pdf_extractor import extract_path
from invoice_pdf_extractor.export import write_outputs
from invoice_pdf_extractor.statement import parse_statement, split_accounts

HEADER = "Date         Description          Debit      Credit      Balance"


def _section(iban, opening, closing, rows):
    out = [f"Account: {iban}", f"Opening balance: {opening:.2f}"]
    out.append(HEADER)
    for date, desc, debit, credit, bal in rows:
        d = f"{debit:.2f}" if debit else ""
        c = f"{credit:.2f}" if credit else ""
        out.append(f"{date:<13}{desc:<21}{d:>5}{c:>12}{bal:>12.2f}")
    out.append(f"Closing balance: {closing:.2f}")
    return out


CURRENT = _section("GB33BUKB20201555555555", 100.0, 130.0, [
    ("2026-03-01", "Salary", 0, 50.0, 150.0),
    ("2026-03-02", "Coffee shop", 20.0, 0, 130.0),
])
SAVINGS = _section("GB94BARC10201530093459", 5000.0, 5250.0, [
    ("2026-03-05", "Transfer in", 0, 200.0, 5200.0),
    ("2026-03-31", "Interest", 0, 50.0, 5250.0),
])


def _text(*sections, title="ACCOUNT STATEMENT"):
    lines = [title, "Account holder: Example Trading LLP"]
    for sec in sections:
        lines += sec
    return "\n".join(lines) + "\n"


def test_two_accounts_are_read_and_checked_separately():
    got = parse_statement(_text(CURRENT, SAVINGS))
    assert got["status"] == "ok", got["validation_issues"]
    assert [a["account"] for a in got["accounts"]] == ["GB33BUKB20201555555555", "GB94BARC10201530093459"]
    assert [a["opening_balance"] for a in got["accounts"]] == [100.0, 5000.0]
    assert [a["closing_balance"] for a in got["accounts"]] == [130.0, 5250.0]
    assert [a["transactions"] for a in got["accounts"]] == [2, 2]
    assert [t["account"] for t in got["transactions"]] == ["GB33BUKB20201555555555"] * 2 + ["GB94BARC10201530093459"] * 2
    assert got["period"] == {"from": "2026-03-01", "to": "2026-03-31"}
    assert got["account_holder"] == "Example Trading LLP"


def test_error_in_second_account_is_reported_for_that_account_and_row():
    bad = [ln.replace("5250.00", "5205.00") if "Interest" in ln else ln for ln in SAVINGS]
    got = parse_statement(_text(CURRENT, bad))
    assert got["status"] == "NEEDS_REVIEW"
    assert got["accounts"][0]["status"] == "ok"
    assert got["accounts"][1]["status"] == "NEEDS_REVIEW"
    assert all(msg.startswith("account GB94BARC10201530093459: ") for msg in got["validation_issues"])
    bad_rows = [t for t in got["transactions"] if not t["ok"]]
    assert len(bad_rows) == 1 and "5205.0" in bad_rows[0]["issue"]
    assert all(t["issue"] == "" for t in got["transactions"] if t["ok"])


def test_header_printed_once_is_reused_for_later_accounts():
    savings_no_header = [ln for ln in SAVINGS if ln != HEADER]
    got = parse_statement(_text(CURRENT, savings_no_header))
    assert got["status"] == "ok", got["validation_issues"]
    assert len(got["transactions"]) == 4


def test_account_repeated_in_page_headers_does_not_split():
    lines = _text(CURRENT).splitlines()
    lines.insert(5, "Account: GB33BUKB20201555555555   Page 2")
    assert split_accounts("\n".join(lines)) == []
    got = parse_statement("\n".join(lines))
    assert "accounts" not in got
    assert got["status"] == "ok"


def test_section_without_opening_balance_does_not_split():
    no_open = [ln for ln in SAVINGS if not ln.startswith("Opening")]
    assert split_accounts(_text(CURRENT, no_open)) == []


def test_account_holder_label_is_not_an_account_number():
    assert split_accounts(_text(CURRENT)) == []


def _pdf(path, lines):
    pdf = FPDF()
    pdf.set_font("Courier", size=9)
    pdf.add_page()
    for i, ln in enumerate(lines):
        if i and i % 9 == 0:
            pdf.add_page()  # the second account starts on a new page
        pdf.cell(0, 5, ln, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(path))


def test_multi_account_pdf_end_to_end(tmp_path):
    path = tmp_path / "two_accounts.pdf"
    _pdf(path, _text(CURRENT, SAVINGS).splitlines())
    got = extract_path(path)
    assert got["doc_type"] == "bank_statement"
    assert got["status"] == "ok", got["validation_issues"]
    assert len(got["accounts"]) == 2

    out = tmp_path / "out"
    write_outputs([got], out)
    with open(out / "documents.csv", encoding="utf-8") as fh:
        docs = list(csv.DictReader(fh))
    assert [d["account"] for d in docs] == ["GB33BUKB20201555555555", "GB94BARC10201530093459"]
    assert [d["closing_balance"] for d in docs] == ["130.0", "5250.0"]
    with open(out / "transactions.csv", encoding="utf-8") as fh:
        txs = list(csv.DictReader(fh))
    assert [t["account"] for t in txs] == ["GB33BUKB20201555555555"] * 2 + ["GB94BARC10201530093459"] * 2
    assert "issue" in txs[0]


@pytest.mark.parametrize("acct_line", ["Account No: 40702810900000012345", "IBAN: KZ86125KZT5004100100"])
def test_labelled_numbers_and_ibans_are_recognised(acct_line):
    from invoice_pdf_extractor.statement import _account_on_line
    assert _account_on_line(acct_line)
