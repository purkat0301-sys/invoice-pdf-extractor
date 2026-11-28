"""German compound headers and EN/DE/FR/NL/RU/KZ header aliases."""
import pytest

from invoice_pdf_extractor.invoice import parse_invoice

ROWS = [("Schrauben", "10", "1,50", "15,00"), ("Dübel", "4", "2,50", "10,00")]


def _doc(header, labels, sep=","):
    no_label, date_label, sub_label, vat_label, tot_label = labels
    out = [f"{no_label} R-77", f"{date_label} 02.05.2024", "", header]
    for d, q, p, a in ROWS:
        out.append(f"{d:<24}{q:>6}{p.replace(',', sep):>14}{a.replace(',', sep):>14}")
    out += ["", f"{sub_label:<44}{'25,00'.replace(',', sep):>14}", f"{vat_label:<44}{'4,75'.replace(',', sep):>14}",
            f"{tot_label:<44}{'29,75'.replace(',', sep):>14}"]
    return "\n".join(out) + "\n"


CASES = {
    "de-compound": ("Artikelbeschreibung        Menge   Nettopreis   Nettobetrag",
                    ("Rechnungsnummer:", "Rechnungsdatum:", "Nettosumme", "USt 19%", "Gesamtbetrag")),
    "de-einzelpreis": ("Bezeichnung                Stück   Einzelpreis  Gesamtpreis",
                       ("Rechnung Nr.", "Datum:", "Summe netto", "MwSt 19%", "Rechnungsbetrag")),
    "fr": ("Désignation                Quantité Prix unitaire HT Montant HT",
           ("Facture N°", "Date de facturation :", "Total HT", "TVA 19%", "Total TTC")),
    "nl": ("Omschrijving               Aantal  Prijs per eenheid Totaal",
           ("Factuurnummer:", "Factuurdatum:", "Subtotaal", "BTW 19%", "Totaal incl. BTW")),
    "ru": ("Наименование товара        Кол-во  Цена за ед.  Сумма",
           ("Счет на оплату №", "Дата:", "Итого без НДС", "НДС 19%", "Итого с НДС")),
}


@pytest.mark.parametrize("case", sorted(CASES))
def test_header_aliases_read_lines_and_totals(case):
    header, labels = CASES[case]
    r = parse_invoice(_doc(header, labels))
    assert [ln["amount"] for ln in r["lines"]] == [15.0, 10.0], case
    assert r["subtotal"] == 25.0 and r["total"] == 29.75, case
    assert r["invoice_no"] == "R-77", case
    assert r["invoice_date"] == "2024-05-02", case
    assert r["status"] == "ok", (case, r["validation_issues"])


def test_vat_breakdown_after_items_is_not_a_line_item():
    text = _doc(CASES["de-compound"][0], CASES["de-compound"][1])
    text = text.replace("\nNettosumme", "\nUmsatzsteueraufschlüsselung\nSteuersatz   Basisbetrag   Steuerbetrag\n19 %   25,00   4,75\nNettosumme")
    r = parse_invoice(text)
    assert len(r["lines"]) == 2


def test_date_in_amount_column_is_not_a_subtotal():
    text = "Rechnung Nr. 5\nRechnungsdatum 15.03.2018\nNettobetrag   15.03.2018\nGesamtbetrag 10,00\n"
    r = parse_invoice(text)
    assert r["subtotal"] != 1503.2018
