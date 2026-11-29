"""Hybrid PDFs: when the embedded e-invoice XML and the printed page disagree, the status is MISMATCH."""
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from invoice_pdf_extractor import extract_bytes
from invoice_pdf_extractor.embedded_xml import compare, parse_invoice_xml

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample_invoice.pdf"


def cii(number="INV-2026-0142", date="20261015", total="63.84", subtotal="57.00", currency="USD"):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
 xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
 xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">
 <rsm:ExchangedDocument><ram:ID>{number}</ram:ID><ram:TypeCode>380</ram:TypeCode>
  <ram:IssueDateTime><udt:DateTimeString format="102">{date}</udt:DateTimeString></ram:IssueDateTime></rsm:ExchangedDocument>
 <rsm:SupplyChainTradeTransaction><ram:ApplicableHeaderTradeSettlement><ram:InvoiceCurrencyCode>{currency}</ram:InvoiceCurrencyCode>
  <ram:SpecifiedTradeSettlementHeaderMonetarySummation><ram:TaxBasisTotalAmount>{subtotal}</ram:TaxBasisTotalAmount>
  <ram:GrandTotalAmount>{total}</ram:GrandTotalAmount></ram:SpecifiedTradeSettlementHeaderMonetarySummation>
 </ram:ApplicableHeaderTradeSettlement></rsm:SupplyChainTradeTransaction></rsm:CrossIndustryInvoice>""".encode()


def ubl(number="INV-2026-0142", date="2026-10-15", total="63.84"):
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2">
 <cbc:ID>{number}</cbc:ID><cbc:IssueDate>{date}</cbc:IssueDate><cbc:InvoiceTypeCode>380</cbc:InvoiceTypeCode>
 <cbc:DocumentCurrencyCode>USD</cbc:DocumentCurrencyCode>
 <cac:LegalMonetaryTotal><cbc:TaxExclusiveAmount currencyID="USD">57.00</cbc:TaxExclusiveAmount>
 <cbc:TaxInclusiveAmount currencyID="USD">{total}</cbc:TaxInclusiveAmount></cac:LegalMonetaryTotal></Invoice>""".encode()


def hybrid(xml: bytes, name="factur-x.xml") -> bytes:
    writer = PdfWriter()
    writer.append(PdfReader(SAMPLE))
    writer.add_attachment(name, xml)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def test_matching_xml_keeps_ok():
    r = extract_bytes(hybrid(cii()))
    assert r["status"] == "ok", r["validation_issues"]
    assert r["embedded_xml"]["total"] == 63.84
    assert "xml_mismatch" not in r


def test_total_disagreement_is_mismatch_with_both_values():
    r = extract_bytes(hybrid(cii(total="70.00")))
    assert r["status"] == "MISMATCH"
    assert r["xml_mismatch"] == {"total": {"page": 63.84, "xml": 70.0}}
    assert r["validation_ok"] is False
    assert any("disagrees with the printed page on total" in i for i in r["validation_issues"])


def test_date_and_number_disagreement():
    r = extract_bytes(hybrid(cii(number="INV-2026-0999", date="20251015")))
    assert r["status"] == "MISMATCH"
    assert set(r["xml_mismatch"]) == {"invoice_no", "invoice_date"}
    assert r["xml_mismatch"]["invoice_date"] == {"page": "2026-10-15", "xml": "2025-10-15"}


def test_ubl_attachment_is_read():
    r = extract_bytes(hybrid(ubl(total="64.00"), name="invoice.xml"))
    assert r["status"] == "MISMATCH" and r["embedded_xml"]["format"] == "UBL"


def test_plain_pdf_has_no_xml_block():
    r = extract_bytes(SAMPLE.read_bytes())
    assert "embedded_xml" not in r and r["status"] == "ok"


def test_xml_with_doctype_is_refused():
    assert parse_invoice_xml(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><Invoice/>') is None


def test_compare_ignores_missing_page_values_and_credit_note_sign():
    xml = {"invoice_no": "A-1", "invoice_date": "2024-01-02", "currency": "EUR", "total": -10.0, "subtotal": None}
    assert compare({"invoice_no": "a1", "invoice_date": None, "currency": "eur", "total": 10.0}, xml) == {}
