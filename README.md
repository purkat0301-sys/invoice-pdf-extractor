# invoice-pdf-extractor (lite)

A small **local** command-line tool that turns **digital (text-layer) invoices and bank statements** into Excel, CSV and JSON.

It is meant for one-off files on your own machine. It does **not** do OCR, does **not** upload your documents, and does **not** call an external API.

Repository: https://github.com/purkat0301-sys/invoice-pdf-extractor

## What it does

- Reads invoices and bank statements that already have a selectable text layer
- Invoices: invoice number, date, seller / buyer, subtotal, VAT, total, and line items when the table is regular enough
- Bank statements: account / IBAN, opening and closing balance, and transactions when rows contain a date and amounts
- Checks arithmetic: `qty × unit price = amount`, `sum of lines = subtotal`, `subtotal + VAT = total`, and `previous balance + amount = printed balance`
- Writes `results.xlsx` (wrong rows highlighted), `documents.csv`, `invoice_lines.csv`, `transactions.csv`, and `results.json`

Supported number and date styles include `1,234.56`, `1 234,56`, `1.234,56`, `(1,234.56)`, and dates such as `31.10.2026`, `2026-10-31`, `15 Oct 2026`. Currency symbols such as `$`, `€`, `₸`, `₽` are recognised when present.

## What it does not do

- Scanned PDFs, phone photos, or any file without a text layer
- Handwriting, stamps-only pages, or heavily broken layouts
- Cloud batch processing, password-protected files unless you pass `--password`

## Install

Python 3.10 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage

```bash
invoice-pdf extract examples/sample_invoice.pdf examples/sample_statement.pdf -o out
```

Options:

| Flag | Meaning |
|---|---|
| `-o`, `--out` | Output directory (default `out`) |
| `--type auto` / `invoice` / `bank_statement` | Force a document type (default `auto`) |
| `--password` | Password for an encrypted PDF (not written to output) |

Example output for the bundled samples (these files were generated for this repo; they are not customer documents):

```
sample_invoice.pdf: invoice pages=1 rows=2 validation=ok
sample_statement.pdf: bank_statement pages=1 rows=3 validation=ok
```

Run the tests:

```bash
pip install -e ".[dev]"
pytest
```

## Related tools

A hosted OCR and batch version (for scans, photos, and many files at once) is being published on Apify under [Forge Data Tools](https://apify.com/forgedatatools). That Store listing is **not public yet**, so there is no public Actor URL to run today. This README will be updated when the listing is live.

Until then, the currently available paid products are these live Gumroad workbooks (price is about 70% of comparable marketplace products):

- Landed Cost & Profit Calculator for Importers — $17 — https://purkat.gumroad.com/l/hcboye
- Invoice & Payment Reconciliation Workbook — $6.99 — https://purkat.gumroad.com/l/bxrtlz
- Small Shop Inventory & Reorder Tracker — $7.25 — https://purkat.gumroad.com/l/gdtqrm

No testimonials or download counts are claimed here because none have been independently published yet.

## License

[MIT](LICENSE). Copyright (c) 2026 MuhammetAli Ferhat.

## Status

This is an early 0.1.0 release of a lite CLI. Layouts vary a lot in the wild; please open an issue with a **redacted** sample if a digital invoice or statement is misread. Do not send documents that contain real personal or payment data.
