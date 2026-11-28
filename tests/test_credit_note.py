"""Credit notes are reported as positive magnitudes with document_kind="credit_note"."""
from invoice_pdf_extractor.invoice import parse_invoice

CN = """Credit Note No: CN-12
Date: 2024-06-01

Description              Qty    Unit Price     Amount
Returned item              1        -40.00     -40.00

Subtotal                                       -40.00
VAT 25%                                        -10.00
Total                                          -50.00
"""


def test_credit_note_amounts_are_magnitudes():
    r = parse_invoice(CN)
    assert r["document_kind"] == "credit_note"
    assert (r["subtotal"], r["vat"], r["total"]) == (40.0, 10.0, 50.0)
    assert [ln["amount"] for ln in r["lines"]] == [40.0]
    assert r["invoice_no"] == "CN-12"


def test_german_gutschrift():
    r = parse_invoice(CN.replace("Credit Note No:", "Gutschrift Nr.").replace("Total ", "Gesamtbetrag"))
    assert r["document_kind"] == "credit_note"
    assert r["total"] == 50.0


def test_correction_invoice_keeps_printed_sign():
    r = parse_invoice(CN.replace("Credit Note No:", "Rechnungskorrektur Nr."))
    assert r["document_kind"] == "invoice"
    assert r["total"] == -50.0


def test_plain_invoice_kind():
    r = parse_invoice(CN.replace("Credit Note No:", "Invoice No:").replace("-", ""))
    assert r["document_kind"] == "invoice"
    assert r["total"] == 50.0
