"""v0.6.0: Czech / Portuguese line tables, invoice-number labels, subtotal detection and currency markers.
The texts are written for the tests; they mimic layouts, they are not copies of any held-out file."""
import pytest

from invoice_pdf_extractor.invoice import STATUS_OK, parse_invoice
from invoice_pdf_extractor.numbers import detect_currency, parse_number

CS = """\
Faktura - daňový doklad č.: FV-2024-118
Dodavatel                                          Datum vystavení: 26. 9. 2024
Seznam položek
Popis                                Jednotek   Cena za jednotku    Celková cena     DPH   Celková cena s daní
Montáž police                             5 h          30,00 Kč         150,00 Kč   21 %             181,50 Kč
Dubový stůl                             2 ks        1 000,00 Kč       2 000,00 Kč   21 %           2 420,00 Kč
Rozpis DPH
Sazba DPH    DPH          Bez DPH        S DPH
21.00%       451,50 Kč    2 150,00 Kč    2 601,50 Kč
                                                     Celkem s DPH: 2 601,50 Kč
"""

PT = """\
Fatura num.: FT-7781
Fornecedor                                  Data de emissão: 18 de out. de 2024
Relação de itens
Descrição                     Unidades     Preço unitário      Preço total
Pão de queijo (kg)               8 kg        R$ 25,00          R$ 200,00
Frete                            1 un       R$ 1.250,50       R$ 1.250,50
                                                        Total: R$ 1.450,50
"""

EN_RATE_TABLE = """\
Taxable invoice num.: TX-2025-31
Date of issue: 13 January 2025
Description           Units   Price per one   Total price    Tax   Total price with tax
Consulting hours      4 pcs         $645.00     $2,580.00   10 %              $2,838.00
Oak shelving unit        3h          $59.00       $177.00    0%                 $177.00
Breakdown VAT
VAT rate      Tax       Without VAT      With VAT
10.00%      $258.00      $2,580.00      $2,838.00
0.00%         $0.00        $177.00        $177.00
                                       Total with tax: $3,015.00
"""


def test_czech_rows_number_total_currency():
    r = parse_invoice(CS)
    assert r["invoice_no"] == "FV-2024-118"
    assert [i["amount"] for i in r["lines"]] == [150.0, 2000.0]  # net column, not "s daní"
    assert r["total"] == 2601.5
    assert detect_currency(CS) == "CZK"


def test_portuguese_rows_number_total_currency():
    r = parse_invoice(PT)
    assert r["invoice_no"] == "FT-7781"
    assert [i["amount"] for i in r["lines"]] == [200.0, 1250.5]
    assert r["total"] == 1450.5 and r["subtotal"] == 1450.5
    assert detect_currency(PT) == "BRL"


def test_total_with_tax_is_not_a_vat_amount_and_subtotal_from_lines_is_flagged():
    r = parse_invoice(EN_RATE_TABLE)
    assert r["invoice_no"] == "TX-2025-31"
    assert [i["amount"] for i in r["lines"]] == [2580.0, 177.0]
    assert r["total"] == 3015.0
    assert r["subtotal"] == 2757.0
    assert r["status"] != STATUS_OK
    assert any("sum of the lines" in x for x in r["validation_issues"])


def test_no_break_spaces_inside_labels():
    text = ("Rechnung Nr. R-55\nRechnungsdatum: 05.03.2018\n"
            "Beschreibung          Menge   Einzelpreis   Gesamtpreis\nWare A                    1        100,00        100,00\n\n"
            "Rechnungssumme\u00a0ohne\u00a0USt.        100,00\nSteuerbetrag in  EUR    19,00\nBruttosumme              119,00\n")
    r = parse_invoice(text)
    assert (r["subtotal"], r["vat"], r["total"]) == (100.0, 19.0, 119.0)


def test_payment_terms_date_is_not_a_subtotal():
    text = ("Rechnung Nr. R-56\nRechnungsdatum: 05.03.2018\n"
            "Beschreibung          Menge   Einzelpreis   Gesamtpreis\nWare A                    1        100,00        100,00\n\n"
            "Nettobetrag     100,00\nMwSt 19 %        19,00\nGesamtbetrag    119,00\n"
            "Zahlbar innerhalb 30 Tagen netto bis 04.04.2018, 3% Skonto bis 15.03.2018\n")
    r = parse_invoice(text)
    assert r["subtotal"] == 100.0


@pytest.mark.parametrize("label,expected", [
    ("FACTURE\n  nº 2023-6013", "2023-6013"),
    ("Factura nº: A-2024-77", "A-2024-77"),
    ("Numero fattura: 2024/118", "2024/118"),
    ("Número de factura: F-0091", "F-0091"),
    ("Daňový doklad č.: INV2025-7510", "INV2025-7510"),
])
def test_invoice_number_labels(label, expected):
    r = parse_invoice(label + "\nDate: 2024-03-05\nTotal 10.00\n")
    assert r["invoice_no"] == expected


def test_amount_after_equals_sign():
    text = "Facture n° F-12\nDate de facture : 31/10/2017\nTotal H.T.   100,00\nMontant à payer  =  120,00  EUR\n"
    r = parse_invoice(text)
    assert r["total"] == 120.0


@pytest.mark.parametrize("token,value", [("2 970,00 Kč", 2970.0), ("R$ 6.304,00", 6304.0), ("2,185 SAR", 2185.0), ("12,50 zł", 12.5)])
def test_new_currency_markers(token, value):
    assert parse_number(token) == value


def test_real_dollar_is_not_counted_as_us_dollar():
    assert detect_currency("Total: R$ 10.789,00  R$ 5,00  $ 1") == "BRL"
