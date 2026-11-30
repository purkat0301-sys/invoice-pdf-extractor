"""Regression tests for the v1-dev failure classes (invoice numbers, Kazakh
headers, qty-first tables, Money out/in, and statement titles). Fixtures are
original and are not copies of any held-out PDF."""
from invoice_pdf_extractor.extract import classify
from invoice_pdf_extractor.invoice import parse_invoice
from invoice_pdf_extractor.statement import parse_statement, strong_statement_title


def test_number_colon_label():
    text = (
        "Professional services invoice\nNumber: AX-44-2026\nDate: 2026-02-11\n"
        "Description                       Qty    Unit EUR     Amount\n"
        "Editing                             2        50.00      100.00\n"
        "Net                                                100.00\n"
        "Tax 10%                                             10.00\n"
        "Amount payable                                     110.00 EUR\n"
    )
    r = parse_invoice(text)
    assert r["invoice_no"] == "AX-44-2026"
    assert [i["amount"] for i in r["lines"]] == [100.0]
    assert r["total"] == 110.0


def test_unit_column_is_not_quantity():
    text = (
        "TAX INVOICE\nInvoice #: ZX-11\nInvoice date: 04/02/2026\nCurrency: GBP\n"
        "Qty   Description                        Unit        Line total\n"
        "2     Blue folders                         3.50           7.00\n"
        "Net amount                                            7.00\n"
        "VAT 20%                                               1.40\n"
        "Grand total                                           8.40 GBP\n"
    )
    r = parse_invoice(text)
    assert r["invoice_no"] == "ZX-11"
    assert len(r["lines"]) == 1
    assert r["lines"][0]["amount"] == 7.0
    assert r["subtotal"] == 7.0


def test_numero_colon_and_factuurnummer_keeps_nr_prefix():
    es = (
        "FACTURA\nNúmero: FAC-990\nFecha: 11/02/2026\n"
        "Descripción               Cantidad    Precio      Importe\n"
        "Mesa                            1      40,00        40,00\n"
        "Base imponible                                      40,00\n"
        "IVA 21%                                              8,40\n"
        "Importe total                                       48,40 EUR\n"
    )
    r = parse_invoice(es)
    assert r["invoice_no"] == "FAC-990"

    nl = (
        "Factuur\nFactuurnummer NR-7702\nFactuurdatum: 11-02-2026\n"
        "Omschrijving                 Aantal   Prijs        Bedrag\n"
        "Stoel                             1    20,00        20,00\n"
        "Totaal excl. BTW                                20,00\n"
        "BTW 21%                                          4,20\n"
        "Totaal incl. BTW                                24,20 EUR\n"
    )
    r = parse_invoice(nl)
    assert r["invoice_no"] == "NR-7702"


def test_no_dot_hyphenated_id_and_spaced_two_token_id():
    en = (
        "Invoice\nNo. PO-INV-21\nDate: 2026-02-11\n"
        "Qty    Unit price    Amount    Description\n"
        "3      10.00         30.00     Nails\n"
        "Subtotal                                  30.00\n"
        "VAT 0%                                     0.00\n"
        "Total                                     30.00 USD\n"
    )
    r = parse_invoice(en)
    assert r["invoice_no"] == "PO-INV-21"
    assert len(r["lines"]) == 1 and r["lines"][0]["amount"] == 30.0

    pt = (
        "Fatura\nNúmero: FAT 3320\nData de emissão: 11/02/2026\n"
        "Descrição                 Q.tà     Preço        Importo\n"
        "Lampada                      2      15,00         30,00\n"
        "Totale                                        30,00 EUR\n"
    )
    r = parse_invoice(pt)
    assert r["invoice_no"] == "FAT 3320"
    assert r["total"] == 30.0
    assert r["lines"][0]["qty"] == 2.0


