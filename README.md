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
- 🚦 **Fail-closed status per document**: `ok` only when the invoice number and a labelled date were found and the lines, subtotal, VAT and total agree (0.05 tolerance); otherwise `NEEDS_REVIEW` with the reason, or `NO_ROWS` when no line items were found. The CLI exits with code 3 when any document is not `ok`
- 🧮 **Invoice total vs amount due** are kept apart (`total` is the grand total, `amount_due` is added when the page shows a different payable amount); credit notes are reported as positive amounts with `document_kind: credit_note`
- 🗣️ **Labels in English, Russian, Kazakh, Dutch, German and French** (for example `Factuurnummer`, `Rechnungsdatum`, `Total TTC`, `Exclusief BTW`, `Итого к оплате`), including German compound column headers such as `Nettopreis`, `Nettobetrag`, `Einzelpreis`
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

**Held-out result (fresh set v2: 23 public ZUGFeRD / Factur-X invoices from 13 sellers, frozen before any v0.4.0 scoring and never opened during development): 76.5% of fields correct (88 / 115), 2 of 23 documents fully correct.** That is the number to expect from a layout the tool has not seen. The set is small and German-only, so treat it as a rough figure, not a market-wide accuracy. Details, sources and hashes are in [HELDOUT.md](HELDOUT.md).

| Field (fresh held-out v2, 23 documents) | Correct |
|---|---|
| Invoice number | 21 / 23 |
| Invoice date | 3 / 23 |
| Currency | 23 / 23 |
| Total (grand total, not amount due) | 19 / 23 |
| Subtotal | 22 / 23 |
| **All fields** | **88 / 115 (76.5%)** |
| Line items correct (count and every amount), documents with items | 10 / 22 (45.5%) |
| Status `ok` / `NEEDS_REVIEW` / `NO_ROWS` | 3 / 19 / 1 |
| Documents `ok` but wrong | 2 (both: wrong invoice date) |

- The invoice date is the weak field: it was wrong on 20 of 23 documents. Two documents were reported `ok` with a wrong date, so `ok` is still not a guarantee. These failures were not inspected, because inspecting them would turn the set into development data.
- Ground truth is the XML embedded in each PDF (EN 16931: total = grand total, credit notes as positive amounts). It may not always match the printed page.
- Reproduce: `python heldout2/fetch.py`, then `python scripts/benchmark_heldout.py --set heldout2`. Manifest SHA256: `f468518caeced68013fae7e273c28a99ee99101f65632ecb3d58aa67fa8b2e17`.

### Former held-out set v1 (now a development / regression set, not a claim)

The first held-out set (143 public invoices, [heldout/manifest.json](heldout/manifest.json)) was scored once on v0.3.0: 4 fully correct, 369 / 714 fields (51.7%), 7 documents `ok` but wrong. Its failures were then analysed and used to build v0.4.0, so it is no longer held out. On it, v0.4.0 gets 34 fully correct and 551 / 714 fields (77.2%), but that is a development number and overstates what to expect. Of the 3 documents still `ok` while disagreeing with the XML, all 3 match their printed page, and the XML differs from the page there.

### Development set (not a claim)

While building 0.2.0 the parser was tuned on the 11 invoices in `tests/real/` (from [invoice2data](https://github.com/invoice-x/invoice2data)'s `tests/compare` folder, MIT, Copyright (c) 2015 Manuel Riel; see [the license copy](tests/real/LICENSE-invoice2data.md)). `python scripts/benchmark_real.py` still passes 10 of 11 on them, but that is a regression guard for files the parser was written against. It says nothing about unseen invoices; use the held-out v2 table above.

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

- **Reliable only on layouts similar to the samples.** On a fresh held-out set of 23 unseen invoices, 76.5% of fields were right but only 2 documents were fully correct, and the invoice date was wrong on 20 of them (see [Benchmark](#benchmark)). Field and table detection is heuristic, so check every document. `ok` is not a guarantee: 2 of the 3 `ok` documents in that set had a wrong date.
- Text-layer PDFs only. Line items need a table with a header row; lists without one return `NO_ROWS`. Examples from the development set:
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
