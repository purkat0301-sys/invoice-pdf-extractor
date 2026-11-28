"""Invoice number layouts and invoice total vs amount due."""
from invoice_pdf_extractor.invoice import parse_invoice

BASE = """Invoice No: 9001
Invoice Date: 2024-01-10

Description              Qty    Unit Price     Amount
Consulting                 1        100.00     100.00

Subtotal                                       100.00
VAT 10%                                         10.00
"""


def test_total_due_after_payment_is_not_the_invoice_total():
    r = parse_invoice(BASE + "Invoice Total                                  110.00\n"
                             "Paid                                            50.00\n"
                             "Amount Due                                      60.00\n")
    assert r["total"] == 110.0
    assert r["amount_due"] == 60.0


def test_total_due_alone_is_used_when_no_invoice_total():
    r = parse_invoice(BASE + "Total Due                                      110.00\n")
    assert r["total"] == 110.0


def test_german_zahlbetrag_vs_gesamtbetrag():
    text = BASE.replace("Subtotal", "Summe ohne USt.").replace("VAT 10%", "USt 10%")
    r = parse_invoice(text + "Gesamtbetrag der Zuschläge                       5,00\n"
                             "Gesamtbetrag                                   110,00\n"
                             "Zahlbetrag                                      80,00\n")
    assert r["total"] == 110.0 and r["subtotal"] == 100.0 and r["amount_due"] == 80.0


def test_invoice_number_after_type_code():
    r = parse_invoice("Handelsrechnung (380)   05.03.2018   Nr. 471102   vom\n" + BASE.split("\n", 1)[1]
                      + "Total 110.00\n")
    assert r["invoice_no"] == "471102"


def test_correction_invoice_number_not_the_original_reference():
    text = ("Rechnungskorrektur (384) Nr. RK21012345 vom 16.09.2018\n"
            "Ursprungsbeleg-Nr : R87654321012345\n")
    r = parse_invoice(text)
    assert r["invoice_no"] == "RK21012345"
    assert r["invoice_date"] == "2018-09-16"


def test_receipt_hash_no_label():
    r = parse_invoice("Receipt # No.: 2231-8841\nDate: 2024-02-02\nTotal 5.00\n")
    assert r["invoice_no"] == "2231-8841"