def test_kazakh_sipattama_and_totals():
    text = (
        "Шот-фактура\nНөмір: ШФ-19\nКүні: 11.02.2026\n"
        "Сипаттама                    Саны     Бағасы        Сомасы\n"
        "Қорап                           4    12 000,00     48 000,00\n"
        "Жеткізу                         1     3 000,00      3 000,00\n"
        "Аралық жиыны                                   51 000,00\n"
        "ҚҚС 12%                                         6 120,00\n"
        "Төленетін сома                                 57 120,00 KZT\n"
    )
    r = parse_invoice(text)
    assert r["invoice_no"] == "ШФ-19"
    assert [i["amount"] for i in r["lines"]] == [48000.0, 3000.0]
    assert r["subtotal"] == 51000.0
    assert r["total"] == 57120.0


def test_qty_first_description_last():
    text = (
        "Invoice\nNo. QF-14\nDate: 2026-02-11\n"
        "Qty    Unit price      Amount    Description\n"
        "5      8.00            40.00     Pine boards\n"
        "1      12.50           12.50     Cutting\n"
        "Subtotal                                    52.50\n"
        "VAT 20%                                     10.50\n"
        "Total                                       63.00 EUR\n"
    )
    r = parse_invoice(text)
    assert r["invoice_no"] == "QF-14"
    assert [i["description"] for i in r["lines"]] == ["Pine boards", "Cutting"]
    assert [i["amount"] for i in r["lines"]] == [40.0, 12.5]
    assert r["total"] == 63.0


def test_money_out_money_in_statement():
    text = (
        "BANK STATEMENT\nStarting balance: 200.00\nEnding balance: 230.00\n"
        "Date          Details              Money out    Money in     Balance\n"
        "12 Feb 2026   Card payment             20.00                   180.00\n"
        "13 Feb 2026   Salary                              50.00        230.00\n"
    )
    got = parse_statement(text)
    assert len(got["transactions"]) == 2
    assert [t["amount"] for t in got["transactions"]] == [-20.0, 50.0]
    assert got["opening_balance"] == 200.0
    assert got["closing_balance"] == 230.0


def test_kontoauszug_title_wins_over_rechnung_in_booking():
    text = (
        "Kontoauszug\nIBAN DE89370400440532013000\n"
        "Anfangssaldo: 1.000,00\nEndsaldo: 880,00\n"
        "Datum       Buchungtext                  Soll        Haben       Saldo\n"
        "02.02.2026  Zahlung Rechnung 441         120,00                    880,00\n"
    )
    assert strong_statement_title(text)
    assert classify(text) == "bank_statement"
    got = parse_statement(text)
    assert got["opening_balance"] == 1000.0
    assert got["closing_balance"] == 880.0
    assert len(got["transactions"]) == 1
    assert got["transactions"][0]["amount"] == -120.0


def test_rekeningafschrift_title_wins_over_factuur_in_booking():
    text = (
        "Rekeningafschrift\nIBAN NL91ABNA0417164300\n"
        "Beginsaldo: 500,00\nEindsaldo: 470,00\n"
        "Datum       Omschrijving                 Debet       Credit      Saldo\n"
        "03.02.2026  Betaling factuur 88           30,00                    470,00\n"
    )
    assert classify(text) == "bank_statement"
    got = parse_statement(text)
    assert got["opening_balance"] == 500.0
    assert got["closing_balance"] == 470.0
    assert len(got["transactions"]) == 1
    assert got["transactions"][0]["amount"] == -30.0


def test_estratto_conto_and_paid_out_in():
    it = (
        "Estratto conto\nIBAN IT60X0542811101000000123456\n"
        "Saldo iniziale: 800,00\nSaldo finale: 850,00\n"
        "Data        Descrizione                  Dare        Avere       Saldo\n"
        "11/02/2026  Stipendio                                50,00        850,00\n"
    )
    assert classify(it) == "bank_statement"
    got = parse_statement(it)
    assert got["opening_balance"] == 800.0
    assert got["closing_balance"] == 850.0
    assert len(got["transactions"]) == 1
    assert got["transactions"][0]["amount"] == 50.0

    en = (
        "Current account statement\nStarting balance: 100.00\nEnding balance: 90.00\n"
        "Date          Details              Paid out     Paid in      Balance\n"
        "2026-02-11    Groceries                10.00                    90.00\n"
    )
    assert classify(en) == "bank_statement"
    got = parse_statement(en)
    assert got["opening_balance"] == 100.0 and got["closing_balance"] == 90.0
    assert got["transactions"][0]["amount"] == -10.0
