# Changelog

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
