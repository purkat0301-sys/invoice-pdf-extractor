from invoice_pdf_extractor.statement import parse_statement


SAMPLE = """
BANK STATEMENT
Account holder: Steppe Trading LLP
IBAN: KZ123456789012345678
Opening balance: 1000.00 USD

Date        Description              Debit    Credit    Balance
2026-10-01  Opening carry                 0    0.00     1000.00
2026-10-05  Payment received              0  250.00     1250.00
2026-10-12  Office rent              200.00    0.00     1050.00

Closing balance: 1050.00
"""


def test_parse_simple_statement():
    doc = parse_statement(SAMPLE)
    assert doc["account_holder"] == "Steppe Trading LLP"
    assert doc["account"] == "KZ123456789012345678"
    assert doc["opening_balance"] == 1000.0
    assert doc["closing_balance"] == 1050.0
    assert doc["currency"] == "USD"
    assert len(doc["transactions"]) >= 2
    assert doc["validation_ok"] is True
