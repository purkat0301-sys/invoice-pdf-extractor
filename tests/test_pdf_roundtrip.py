from pathlib import Path

from invoice_pdf_extractor.extract import extract_path

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_sample_invoice_pdf():
    path = EXAMPLES / "sample_invoice.pdf"
    if not path.exists():
        raise AssertionError("examples/sample_invoice.pdf is missing; run scripts/make_examples.py")
    doc = extract_path(path)
    assert doc["doc_type"] == "invoice"
    assert doc["invoice_no"] == "INV-2026-0142"
    assert doc["total"] == 63.84
    assert len(doc["lines"]) == 2
    assert doc["validation_ok"] is True


def test_sample_statement_pdf():
    path = EXAMPLES / "sample_statement.pdf"
    if not path.exists():
        raise AssertionError("examples/sample_statement.pdf is missing; run scripts/make_examples.py")
    doc = extract_path(path)
    assert doc["doc_type"] == "bank_statement"
    assert doc["opening_balance"] == 1000.0
    assert doc["closing_balance"] == 1050.0
    assert len(doc["transactions"]) >= 2
    assert doc["validation_ok"] is True
