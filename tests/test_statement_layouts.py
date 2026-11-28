"""Column-aware statement reader on RU / KZ / EN synthetic statements (tests/statements)."""
import json
from pathlib import Path

import pytest

from invoice_pdf_extractor import extract_path
from invoice_pdf_extractor.statement import parse_statement

DIR = Path(__file__).parent / "statements"
PDFS = sorted(DIR.glob("*.pdf"))


def test_fixture_set_present():
    assert len(PDFS) == 9


@pytest.mark.parametrize("pdf", PDFS, ids=lambda p: p.stem)
def test_rows_dates_amounts_balances(pdf):
    gt = json.loads(pdf.with_suffix(".gt.json").read_text(encoding="utf-8"))
    got = extract_path(pdf)
    assert got["doc_type"] == "bank_statement"
    rows = got["transactions"]
    assert len(rows) == len(gt["transactions"])
    for a, b in zip(rows, gt["transactions"]):
        assert a["date"] == b["date"]
        assert a["amount"] == pytest.approx(b["amount"], abs=0.006)
        assert a["balance"] == pytest.approx(b["balance"], abs=0.006)
    assert got["opening_balance"] == pytest.approx(gt["opening_balance"], abs=0.006)
    assert got["closing_balance"] == pytest.approx(gt["closing_balance"], abs=0.006)


@pytest.mark.parametrize("pdf", PDFS, ids=lambda p: p.stem)
def test_status_matches_injected_error(pdf):
    gt = json.loads(pdf.with_suffix(".gt.json").read_text(encoding="utf-8"))
    got = extract_path(pdf)
    if gt.get("injected_error_row"):
        assert got["status"] == "NEEDS_REVIEW"
        assert len(got["validation_issues"]) == 1  # one mistyped balance, reported once
    else:
        assert got["status"] == "ok"


def test_russian_descriptions_and_second_date_column():
    got = extract_path(DIR / "stm_ru_A_0.pdf")
    assert any("Оплата" in r["description"] or "Покупка" in r["description"] for r in got["transactions"])
    assert all(r["date"].startswith("2026-") for r in got["transactions"])


def test_newest_first_statement_is_chained_in_reverse():
    text = (
        "ACCOUNT STATEMENT\nOpening balance: 100.00\nClosing balance: 130.00\n"
        "Date         Description          Debit      Credit      Balance\n"
        "2026-01-03   Salary                          50.00       130.00\n"
        "2026-01-02   Coffee               20.00                   80.00\n"
        "2026-01-01   Refund                          0.00        100.00\n"
    )
    got = parse_statement(text)
    assert got["status"] == "ok", got["validation_issues"]
    assert [t["amount"] for t in got["transactions"]] == [50.0, -20.0, 0.0]


def test_table_without_balance_column_falls_back_to_line_reader():
    plain = ("Opening balance: 100.00\nClosing balance: 110.00\n"
             "Date  Description  Debit  Credit\n"
             "2026-01-01  Salary  0.00  10.00\n")
    got = parse_statement(plain, plain)
    assert len(got["transactions"]) == 1 and got["transactions"][0]["date"] == "2026-01-01"
