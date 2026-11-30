> **Need to get invoices and bank statements out of PDFs and into Excel without retyping? Start here.**
> invoice-pdf-extractor reads digital PDFs on your own machine, pulls out totals, line items and transactions, and checks the arithmetic for you.

<div align="center">

# invoice-pdf-extractor

**Text-layer invoice and bank-statement PDFs to Excel, CSV and JSON, with built-in math checks.**

[![CI](https://github.com/purkat0301-sys/invoice-pdf-extractor/actions/workflows/ci.yml/badge.svg)](https://github.com/purkat0301-sys/invoice-pdf-extractor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB.svg)](pyproject.toml)

<table>
<tr>
<td align="center"><b>Input: a digital PDF</b><br><img src="docs/sample_invoice.png" alt="sample invoice PDF" width="300"></td>
<td align="center"><b>Output: checked rows</b><br><img src="docs/demo.png" alt="extraction output" width="560"></td>
</tr>
</table>

<sub>Left: synthetic sample from <a href="examples">examples/</a>. Right: a run on the 11 development invoices in <a href="tests/real">tests/real/</a> (invoice2data test set, MIT). See <a href="#benchmark">Benchmark</a> for the held-out score.</sub>

</div>

---

## Why

Copying invoice totals and statement lines by hand is slow and error-prone. Template-based extractors need a new template for every supplier.
This tool needs **no templates**: it finds the common fields, then **proves** the numbers add up, so you only look at the rows that do not.
When it finds no line items, it says so (`NO_ROWS`) instead of reporting success.

## Features

- 🧾 **Invoices**: number, date, subtotal, VAT, total, and line items for tables with a header row. Seller and buyer extraction is experimental (often empty or wrong; see Limitations)
- 🧭 **Column-aware tables**: numbers are mapped to the header's columns (qty, price, discount, tax, amount), continuation lines join the description, tables can continue on the next page
- 🚦 **Fail-closed status per document**: `ok` only when the invoice number and an unambiguous, labelled date were found and the lines, subtotal, VAT and total agree (0.05 tolerance). Otherwise `NEEDS_REVIEW` with the reason, `NO_ROWS` when no line items were found, or `MISMATCH` when the PDF carries an e-invoice XML (ZUGFeRD / Factur-X / UBL) that disagrees with the printed page. The CLI exits with code 3 when any document is not `ok`
- 📅 **Dates fail closed**: `04/05/2024` with no day-first or month-first signal on the page, a two-digit year, a missing year or a month word it does not know all give `NEEDS_REVIEW` instead of a guess
- 🔁 **Embedded XML cross-check**: for hybrid PDFs the XML values are returned in `embedded_xml`, and any disagreement on number, date, currency, total or subtotal is listed in `xml_mismatch` with both values
- 🧮 **Invoice total vs amount due** are kept apart (`total` is the grand total, `amount_due` is added when the page shows a different payable amount); credit notes are reported as positive amounts with `document_kind: credit_note`
- 🗣️ **Labels in English, Russian, Kazakh, Dutch, German and French**, plus Czech, Portuguese, Spanish and Italian invoice numbers, totals and table headers (for example `Factuurnummer`, `Rechnungsdatum`, `Total TTC`, `Exclusief BTW`, `Итого к оплате`, `Daňový doklad č.`, `Preço total`), including German compound column headers such as `Nettopreis`, `Nettobetrag`, `Einzelpreis`
- 🏦 **Bank statements**: account / IBAN, opening and closing balance, and every transaction row with a date and amounts
- 🗂️ **Several accounts in one file**: when each account section prints its own account number or IBAN and opening balance, every account is read and balance-checked on its own; `documents.csv` gets one row per account and every transaction carries its `account`
- 🔎 **Per-row failure reasons**: a transaction that breaks the balance chain gets the reason in an `issue` column (for example `previous 5200.0 + amount 50.0 != printed balance 5205.0`)
- ✅ **Arithmetic checks**: `qty × price = amount`, lines = subtotal, subtotal + VAT = total, previous balance + amount = printed balance
- 📊 **Outputs**: `results.xlsx` (failed rows highlighted), `documents.csv`, `invoice_lines.csv`, `transactions.csv`, `results.json`
- 🌍 **Number and date formats**: `1,234.56`, `1 234,56`, `1.234,56`, `(1,234.56)`, `31.10.2026`, `2026-10-31`, `03/20/2023`, `15 Oct 2026`, `7. Mai 2014`, `02 Juillet 2015`, `5 de março de 2024`, `12 settembre 2023`, `«05» марта 2024`, `5. 3. 2024`; month names in English, German, French, Dutch, Italian, Spanish, Portuguese, Russian, Kazakh, Czech and Polish; `$ € ₸ ₽ £ ₹ Rs` recognized
- 🔒 **Local only**: no upload, no external API; `--password` for encrypted PDFs (never written to output)

## Quick start

```bash
pip install git+https://github.com/purkat0301-sys/invoice-pdf-extractor
invoice-pdf extract invoice.pdf statement.pdf -o out
```

Open `out/results.xlsx`. Rows that fail a check are highlighted, and every document has a `status` column.

## How it works

```mermaid
flowchart LR
    A[PDF with text layer] --> B[layout text per page<br/>columns kept]
    B --> C{document type<br/>auto / forced}
    C -- invoice --> D[labelled fields +<br/>column-mapped line items]
    C -- bank statement --> E[account, balances, transactions]
    D & E --> F[parse numbers and dates]
    F --> G[arithmetic validation]
    G --> S{status}
    S --> H[XLSX / CSV / JSON]
```

A document is only called a bank statement when it carries an explicit statement marker (such as "bank statement", "opening balance" or "выписка"); an IBAN or the word "debit" alone is not enough, because many invoices print both.

| Flag | Meaning |
|---|---|
| `-o`, `--out` | Output folder (default `out`) |
| `--type auto\|invoice\|bank_statement` | Force the document type |
| `--password` | Password for an encrypted PDF |
| `--no-fail-on-review` | Exit 0 even if a document is `NO_ROWS`, `NEEDS_REVIEW` or `MISMATCH` |

| Exit code | Meaning |
|---|---|
| 0 | every document is `ok` |
| 1 | a file could not be read (not a PDF, wrong password, no text layer) |
| 3 | at least one document is `NO_ROWS`, `NEEDS_REVIEW` or `MISMATCH` |

## Benchmark

**Held-out result (set v4, scored once on v0.6.0, frozen before any v0.6.0 change): 68 of 80 fields correct (85.0%), 9 of 16 documents fully correct, line items right on 12 of 16, 3 documents `ok` and all 3 right.** This is the headline figure under rule 5 in [HELDOUT.md](HELDOUT.md): it keeps only documents whose labels come from an independent source. It leaves out 7 synthetic invoices whose labels I wrote myself (4 Spanish and Italian invoice-maker documents, and 3 Dutch and French ledger-rail documents). On all 23 documents only 5 reach status `ok` (11 `NEEDS_REVIEW`, 5 `NO_ROWS`, 2 `MISMATCH`); none of those 5 were wrong. The figure on all 23, 95 of 115 fields (82.6%), is secondary: it is raised by the 4 Spanish and Italian documents and lowered by the 3 Dutch and French documents, which all failed. 85.0% is higher than the earlier 19-document figure of 77 / 95 (81.1%) only because those 3 failing documents were removed, not because the parser improved. The set is small, and 7 of its 16 headline documents are synthetic, so treat the number as a rough figure, not a market-wide accuracy. Details, sources and hashes are in [HELDOUT.md](HELDOUT.md).

| Held-out v4, 16 documents with independent labels only | v0.5.0 | v0.6.0 |
|---|---|---|
| Invoice number | 12 / 16 | 13 / 16 |
| Invoice date | 15 / 16 | 15 / 16 |
| Currency | 16 / 16 | 16 / 16 |
| Total (grand total, not amount due) | 11 / 16 | 12 / 16 |
| Subtotal | 12 / 16 | 12 / 16 |
| **All fields** | **66 / 80 (82.5%)** | **68 / 80 (85.0%)** |
| Documents fully correct | 5 / 16 | 9 / 16 |
| Line items correct (count and every amount) | 6 / 16 | 12 / 16 |
| Status `ok` / `NEEDS_REVIEW` / `NO_ROWS` / `MISMATCH` | 3 / 10 / 2 / 1 | 3 / 9 / 2 / 2 |
| Documents `ok` but wrong | 0 | 0 |

Secondary figures, not headlines: on all 23 documents v0.6.0 gets 95 / 115 fields (82.6%), 11 documents fully correct, line items right on 16 of 23, against 85 / 115 (73.9%), 5 and 6 for v0.5.0. Status on all 23: 5 `ok`, 11 `NEEDS_REVIEW`, 5 `NO_ROWS`, 2 `MISMATCH`. On the 19 documents that only leave out the 4 Spanish and Italian ones, the score is 77 / 95 (81.1%). The 4 Spanish and Italian documents went from 10 / 20 to 18 / 20 fields, which is most of the rise from v0.5.0 to v0.6.0 on the full set.

Caveats, read before relying on the number:

- **7 of the 16 headline documents are synthetic.** 9 documents are public samples whose ground truth is their embedded CII or UBL XML (6 repositories, never used before; English, German and French). On those 9, 35 / 45 fields were right and 3 documents were fully correct. 7 are rendered with three third-party [Typst](https://typst.app/universe) invoice templates (invoice-maker in English and German, ledger-rail in English, rubrol-invoice in English) and random data; on those, 33 / 35 fields were right and 6 documents were fully correct.
- **Labels written by me are outside the headline.** The Spanish, Italian, Dutch and French labels of the synthetic part were written by the same developer who wrote the v0.6.0 parser changes, through the templates' translation hooks. All 7 of those documents (groups `B:invoice-maker-es`, `B:invoice-maker-it`, `B:ledger-rail-nl`, `B:ledger-rail-fr`) are excluded from the headline. The English ledger-rail document stays, because it uses the template's own English labels; it still failed (`NO_ROWS`).
- The ledger-rail layout (4 documents: one English in the headline, three Dutch and French excluded) returned no line items, no invoice number and a wrong total: its invoice number has no label, and its table header and "Total due" label come out letter-spaced in the text layer (`D E S C R I P T I O N`), so they are not recognised.
- There are still no Russian, Kazakh, Czech or Portuguese documents in v4. Czech and Portuguese tables were fixed using held-out v3, which is now a development set.
- From now on, labels for hidden test sets come only from independent sources (see the rules in [HELDOUT.md](HELDOUT.md)).
- Reproduce: `python heldout4/fetch.py`, then `python scripts/benchmark_heldout.py --set heldout4` (all 23 documents; the headline subset is listed in HELDOUT.md). Manifest SHA256: `cd74a00d0a1409f55a43a12554d68209c90f2b86f4481b1b48f5413d2850f7b7`.

### Former held-out sets (now development / regression sets, not claims)

- **v3** (24 invoices: English, French, German, Czech, Brazilian Portuguese; [heldout3/manifest.json](heldout3/manifest.json)) was scored once on v0.5.0: 88 / 120 fields (73.3%), 2 documents fully correct, 0 `ok` but wrong. Its Czech and Portuguese tables and its invoice-number and subtotal misses were then used to build v0.6.0, so it is a development set now.
- **v2** (23 German ZUGFeRD-family invoices, [heldout2/manifest.json](heldout2/manifest.json)) was scored once on v0.4.0: 88 / 115 fields (76.5%), invoice date right on 3 of 23, 2 documents `ok` but wrong. Its date failures were then used to build v0.5.0: on it, v0.5.0 gets the date right on 23 of 23 and 108 / 115 fields, with 0 `ok` but wrong. That is a development number.
- **v1** (143 public invoices, [heldout/manifest.json](heldout/manifest.json)) was scored once on v0.3.0: 369 / 714 fields (51.7%), 7 `ok` but wrong. On it, v0.6.0 gets 667 / 714 fields (93.4%), 85 documents fully correct, 0 `ok` but wrong; 15 documents return `MISMATCH` (the page reading and the embedded XML disagree on at least one key field). Its subtotal misses were used to build v0.6.0, so this is development data and overstates accuracy.

### Development set (not a claim)

While building 0.2.0 the parser was tuned on the 11 invoices in `tests/real/` (from [invoice2data](https://github.com/invoice-x/invoice2data)'s `tests/compare` folder, MIT, Copyright (c) 2015 Manuel Riel; see [the license copy](tests/real/LICENSE-invoice2data.md)). `python scripts/benchmark_real.py` still passes 10 of 11 on them, but that is a regression guard for files the parser was written against. It says nothing about unseen invoices; use the held-out v4 table above.

## Compared with invoice2data

Inspired by [invoice-x/invoice2data](https://github.com/invoice-x/invoice2data) (MIT), the well-known template-based extractor, and by open requests there such as a REST API ([#188](https://github.com/invoice-x/invoice2data/issues/188)) and multi-page handling ([#202](https://github.com/invoice-x/invoice2data/issues/202)). The code here is written from scratch.

| | invoice-pdf-extractor | invoice2data |
|---|---|---|
| Setup per supplier | none (no templates) | a YAML template per supplier |
| Bank statements | ✅ | not built in (invoice-focused) |
| Arithmetic validation | ✅ lines, VAT, running balance | not built in |
| Excel output with highlighted errors | ✅ | CSV / JSON / XML |
| Scanned PDFs (OCR) | ❌ | ✅ with OCR backends |
| Precision on a known supplier layout | good for tables with a header row | excellent with a tuned template |
| Says when nothing was extracted | ✅ `NO_ROWS` status, exit code 3 | see project |

If you process thousands of invoices from the same few suppliers, a tuned invoice2data template is hard to beat. If every file comes from someone different, start here.

## FAQ

**Does it work on scans or phone photos?** No. Only PDFs with selectable text. Scans need OCR, which this lite tool does not include.

**Is my data sent anywhere?** No. Everything runs locally.

**Why did I get `NO_ROWS`?** The document's fields may still be filled in, but no line-item table with a recognizable header row was found. Check the file by hand; the tool will not pretend it succeeded.

**A field is wrong on my PDF.** Please open an issue with a **redacted or synthetic** sample. Never upload real personal or payment data.

## Limitations

- **Reliable only on layouts similar to the samples.** On the held-out set v4 (16 unseen invoices with independent labels only, 7 of them synthetic), 68 of 80 fields (85.0%) were right, 9 documents were fully correct and line items were right on 12 of 16 (see [Benchmark](#benchmark)). On all 23 documents only 5 reach status `ok` (11 `NEEDS_REVIEW`, 5 `NO_ROWS`, 2 `MISMATCH`). One of the three synthetic layouts failed completely (no labelled invoice number, letter-spaced headers). Field and table detection is heuristic, so check every document.
- **Seller and buyer are experimental.** They are not in the held-out field score. On 8 public invoices from the development set, seller was empty on all 8, and the one non-empty buyer value was the label `Ship To :`, not a name.
- Text-layer PDFs only. Line items need a table with a header row; lists without one return `NO_ROWS`. Examples from the development set:
  - `AmazonWebServices.pdf`: charges are listed under service headings with no table header, so 0 of 4 items are found.
  - `free_fiber.pdf` (French telecom bill): number, date, total, subtotal and currency are correct, but its charges sit in a summary block with no recognizable item header, so it returns `NO_ROWS`. invoice2data lists no line items for this file either, so the benchmark does not count it as a miss, but you get no line items from it.
- Bank statements: the column-aware reader is tested on 20 synthetic English, Russian and Kazakh statements generated by the author (433/433 rows correct). It has not been measured on real bank PDFs, which differ a lot between banks; a statement whose header it does not recognise falls back to an older line reader and is flagged `NEEDS_REVIEW` or `NO_ROWS` when the balances do not chain.
- Invoices whose line items have no table header (for example the AWS sample) are not read yet and return `NO_ROWS`; this is pinned by an `xfail` regression test (`tests/test_no_header.py`).
- Multi-account statements are tested on generated English layouts only (tests/test_multi_account.py), not on real bank PDFs. A section is split off only when it names a different account and has its own opening balance; otherwise the file is read as one account.
- Not on PyPI yet; install from GitHub.

## Roadmap

See [ROADMAP.md](ROADMAP.md): Xero / QuickBooks CSV export, a local HTTP API, more label languages.

## Related tools

- [recon-kit](https://github.com/purkat0301-sys/recon-kit): match the extracted bank lines to your invoices.
- [csv-rescue](https://github.com/purkat0301-sys/csv-rescue): clean CSV exports with broken encodings, decimal commas and title rows.
- Spreadsheet workbooks by the same author on Gumroad: [Invoice & Payment Reconciliation Workbook](https://purkat.gumroad.com/l/bxrtlz) · [Landed Cost & Profit Calculator for Importers](https://purkat.gumroad.com/l/hcboye) · [Small Shop Inventory & Reorder Tracker](https://purkat.gumroad.com/l/gdtqrm). Built and tested in LibreOffice; not yet opened in real Excel or Google Sheets.

## Contributing

Issues and pull requests are welcome. `pip install -e '.[dev]' && pytest`. `scripts/make_examples.py` regenerates the synthetic sample PDFs.

## License

[MIT](LICENSE)
