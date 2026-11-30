# Changelog

## Unreleased

## 0.8.0 - 2026-12-01

### Fixed
- Invoice numbers: labels such as `Number:`, `Número:`, Kazakh `Нөмір`; hyphenated ids after `No.`; two-token ids such as `FAT 4481`; `Factuurnummer NR-5521` no longer drops the `NR` prefix.
- Kazakh invoice tables: `сипаттама` as a description header, plus `аралық жиыны` / `төленетін сома` totals.
- Quantity-first tables (description last) now take money to the left of the description. A singular `Unit` column is no longer treated as quantity (plural `Units` still is). Italian `Q.tà` and `Totale` are recognised.
- Statement tables: `Money out` / `Money in`, `Paid out` / `Paid in`, `Soll` / `Haben`, and similar debit/credit headers; opening and closing labels including `Anfangssaldo` / `Endsaldo`, `Beginsaldo` / `Eindsaldo`, `Starting balance` / `Ending balance`.
- Document type: a statement title at the top of the page (Kontoauszug, Rekeningafschrift, Estratto conto, Extracto de cuenta, Relevé de compte, Kontoutdrag, and similar) is classified as a bank statement even when a later booking line contains “Rechnung” or “factuur”.

### Added
- Tests: `tests/test_layout_fixes.py` for the layouts above.

## 0.7.0 - 2026-11-30

### Added
- Multi-account statements: a file with several account sections (each naming its own IBAN or account number with 6+ digits, and its own opening balance) is read and balance-checked per account. The result has an `accounts` list (account, holder, currency, period, opening and closing balance, status, issues, number of rows); every transaction carries its `account`, and `documents.csv` / the Documents sheet get one row per account. A table header printed only once is reused for later sections. An account number repeated in page headers does not split the file.
- Per-row failure reasons: transactions have an `issue` column (empty when the row is fine) in `transactions.csv`, the Transactions sheet and JSON.
- CLI prints `accounts=N` for multi-account files.
- Tests: `test_multi_account.py` (text-level and generated-PDF end-to-end).

### Changed
- `transactions.csv` gains the `account` and `issue` columns.
- CI: GitHub Actions are pinned to commit SHAs, and third-party Python packages are installed with `constraints-ci.txt` (exact versions, regenerated with `uv pip compile`). No code change.
- Held-out v4 headline is now 68 / 80 fields (85.0%) on the 16 documents with independent labels only (the 4 Spanish and Italian and 3 Dutch and French self-labelled synthetics are excluded, per HELDOUT.md rule 5). 85.0% is higher than the previous 19-document figure of 81.1% only because the 3 failing Dutch and French documents were removed. On all 23 documents only 5 reach status `ok`. Seller and buyer extraction is marked experimental.

## 0.6.0 - 2026-11-29

### Added
- Line-item tables in Czech and Portuguese (Popis / Jednotek / Cena za jednotku / Celková cena; Descrição / Unidades / Preço unitário / Preço total), plus Spanish and Italian header words. When a table has a net and a gross amount column, the net one is used.
- Invoice-number labels: `Daňový doklad č.`, `Faktura č.`, `Číslo faktury`, `Fatura num.`, `Factura nº`, `Número de factura`, `Numero fattura`, and a bare `nº 2023-6013`.
- Currency markers `R$` (BRL), `Kč` (CZK), `SAR`, `PLN` / `zł`, `CHF`. `R$` is no longer counted as US dollars.
- Totals: `Gross Total`, `Net Total Amount`, `Celkem s DPH`, `Bez DPH`, `Total payable`, `Montant à payer = ...`, `Base imponible`, `Imponibile`, `Steuerbetrag`.
- Tests: `test_round4_rows_numbers.py`.
- Held-out set v4 (`heldout4/`, 23 documents, EN/DE/FR/ES/IT/NL, frozen before these changes). Held-out v3 is now a development set.

### Fixed
- Subtotal: no-break spaces inside a label ("Rechnungssumme ohne USt.") split it into cells, so the subtotal was missed and a VAT amount was read instead. A date inside a sentence ("netto bis 04.04.2018") was read as an amount.
- "Total with tax" was read as a VAT amount, which made the subtotal 0.
- When there is no subtotal label and no VAT amount, but the net line amounts add up to less than the total, the line sum is returned as the subtotal and the document is flagged for review.
- A net-total line ("Gesamtbetrag Netto") now closes the line-item table, so the VAT line below it is not read as an item.

## 0.5.0 - 2026-11-29

### Added
- `MISMATCH` status. When a PDF carries an e-invoice XML (ZUGFeRD / Factur-X CII or UBL) that disagrees with the printed page on the invoice number, date, currency, total or subtotal, the document is not `ok`. The XML values are returned in `embedded_xml` and the differences in `xml_mismatch` (both values), plus an `xml_mismatch` column in `documents.csv` / `results.xlsx`. XML with a DTD or entities is refused.
- Dates: month names in Italian, Spanish, Portuguese, Czech, Polish and Kazakh (Russian genitive too); `5 de março de 2024`, `«05» марта 2024`, `1st March 2024`, `5. 3. 2024`, `2024/03/05` and two-digit years.
- Tests: `test_dates.py`, `test_embedded_xml.py`.
- Held-out set v3 (`heldout3/`, 24 documents, EN/FR/DE/CS/PT-BR, frozen before these changes): 73.3% field accuracy; see HELDOUT.md. `scripts/benchmark_heldout.py --set heldout3`.

