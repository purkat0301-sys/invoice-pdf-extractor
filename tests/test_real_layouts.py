"""Real-layout tests on public invoices from the invoice2data test set (MIT, see tests/real/LICENSE-invoice2data.md).

Expected values come from invoice2data's own tests/compare/*.json files. These files were
also used while developing the parser, so they guard against regressions; they are not a
blind accuracy measurement.
"""
import json
import re
from pathlib import Path

import pytest

from invoice_pdf_extractor import extract_path
from invoice_pdf_extractor.cli import main as cli_main
from invoice_pdf_extractor.extract import classify
from invoice_pdf_extractor.invoice import parse_invoice

REAL = Path(__file__).parent / "real"
PDFS = sorted(REAL.glob("*.pdf"))

# Known gaps, kept visible instead of hidden: (file, field)
KNOWN_MISSES = {("AmazonWebServices.pdf", "line_count")}


def _expected(pdf):
    return json.loads(pdf.with_suffix(".json").read_text(encoding="utf-8"))[0]


def _norm(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def test_real_set_present():
    assert len(PDFS) == 11


@pytest.mark.parametrize("pdf", PDFS, ids=lambda p: p.stem)
def test_classified_as_invoice(pdf):
    assert extract_path(pdf)["doc_type"] == "invoice"


@pytest.mark.parametrize("pdf", PDFS, ids=lambda p: p.stem)
def test_never_ok_without_rows(pdf):
    got = extract_path(pdf)
    if not got["lines"]:
        assert got["status"] == "NO_ROWS"
        assert got["validation_ok"] is False
    else:
        assert got["status"] in ("ok", "NEEDS_REVIEW")


@pytest.mark.parametrize("pdf", PDFS, ids=lambda p: p.stem)
def test_fields_match_invoice2data(pdf):
    exp = _expected(pdf)
    got = extract_path(pdf)
    checks = {}
    if "invoice_number" in exp:
        checks["invoice_no"] = _norm(got["invoice_no"]) == _norm(exp["invoice_number"])
    if "date" in exp:
        checks["date"] = got["invoice_date"] == exp["date"]
    if "amount" in exp:
        checks["total"] = got["total"] is not None and abs(got["total"] - float(exp["amount"])) < 0.011
    if "amount_untaxed" in exp:
        checks["subtotal"] = got["subtotal"] is not None and abs(got["subtotal"] - float(exp["amount_untaxed"])) < 0.011
    if "currency" in exp:
        checks["currency"] = got["currency"] == exp["currency"]
    lines = [ln for ln in (exp.get("lines") or exp.get("line_items") or [])
             if not set(ln) <= {"sectionheader", "line_note"}]
    if lines:
        checks["line_count"] = len(got["lines"]) == len(lines)
    wrong = {k for k, ok in checks.items() if not ok}
    expected_wrong = {f for name, f in KNOWN_MISSES if name == pdf.name}
    assert wrong == expected_wrong


def test_line_values_coolblue():
    got = extract_path(REAL / "coolblue1.pdf")
    first = got["lines"][0]
    assert first["description"].startswith("Apple iPad Air")
    assert (first["qty"], first["unit_price"], first["amount"]) == (1.0, 399.0, 399.0)
    assert got["lines"][1]["included"] is True  # "Incl. Thuiskopieheffing" is part of the price above
    assert got["status"] == "ok"


def test_line_values_quality_hosting_spans_pages():
    got = extract_path(REAL / "QualityHosting.pdf")
    assert got["meta"]["pages"] == 2
    assert len(got["lines"]) == 7
    assert round(sum(item["amount"] for item in got["lines"]), 2) == 34.73


def test_iban_and_debit_do_not_make_an_invoice_a_statement():
    text = "Factuur\nIBAN NL58RABO0198723202\nDebit card payment\nTotaal  € 10,00\n"
    assert classify(text) == "invoice"


def test_statement_marker_still_wins():
    text = "ACCOUNT STATEMENT\nIBAN KZ454706018896313259\nOpening balance: 10.00\nClosing balance: 5.00\n"
    assert classify(text) == "bank_statement"


def test_zero_rows_is_not_ok():
    doc = parse_invoice("INVOICE\nInvoice No: A-123\nTotal   99.00\n")
    assert doc["status"] == "NO_ROWS"
    assert doc["validation_ok"] is False
    assert doc["total"] == 99.0


def test_cli_exit_code_on_no_rows(tmp_path):
    pdf = str(REAL / "free_fiber.pdf")  # totals are found, but there is no line-item table
    assert cli_main(["extract", pdf, "-o", str(tmp_path)]) == 3
    assert cli_main(["extract", pdf, "-o", str(tmp_path), "--no-fail-on-review"]) == 0
