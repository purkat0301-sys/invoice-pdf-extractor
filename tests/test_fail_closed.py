"""Fail-closed status: an invoice is only "ok" when number, date and totals all check out."""
from invoice_pdf_extractor.invoice import parse_invoice

GOOD = """ACME Tools Ltd
Invoice No: INV-2041
Invoice Date: 2024-03-15

Description              Qty    Unit Price     Amount
Hammer                     2         10.00      20.00
Saw                        1         30.00      30.00

Subtotal                                        50.00
VAT 20%                                         10.00
Total                                           60.00
"""


def test_clean_invoice_is_ok():
    r = parse_invoice(GOOD)
    assert r["status"] == "ok", r["validation_issues"]
    assert (r["invoice_no"], r["invoice_date"], r["total"]) == ("INV-2041", "2024-03-15", 60.0)


def test_missing_invoice_number_needs_review():
    r = parse_invoice(GOOD.replace("Invoice No: INV-2041\n", ""))
    assert r["status"] == "NEEDS_REVIEW"
    assert any("invoice number" in i for i in r["validation_issues"])


def test_missing_date_needs_review():
    r = parse_invoice(GOOD.replace("Invoice Date: 2024-03-15\n", ""))
    assert r["status"] == "NEEDS_REVIEW"
    assert any("date" in i for i in r["validation_issues"])


def test_lines_not_matching_total_needs_review():
    r = parse_invoice(GOOD.replace("30.00      30.00", "30.00      35.00").replace("1         35.00", "1         35.00"))
    assert r["status"] == "NEEDS_REVIEW"


def test_total_off_by_more_than_tolerance_needs_review():
    r = parse_invoice(GOOD.replace("Total                                           60.00",
                                   "Total                                           61.00"))
    assert r["status"] == "NEEDS_REVIEW"


def test_total_within_tolerance_is_ok():
    r = parse_invoice(GOOD.replace("Total                                           60.00",
                                   "Total                                           60.01"))
    assert r["status"] == "ok", r["validation_issues"]


def test_implausible_vat_needs_review():
    text = GOOD.replace("VAT 20%                                         10.00",
                        "VAT 20%                                         40.00").replace(
        "Total                                           60.00", "Total                                           90.00")
    r = parse_invoice(text)
    assert r["status"] == "NEEDS_REVIEW"


def test_ambiguous_slash_date_needs_review():
    r = parse_invoice(GOOD.replace("2024-03-15", "04/05/2024"))
    assert r["status"] == "NEEDS_REVIEW"
    assert any("day-first or month-first" in i for i in r["validation_issues"])


def test_slash_date_resolved_by_other_dates_on_page():
    text = GOOD.replace("2024-03-15", "04/05/2024") + "Due Date: 04/25/2024\n"
    r = parse_invoice(text)
    assert r["invoice_date"] == "2024-04-05"
