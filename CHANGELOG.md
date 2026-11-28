# Changelog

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
