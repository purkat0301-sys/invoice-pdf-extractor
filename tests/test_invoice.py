from invoice_pdf_extractor.invoice import parse_invoice


SAMPLE = """
INVOICE
Invoice No: INV-2026-0142
Invoice Date: 15 Oct 2026

Seller: Northwind Supplies Ltd
Buyer: Steppe Trading LLP

Description          Qty  Unit Price  Amount
Office paper A4      10     4.50      45.00
Shipping              1    12.00      12.00

Subtotal                              57.00
VAT 12%                                6.84
Total                                 63.84 USD
"""


def test_parse_simple_invoice():
    doc = parse_invoice(SAMPLE)
    assert doc["invoice_no"] == "INV-2026-0142"
    assert doc["invoice_date"] == "2026-10-15"
    assert doc["seller"] == "Northwind Supplies Ltd"
    assert doc["buyer"] == "Steppe Trading LLP"
    assert doc["currency"] == "USD"
    assert doc["subtotal"] == 57.0
    assert doc["vat"] == 6.84
    assert doc["total"] == 63.84
    assert len(doc["lines"]) == 2
    assert doc["lines"][0]["description"] == "Office paper A4"
    assert doc["lines"][0]["qty"] == 10
    assert doc["validation_ok"] is True


def test_flags_bad_line_math():
    text = SAMPLE.replace("45.00", "40.00", 1)
    doc = parse_invoice(text)
    assert doc["validation_ok"] is False
    assert any("line 1" in issue for issue in doc["validation_issues"])