### Changed
- Date fail-closed: a slash or dash date with both parts 12 or less (04/05/2024) is resolved only by another date on the page or a day-first page language; otherwise it is flagged. Two-digit years, missing years and unknown month words are flagged too.
- The issue date is taken from the title line first ("Rechnung Nr. 123 vom 03.06.2026"). Reference, due, delivery and service dates, and stylesheet or "generated on" lines, are skipped.
- `document_kind` and `amount_due` are now actually written to `documents.csv` (0.4.0 declared the columns but left them empty).

## 0.4.0 - 2026-11-29

### Changed
- Fail-closed status: an invoice is `ok` only when the invoice number and a labelled, plausible date were found, and the lines, subtotal, VAT and total agree. Ambiguous slash dates (04/05/2024) are resolved from other dates on the page or flagged. Implausible VAT, and a subtotal that differs from the total with no VAT, are flagged. On the first held-out set (now a dev/regression set), "ok but wrong" went from 7 to 3. All 3 match the printed page; their embedded XML disagrees with it.
- Line-item tables stop at VAT breakdowns, document totals and payment blocks, so tax-summary rows are no longer read as items.
- Dates in amount columns and table header lines are no longer read as amounts.

### Added
- German compound column headers (Nettopreis, Nettobetrag, Einzelpreis, Gesamtpreis, Menge, Stück, ...) and more header aliases in English, German, French, Dutch, Russian and Kazakh.
- Invoice-number layouts: "Handelsrechnung (380) Nr.", "Rechnungskorrektur (384) Nr.", "Receipt # No.", Russian "Номер" / "№ счёта", French "Numéro de facture" / "Avoir n°". A reference to the original invoice ("Ursprungsbeleg-Nr") is not used.
- Invoice total vs amount due: `total` is the grand total; `amount_due` is reported separately when it differs (Zahlbetrag, Total due, A payer, К оплате).
- Credit notes (Credit note, Gutschrift, Avoir, Creditnota): amounts are reported as positive numbers and `document_kind` is `credit_note`. Correction invoices keep the printed sign.
- `document_kind` and `amount_due` columns in `documents.csv` / `results.xlsx`.
- Fresh held-out set v2 (`heldout2/`, 23 documents, frozen before these changes): 76.5% field accuracy, 2 of 23 fully correct; see HELDOUT.md. `scripts/benchmark_heldout.py --set heldout2`.
- Tests: `test_fail_closed.py`, `test_headers_multilang.py`, `test_totals_due.py`, `test_credit_note.py`.

## 0.3.0 - 2026-11-29

### Added
- Column-aware bank-statement reader (`statement_table.py`): English, Russian and Kazakh headers, optional value-date column, signed-amount or debit/credit columns, multi-page tables, descriptions that wrap onto a second line, newest-first order.
- A single mistyped printed balance is reported once ("looks wrong, the next row agrees") instead of cascading to every later row.
- Synthetic statement fixtures and tests in `tests/statements/` (self-generated, MIT). On the 20 synthetic statements: 0.2.0 read 82/433 rows correctly (2 fully correct documents), 0.3.0 reads 433/433 (20 fully correct). These are development data.
- `tests/test_no_header.py`: an `xfail(strict=True)` regression test for invoices with no table header (AWS sample), so the gap is measured and flips when fixed.

- `HELDOUT.md`, `heldout/manifest.json`, `heldout/fetch.py`, `scripts/benchmark_heldout.py`: a held-out benchmark of 143 public invoices the parser was never tuned on (ZUGFeRD corpus, Azure-Samples, a Russian synthetic test split). Result for 0.3.0: 4 fully correct documents, 51.7% of fields, line items correct on 12.9% of documents with items; the README now quotes only this number.

### Changed
- Statement parsing uses layout text first and the older plain-text line reader as a fallback.

## 0.2.0 - 2026-11-29

### Added
- `status` per document: `ok`, `NO_ROWS`, `NEEDS_REVIEW` (or `error`). `validation_ok` is now false when no rows were extracted.
- CLI exit code 3 when any document is not `ok`; `--no-fail-on-review` to opt out.
- Real-layout tests and `scripts/benchmark_real.py` on the 11 public invoices from invoice2data's test set (MIT, credited in `tests/real/`).
- Labels in Dutch, German, French and Kazakh next to English and Russian; month names in those languages; US month-first dates when day-first is impossible.
- `included` flag for "Incl. ..." rows whose amount is already part of the previous item.
- GitHub Actions CI (Python 3.10 to 3.13), README with screenshots, roadmap.

### Changed
- Text is read in pypdf layout mode so table columns stay apart; line items are mapped to the header's columns and may continue across pages.
- A document is classified as a bank statement only when it has an explicit statement marker; an IBAN or "debit" alone no longer turns an invoice into a statement.
- Totals: explicit "excl. VAT / HT / netto" labels give the subtotal; "grand total / amount due / TTC / Factuur totaal" win over a plain "total".
- Benchmark on the 11 real invoices (development set): 0.1.0 had 0/11 fully correct and 25/69 fields; 0.2.0 has 10/11 and 68/69.

## 0.1.0 - 2026-11-29

### Added
- Invoice and bank-statement extraction from text-layer PDFs with arithmetic validation.
- XLSX, CSV and JSON output; `--type` and `--password` options; 12 tests.
