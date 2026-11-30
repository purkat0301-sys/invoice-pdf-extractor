# Roadmap

One improvement ships every week.

- **Done in 0.8.0 (2026-12-01):** invoice-number and quantity-first table fixes; Kazakh invoice headers; Money out/in and similar statement columns; statement titles such as Kontoauszug and Rekeningafschrift no longer lose to a booking line that says Rechnung or factuur.
- **Done in 0.7.0 (2026-11-30):** multi-account statements in one file; per-row failure reasons (`issue` column). Multi-page tables were already supported.
- **Next week:** `--format xero` and `--format qbo` CSV exports for bank imports.
- **After that:** local HTTP API (`invoice-pdf serve`) for scripts and no-code tools.
- **Next:** Russian and Kazakh bank-statement layouts; line items without a header row (such as the AWS sample).
