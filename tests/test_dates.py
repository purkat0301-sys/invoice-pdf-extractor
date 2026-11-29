"""Invoice date extraction and date fail-closed rules."""
import pytest

from invoice_pdf_extractor.invoice import parse_invoice
from invoice_pdf_extractor.numbers import find_dates

BODY = """
Description              Qty    Unit Price     Amount
Widget                     2         10.00      20.00

Total                                           20.00
"""


def doc(header: str) -> dict:
    return parse_invoice("Invoice No: A-17\n" + header + "\n" + BODY)


@pytest.mark.parametrize("text,iso", [
    ("5 de março de 2024", "2024-03-05"), ("12 settembre 2023", "2023-09-12"), ("3 juni 2023", "2023-06-03"),
    ("1er avril 2024".replace("er", ""), "2024-04-01"), ("«05» марта 2024 г.", "2024-03-05"), ("7 мамыр 2024", "2024-05-07"),
    ("Mar 5, 2024", "2024-03-05"), ("1st March 2024", "2024-03-01"), ("5. 3. 2024", "2024-03-05"),
    ("2024/03/05", "2024-03-05"), ("15 de enero de 2025", "2025-01-15"), ("12. října 2024", "2024-10-12"),
])
def test_month_words_and_formats(text, iso):
    assert find_dates(text)[0]["iso"] == iso


def test_amounts_are_not_dates():
    assert find_dates("Total 12.50  15.30  1.234,56") == []


def test_title_line_date_beats_a_stylesheet_date():
    text = "Stylesheet-Version: 2.7 vom 06.05.2026\nHandelsrechnung (380) Nr. 123 vom 03.06.2026\n" + BODY
    r = parse_invoice(text)
    assert r["invoice_no"] == "123" and r["invoice_date"] == "2026-06-03"


def test_reference_invoice_date_is_skipped():
    r = parse_invoice("FACTURE N° : F2018\nDATE DE FACTURE ASSOCIÉE : 30/11/2018\nDate : 31/12/2018\n" + BODY)
    assert r["invoice_date"] == "2018-12-31"


def test_due_date_is_not_the_invoice_date():
    r = doc("Due date: 2024-04-30\nInvoice date: 2024-03-31")
    assert r["invoice_date"] == "2024-03-31"


def test_ambiguous_english_slash_date_is_flagged():
    r = doc("Date: 04/05/2024")
    assert r["status"] == "NEEDS_REVIEW"
    assert any("day-first or month-first" in i for i in r["validation_issues"])


def test_ambiguous_dash_date_is_flagged():
    r = doc("Date: 04-05-2024")
    assert any("day-first or month-first" in i for i in r["validation_issues"])


def test_other_date_on_page_settles_the_order():
    r = doc("Date: 04/05/2024\nDue Date: 04/25/2024")
    assert r["invoice_date"] == "2024-04-05"
    assert not any("day-first" in i for i in r["validation_issues"])


def test_day_first_language_settles_the_order():
    r = parse_invoice("Facture N° : F-9\nDate de facture : 04/05/2024\n\nDésignation   Quantité   Prix unitaire   Montant\n"
                      "Vis           2          10,00           20,00\n\nTotal TTC                          20,00\n")
    assert r["invoice_date"] == "2024-05-04"
    assert not any("day-first" in i for i in r["validation_issues"])


def test_dotted_date_is_day_first_without_flag():
    r = doc("Date: 04.05.2024")
    assert r["invoice_date"] == "2024-05-04"
    assert not any("day-first" in i for i in r["validation_issues"])


def test_two_digit_year_is_flagged():
    r = doc("Date: 15.03.24")
    assert r["invoice_date"] == "2024-03-15"
    assert r["status"] == "NEEDS_REVIEW"
    assert any("two-digit year" in i for i in r["validation_issues"])


def test_missing_year_is_flagged():
    r = doc("Invoice date: 15 March")
    assert r["status"] == "NEEDS_REVIEW"
    assert any("has no year" in i for i in r["validation_issues"])


def test_unknown_month_word_is_flagged():
    r = doc("Invoice date: 15 Brumaire 2024")
    assert r["status"] == "NEEDS_REVIEW"
    assert any("month word 'Brumaire' not understood" in i for i in r["validation_issues"])


def test_unambiguous_date_stays_ok():
    r = doc("Invoice Date: 2024-03-15")
    assert r["invoice_date"] == "2024-03-15" and r["status"] == "ok", r["validation_issues"]
