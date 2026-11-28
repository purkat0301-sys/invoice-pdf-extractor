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

<sub>Real run on the synthetic samples in <a href="examples">examples/</a> (generated for this repo, not customer documents).</sub>

</div>

---

## Why

Copying invoice totals and statement lines by hand is slow and error-prone. Template-based extractors need a new template for every supplier.
This tool needs **no templates**: it finds the common fields, then **proves** the numbers add up, so you only look at the rows that do not.

## Features

- 🧾 **Invoices**: number, date, due date, seller, buyer, subtotal, VAT, total, and line items for regular tables
- 🏦 **Bank statements**: account / IBAN, opening and closing balance, and every transaction row with a date and amounts
- ✅ **Arithmetic checks**: `qty × price = amount`, lines = subtotal, subtotal + VAT = total, previous balance + amount = printed balance
- 📊 **Outputs**: `results.xlsx` (failed rows highlighted), `documents.csv`, `invoice_lines.csv`, `transactions.csv`, `results.json`
- 🌍 **Number and date formats**: `1,234.56`, `1 234,56`, `1.234,56`, `(1,234.56)`, `31.10.2026`, `2026-10-31`, `15 Oct 2026`; `$ € ₸ ₽` recognized
- 🔒 **Local only**: no upload, no external API; `--password` for encrypted PDFs (never written to output)

## Quick start

```bash
pip install git+https://github.com/purkat0301-sys/invoice-pdf-extractor
invoice-pdf extract invoice.pdf statement.pdf -o out
```

Open `out/results.xlsx`. Rows that fail a check are highlighted.

## How it works

```mermaid
flowchart LR
    A[PDF with text layer] --> B[extract text per page]
    B --> C{document type<br/>auto / forced}
    C -- invoice --> D[header fields + line items]
    C -- bank statement --> E[account, balances, transactions]
    D & E --> F[parse numbers and dates]
    F --> G[arithmetic validation]
    G --> H[XLSX / CSV / JSON]
```

| Flag | Meaning |
|---|---|
| `-o`, `--out` | Output folder (default `out`) |
| `--type auto\|invoice\|bank_statement` | Force the document type |
| `--password` | Password for an encrypted PDF |

## Compared with invoice2data

Inspired by [invoice-x/invoice2data](https://github.com/invoice-x/invoice2data) (MIT), the well-known template-based extractor, and by open requests there such as a REST API ([#188](https://github.com/invoice-x/invoice2data/issues/188)) and multi-page handling ([#202](https://github.com/invoice-x/invoice2data/issues/202)). The code here is written from scratch.

| | invoice-pdf-extractor | invoice2data |
|---|---|---|
| Setup per supplier | none (no templates) | a YAML template per supplier |
| Bank statements | ✅ | not built in (invoice-focused) |
| Arithmetic validation | ✅ lines, VAT, running balance | not built in |
| Excel output with highlighted errors | ✅ | CSV / JSON / XML |
| Scanned PDFs (OCR) | ❌ | ✅ with OCR backends |
| Precision on a known supplier layout | good for regular layouts | excellent with a tuned template |

If you process thousands of invoices from the same few suppliers, a tuned invoice2data template is hard to beat. If every file comes from someone different, start here.

## FAQ

**Does it work on scans or phone photos?** No. Only PDFs with selectable text. Scans need OCR, which this lite tool does not include.

**Is my data sent anywhere?** No. Everything runs locally.

**A field is wrong on my PDF.** Please open an issue with a **redacted or synthetic** sample. Never upload real personal or payment data.

## Limitations

- Text-layer PDFs only; irregular or multi-column tables may be missed.
- Field detection is heuristic and English-label oriented, with common European and CIS number formats.
- Not on PyPI yet; install from GitHub.

## Roadmap

See [ROADMAP.md](ROADMAP.md): multi-account statements, Xero / QuickBooks CSV export, a local HTTP API, more label languages.

## Related tools

- [recon-kit](https://github.com/purkat0301-sys/recon-kit): match the extracted bank lines to your invoices.
- [csv-rescue](https://github.com/purkat0301-sys/csv-rescue): clean CSV exports with broken encodings, decimal commas and title rows.
- A hosted OCR and batch version is being prepared on Apify under [Forge Data Tools](https://apify.com/forgedatatools); it is **not public yet**.
- Spreadsheet workbooks by the same author on Gumroad: [Invoice & Payment Reconciliation Workbook](https://purkat.gumroad.com/l/bxrtlz) · [Landed Cost & Profit Calculator](https://purkat.gumroad.com/l/hcboye) · [Inventory & Reorder Tracker](https://purkat.gumroad.com/l/gdtqrm)

## Contributing

Issues and pull requests are welcome. `pip install -e '.[dev]' && pytest`. `scripts/make_examples.py` regenerates the synthetic sample PDFs.

## License

[MIT](LICENSE)
