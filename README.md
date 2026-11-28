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

- 🧾 **Invoices**: number, date, seller, buyer, subtotal, VAT, total, and line items for tables with a header row
- 🧭 **Column-aware tables**: numbers are mapped to the header's columns (qty, price, discount, tax, amount), continuation lines join the description, tables can continue on the next page
- 🚦 **Honest status per document**: `ok`, `NO_ROWS` (nothing extracted) or `NEEDS_REVIEW` (a check failed or the total is missing); the CLI exits with code 3 when any document is not `ok`
- 🗣️ **Labels in English, Russian, Kazakh, Dutch, German and French** (for example `Factuurnummer`, `Rechnungsdatum`, `Total TTC`, `Exclusief BTW`, `Итого к оплате`)
- 🏦 **Bank statements**: account / IBAN, opening and closing balance, and every transaction row with a date and amounts
- ✅ **Arithmetic checks**: `qty × price = amount`, lines = subtotal, subtotal + VAT = total, previous balance + amount = printed balance
- 📊 **Outputs**: `results.xlsx` (failed rows highlighted), `documents.csv`, `invoice_lines.csv`, `transactions.csv`, `results.json`
- 🌍 **Number and date formats**: `1,234.56`, `1 234,56`, `1.234,56`, `(1,234.56)`, `31.10.2026`, `2026-10-31`, `03/20/2023`, `15 Oct 2026`, `7. Mai 2014`, `02 Juillet 2015`; `$ € ₸ ₽ £ ₹ Rs` recognized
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
| `--no-fail-on-review` | Exit 0 even if a document is `NO_ROWS` or `NEEDS_REVIEW` |

| Exit code | Meaning |
|---|---|
| 0 | every document is `ok` |
| 1 | a file could not be read (not a PDF, wrong password, no text layer) |
| 3 | at least one document is `NO_ROWS` or `NEEDS_REVIEW` |

## Benchmark

**Held-out result (143 public sample invoices the parser was never tuned on): 4 fully correct documents, 52% of fields correct.** That is the number to expect from a layout the tool has not seen, and it is low. Details, sources and the failure analysis are in [HELDOUT.md](HELDOUT.md).

| Held-out group (source, licence) | Docs | Fully correct | Fields correct | `ok` | `NEEDS_REVIEW` | `NO_ROWS` |
|---|---|---|---|---|---|---|
| ZUGFeRD / Factur-X corpus v2, German and French (Apache-2.0) | 78 | 4 | 186 / 390 (48%) | 0 | 30 | 48 |
| ZUGFeRD corpus v1 (Apache-2.0) | 19 | 0 | 53 / 94 (56%) | 0 | 0 | 19 |
| Factur-X / XRechnung samples (Apache-2.0) | 26 | 0 | 54 / 130 (42%) | 0 | 0 | 26 |
| Contoso "Project Statement" PDFs from Azure-Samples (MIT) | 7 | 0 | 26 / 35 (74%) | 7 | 0 | 0 |
| Contoso INV-100 variants from Azure-Samples (MIT) | 3 | 0 | 12 / 15 (80%) | 0 | 3 | 0 |
| Russian synthetic invoices, text rendered to PDF (Apache-2.0) | 10 | 0 | 38 / 50 (76%) | 0 | 0 | 10 |
| **All** | **143** | **4 (2.8%)** | **369 / 714 (51.7%)** | **7** | **33** | **103** |

- Fields scored: invoice number, date, currency, total, subtotal. Line items are scored separately: the item count and every item amount must match. They are right on 17 of the 132 documents that have items in the ground truth (12.9%).
- Seven documents were reported `ok` and are still wrong (all seven miss the invoice number, two of them also get the date wrong; the status check does not cover either). Everything else that was wrong was flagged `NEEDS_REVIEW` or `NO_ROWS`, or at least not `ok`.
- The ground truth comes from the XML embedded in the ZUGFeRD PDFs, from the dataset's own labels, or from the printed page. It was fixed before the first run (SHA256 manifest in [heldout/manifest.json](heldout/manifest.json)). The documents are downloaded from their original sources, not stored in this repository: `python heldout/fetch.py`, then `python scripts/benchmark_heldout.py`.
- The set is dominated by a few templates (the ZUGFeRD samples repeat a handful of vendor layouts), and it is mostly German and French. It has no real Russian or Kazakh PDFs: no clearly licensed ones could be found, and the Russian documents above are generic plain-text invoices rendered by us. Read the numbers as "layouts the tool has not seen", not as a market-wide accuracy.

### Development set (not a claim)

While building 0.2.0 the parser was tuned on the 11 invoices in `tests/real/` (from [invoice2data](https://github.com/invoice-x/invoice2data)'s `tests/compare` folder, MIT, Copyright (c) 2015 Manuel Riel; see [the license copy](tests/real/LICENSE-invoice2data.md)). `python scripts/benchmark_real.py` still passes 10 of 11 on them, but that is a regression guard for files the parser was written against. It says nothing about unseen invoices; use the held-out table above.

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

- **Reliable only on layouts similar to the samples** in `tests/real/` and `examples/`. On 143 unseen public invoices only 4 came back fully correct (see [Benchmark](#benchmark)); field and table detection is heuristic, so check every document. `ok` is not a guarantee: 7 documents were `ok` with a missing invoice number.
- Text-layer PDFs only. Line items need a table with a header row; lists without one return `NO_ROWS` (103 of the 143 held-out documents did). Examples from the development set:
  - `AmazonWebServices.pdf`: charges are listed under service headings with no table header, so 0 of 4 items are found.
  - `free_fiber.pdf` (French telecom bill): number, date, total, subtotal and currency are correct, but its charges sit in a summary block with no recognizable item header, so it returns `NO_ROWS`. invoice2data lists no line items for this file either, so the benchmark does not count it as a miss, but you get no line items from it.
- Bank statements: the column-aware reader is tested on 20 synthetic English, Russian and Kazakh statements generated by the author (433/433 rows correct). It has not been measured on real bank PDFs, which differ a lot between banks; a statement whose header it does not recognise falls back to an older line reader and is flagged `NEEDS_REVIEW` or `NO_ROWS` when the balances do not chain.
- Invoices whose line items have no table header (for example the AWS sample) are not read yet and return `NO_ROWS`; this is pinned by an `xfail` regression test (`tests/test_no_header.py`).
- Not on PyPI yet; install from GitHub.

## Roadmap

See [ROADMAP.md](ROADMAP.md): multi-account statements, Xero / QuickBooks CSV export, a local HTTP API, more label languages.

## Related tools

- [recon-kit](https://github.com/purkat0301-sys/recon-kit): match the extracted bank lines to your invoices.
- [csv-rescue](https://github.com/purkat0301-sys/csv-rescue): clean CSV exports with broken encodings, decimal commas and title rows.
- Spreadsheet workbooks by the same author on Gumroad: [Invoice & Payment Reconciliation Workbook](https://purkat.gumroad.com/l/bxrtlz) · [Landed Cost & Profit Calculator](https://purkat.gumroad.com/l/hcboye) · [Inventory & Reorder Tracker](https://purkat.gumroad.com/l/gdtqrm)

## Contributing

Issues and pull requests are welcome. `pip install -e '.[dev]' && pytest`. `scripts/make_examples.py` regenerates the synthetic sample PDFs.

## License

[MIT](LICENSE)
