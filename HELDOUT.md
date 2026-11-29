# Held-out benchmark

This is the only accuracy measurement in this repository that was not used for development. The numbers in the README come from here.

## Rules

1. The documents and their ground truth were fixed first (SHA256 manifest), before any version of the extractor was run on them.
2. After the manifest was frozen nothing in `invoice.py`, `numbers.py` or the document classifier was changed. The extractor that was scored is commit `a76ffcd` (v0.3.0).
3. Only clearly licensed documents are in the headline numbers. Documents with an unclear licence were scored privately and are not listed or published here.
4. Failures are reported as they are. If a later change improves a number, it must be re-measured on a new set; this one is now spent.
5. **Labels come only from independent sources.** The ground truth of a hidden test set is either the XML embedded in a public ZUGFeRD / Factur-X / UBL file, or third-party ground truth. It is never a label, template translation or expected value written by the person who writes the parser. Synthetic documents are allowed only when a third party's own template and labels are used unchanged; labels the set builder supplies himself (as for the Spanish, Italian, Dutch and French synthetic documents of v4) put a document outside the headline number.

Frozen on 2026-11-29 (Asia/Shanghai, UTC+8). SHA256 of [heldout/manifest.json](heldout/manifest.json) (the 143 published entries): `a640cb4750b246d2ccaa8d9f837c952e58d69e62d698e1b9aabb0daf7eb02e8b`. The full manifest before the 2 private entries were removed had SHA256 `ebeb3b3375e8455ae5d21c7d38ab9920169922c92c60df496e55188f08c70b59`.

## What is in the set

| Group | Docs | Source (pinned revision) | Licence | Ground truth |
|---|---|---|---|---|
| ZUGFeRD v2 and Factur-X examples | 78 | [ZUGFeRD/corpus](https://github.com/ZUGFeRD/corpus) `02d4b56`, every PDF under `ZUGFeRDv2/correct/` | Apache-2.0 | XML embedded in each PDF |
| ZUGFeRD v1 | 19 | same repo, `ZUGFeRDv1/correct/` | Apache-2.0 | embedded XML |
| Factur-X / XRechnung | 26 | same repo, `XML-Rechnung/FX/` | Apache-2.0 | embedded XML |
| Contoso "Project Statement" | 7 | [Azure-Samples/document-intelligence-code-samples](https://github.com/Azure-Samples/document-intelligence-code-samples) `66364dd`, `Invoice_1` to `Invoice_7` | MIT | read from the printed page |
| Contoso INV-100 variants | 3 | same repo, `Data/invoice/` | MIT | read from the printed page |
| Russian synthetic invoices | 10 | [necrasov-ilya/ru-invoice-extraction-benchmark](https://huggingface.co/datasets/necrasov-ilya/ru-invoice-extraction-benchmark) test split `097b4b1` | Apache-2.0 | the dataset's own labels |

Selection rule for the ZUGFeRD part, written before running: every PDF in a `correct` folder plus the `XML-Rechnung/FX` folder, minus 2 files whose embedded XML is UBL and not CII. The `fail` folders were left out. Nothing was chosen by looking at extractor output. Each entry in the manifest has its source URL, licence and SHA256, and `heldout/fetch.py` re-downloads everything and verifies the hashes.

Ground truth fields: invoice number, date, currency, total, subtotal, number of line items and the amount of every line item. Conventions fixed in advance: for the Contoso INV-100 PDFs the total is the line labelled TOTAL (110.00), not TOTAL DUE with the previous balance (610.00); documents whose embedded XML has no line items (the MINIMUM and BASIC-WL profiles) are not scored on lines.

Caveats that make the set easier or harder than real life:

- A handful of vendor templates repeat many times in the ZUGFeRD samples, so 143 documents are far fewer than 143 independent layouts. Several are multi-page: a human-readable overview page followed by an invoice page.
- Most documents are German or French. There are no real Russian or Kazakh PDFs: none with a clear licence could be found. The 10 Russian documents are generic plain-text invoices rendered to PDF by [heldout/fetch.py](heldout/fetch.py), so they test the Russian labels and number formats but not real Russian layouts.
- Credit notes are included. The XML stores their amounts as positive numbers while the page may show them as negative; 13 amounts differ only by that sign and are counted as wrong.
- Ground truth from the XML is not guaranteed to match the printed page. A separate check that searches the PDF text for each label value found them all for most documents; the rest are mostly Russian dates spelled out in words, which that check cannot match, plus a few ZUGFeRD files whose printed page differs from their XML.
- No scanned PDFs: the tool does not do OCR.

## Result for v0.3.0

```
python heldout/fetch.py
python scripts/benchmark_heldout.py
```

| | |
|---|---|
| Documents | 143 |
| Fully correct documents (every scored field, item count and item amounts) | 4 (2.8%) |
| Field accuracy (number, date, currency, total, subtotal) | 369 / 714 (51.7%) |
| Line items correct (count and all amounts), documents with items in the ground truth | 17 / 132 (12.9%) |
| Status `ok` / `NEEDS_REVIEW` / `NO_ROWS` | 7 / 33 / 103 |
| Documents `ok` but wrong | 7 |

| Group | Docs | Fully correct | Fields correct | `ok` | `NEEDS_REVIEW` | `NO_ROWS` |
|---|---|---|---|---|---|---|
| ZUGFeRD v2 | 78 | 4 | 186 / 390 (48%) | 0 | 30 | 48 |
| ZUGFeRD v1 | 19 | 0 | 53 / 94 (56%) | 0 | 0 | 19 |
| Factur-X / XRechnung | 26 | 0 | 54 / 130 (42%) | 0 | 0 | 26 |
| Contoso Project Statement | 7 | 0 | 26 / 35 (74%) | 7 | 0 | 0 |
| Contoso INV-100 | 3 | 0 | 12 / 15 (80%) | 0 | 3 | 0 |
| Russian synthetic | 10 | 0 | 38 / 50 (76%) | 0 | 0 | 10 |

## What went wrong

Counted over the 143 documents:

- **No line items found: 103 documents (`NO_ROWS`).** 83 of the 93 ZUGFeRD / Factur-X documents in that group contain a header-like line (found by a plain text search), so the parser sees a header and still does not map it. In the example inspected (`EN16931_Einfach.pdf`) the header reads `Beschreibung / Nettopreis / Menge / Steuersatz / Nettobetrag` over two lines, and German compound column names such as "Nettopreis" and "Nettobetrag" are not in the header keyword list. This was looked at for one file only; the other 82 were not analysed one by one. Of the Russian documents, two were inspected: one lists items as numbered lines, the other as `|`-separated rows with no multi-space column gaps; neither gives the column reader anything to work with.
- **Invoice number empty on 68 documents.** Examples: "Receipt # No." on the Contoso statements, "Номер:" and "СЧЕТ № ..." on the Russian documents, "Rechnungsnummer" printed on a different line from its value on several ZUGFeRD layouts.
- **Total empty on 56 documents and subtotal empty on 49.** Several ZUGFeRD layouts print totals in a summary box the labelled-field finder does not reach; some of those documents also return a wrong number there (for example a subtotal taken from an unrelated figure).
- **Contoso INV-100: total 610.00 instead of 110.00 on all 3.** The parser prefers the "amount due" line; under the stated convention that is wrong, although many accountants would call 610.00 the amount to pay.
- **Credit notes: sign mismatch on 13 amounts.**
- **7 documents reported `ok` while wrong** (the Contoso statements: invoice number missing, 2 also with the wrong date). The status check does not look at the invoice number or the date.

## Reading this honestly

This set is hard for a template-free, header-driven parser, and the parser was written against a different, English-heavy set. On the 11 development invoices it passes 10 of 11; on this set it is 4 of 143. Treat the second number as the realistic one for unfamiliar documents, and expect to review most outputs by hand. What does hold up: the tool does not call a document `ok` when it found no rows, and 136 of 143 documents were not reported as `ok`.

## Fresh held-out set v2 (frozen 2026-11-29, scored on v0.4.0)

After v0.3.0 the failures on the first set were analysed and used for development, so that set is now a regression set. A new set was frozen **before** any v0.4.0 code change, and none of its files were opened while the parser was being changed.

- **Selection (scripted, `heldout2/manifest.json` records the rules):** every PDF in four public repositories at pinned commits: [ZUGFeRD/mustangproject](https://github.com/ZUGFeRD/mustangproject) (Apache-2.0), [horstoeko/zugferd](https://github.com/horstoeko/zugferd) (MIT), [stephanstapel/ZUGFeRD-csharp](https://github.com/stephanstapel/ZUGFeRD-csharp) (Apache-2.0) and [easybill/zugferd-php](https://github.com/easybill/zugferd-php) (MIT). Kept only documents with an embedded invoice XML and a text layer. Dropped any file with the same SHA256 as the first set or the development set, any seller already in the first set, and any file whose PDF producer and creator match the first set. Duplicates (same seller, number and total) were removed and each seller is capped at 4 documents.
- **Result:** 23 documents from 13 sellers (mustangproject 20, horstoeko 2, ZUGFeRD-csharp 1; type codes 380 x18, 384 x1, 875 x3, 877 x1). Each entry has its source URL, licence and SHA256. Manifest SHA256: `f468518caeced68013fae7e273c28a99ee99101f65632ecb3d58aa67fa8b2e17`.
- **Ground truth:** the embedded CII XML. The total is the grand total, not the amount due. Credit notes count as positive amounts. Documents without XML line items are not scored on lines.
- **Limits:** small, German only, all from the ZUGFeRD family.

```
python heldout2/fetch.py
python scripts/benchmark_heldout.py --set heldout2
```

| v0.4.0 on held-out v2 | CLI |
|---|---|
| Documents | 23 |
| Fully correct documents | 2 (8.7%) |
| Field accuracy (number, date, currency, total, subtotal) | 88 / 115 (76.5%) |
| Invoice number / date / currency / total / subtotal | 21 / 3 / 23 / 19 / 22 (of 23) |
| Line items correct (count and all amounts) | 10 / 22 (45.5%) |
| Status `ok` / `NEEDS_REVIEW` / `NO_ROWS` | 3 / 19 / 1 |
| Documents `ok` but wrong | 2 (wrong invoice date) |

The date was wrong on 20 of 23 documents. That is the main weakness this set shows. The failing documents were not inspected, so the set stays usable for one more honest measurement.

## v0.4.0 on the first set (development / regression, not a claim)

| | v0.3.0 | v0.4.0 |
|---|---|---|
| Fully correct documents | 4 / 143 | 34 / 143 |
| Field accuracy | 369 / 714 (51.7%) | 551 / 714 (77.2%) |
| Line items correct | 17 / 132 | 84 / 132 |
| Status `ok` / `NEEDS_REVIEW` / `NO_ROWS` | 7 / 33 / 103 | 10 / 100 / 33 |
| `ok` but wrong vs the XML | 7 | 3 |

The 3 remaining v0.4.0 cases are Mustang sample invoices (RE-20150613/503, RE-20151008/504 and its "new" copy). In each, the extracted values match the printed page, but the embedded XML has different totals, or a different date and no currency. Measured against the printed page, no document was `ok` while wrong. These numbers come from a set the v0.4.0 changes were built against, so they overstate accuracy.

## Held-out set v3 (multi-language, frozen 2026-11-29 08:01:44 UTC+8, scored once on v0.5.0; now USED)

**Status: used.** v3 was scored once on v0.5.0. From v0.6.0 on it is a development set: its cs and pt_BR layouts were used to fix line-row reading, and its misses were used to fix invoice-number and subtotal detection. Its numbers are no longer claims.


Heldout v2 was scored once on v0.4.0 and its date failures were then used for development, so it is now a development set. Set v3 was frozen before any v0.5.0 change, and none of its files were opened while the parser was being changed. Scoring was done once, for v0.4.0 and v0.5.0 together.

- **Group A, public samples (12 documents, 7 sellers):** every PDF in the clearly licensed repositories listed in `heldout3/manifest.json` (`sources_scanned`, pinned commits). Kept only PDFs with an embedded CII or UBL invoice XML and a text layer. Dropped any file with the same SHA256 as the 143 set, v2 or the dev set; any seller or PDF generator seen in the 143 set or v2; duplicates of (seller, number, total, language); and more than 3 per seller. Result: 9 from [NikolaiMe/factur-x-kit](https://github.com/NikolaiMe/factur-x-kit) (MIT; German, English and French renderings), 1 from [Securibox/facturx](https://github.com/Securibox/facturx) (MIT, French), 1 from [invoice-x/invoicex-gui](https://github.com/invoice-x/invoicex-gui) (GPL-3.0, French; linked, not copied) and 1 ZATCA sample from [mrsool/zatca](https://github.com/mrsool/zatca) (MIT, English/Arabic). Ground truth is the embedded XML.
- **Group B, synthetic (12 documents):** rendered by [InvoiceGenerator](https://github.com/creckx/InvoiceGenerator) 1.2.0 (BSD) with its own layout and its English, Czech and Brazilian Portuguese translations, from seeded random data (`heldout3/synthetic/render.py`; the PDFs are in `heldout3/synthetic/`). Ground truth is the data passed to the renderer. A check before freezing confirmed that the invoice number is printed on all 24 documents.
- **Languages (detected from the text):** English 9, German 4, French 3, Czech 4, Brazilian Portuguese 4. No Italian, Spanish, Dutch or Russian documents: no clearly licensed public samples with machine-readable ground truth were found.
- **Manifest SHA256:** `db1dd4b3d4d84410cefc6deb2100049b7855a126a59b9bc578e6cdc9bb0964a2`.

```
python heldout3/fetch.py
python scripts/benchmark_heldout.py --set heldout3
```

| Held-out v3 | v0.4.0 | v0.5.0 |
|---|---|---|
| Fully correct documents | 2 / 24 | 2 / 24 |
| Field accuracy | 77 / 120 (64.2%) | 88 / 120 (73.3%) |
| Invoice number / date / currency / total / subtotal | 15 / 13 / 17 / 18 / 14 | 15 / 24 / 17 / 18 / 14 |
| Line items correct | 4 / 23 | 4 / 23 |
| Status `ok` / `NEEDS_REVIEW` / `NO_ROWS` / `MISMATCH` | 1 / 11 / 12 / 0 | 0 / 11 / 11 / 2 |
| `ok` but wrong | 1 (wrong total) | 0 |

| v0.5.0 by part | Docs | Fields correct | Line items correct |
|---|---|---|---|
| A: public samples (EN 5, DE 4, FR 3) | 12 | 54 / 60 | 4 |
| B: synthetic, InvoiceGenerator (EN 4, CS 4, PT-BR 4) | 12 | 34 / 60 | 0 |

The synthetic part was generated by the same developer who wrote the date fixes (the PDFs were not opened), and some of the fixes are standard CLDR date formats that the library also prints. The date score on part B may therefore be optimistic. No document was `ok` on v0.5.0, so 0 `ok` but wrong also means nothing passed without review.

## v0.5.0 on the development sets (not claims)

| | v0.4.0 | v0.5.0 |
|---|---|---|
| First set (143): fields / dates / `ok` but wrong | 551 / 714, 92 / 143, 3 | 595 / 714, 136 / 143, 0 |
| v2 (23): fields / dates / `ok` but wrong | 88 / 115, 3 / 23, 2 | 108 / 115, 23 / 23, 0 |
| Dev set (11 invoice2data files): fields | 68 / 69 | 68 / 69 |

On the first set, 81 documents now return `MISMATCH`, because the embedded XML and the page reading disagree on at least one key field. They were not broken down one by one. Some are extraction errors. At least three, the Mustang samples RE-20150613/503, RE-20151008/504 and its "new" copy, are files whose XML really differs from their printed page.

## Held-out set v4 (frozen 2026-11-29 08:30:54 UTC+8, before any v0.6.0 code change)

Manifest: [`heldout4/manifest.json`](heldout4/manifest.json), SHA256 `cd74a00d0a1409f55a43a12554d68209c90f2b86f4481b1b48f5413d2850f7b7`. Rebuild and verify with `python heldout4/fetch.py`.

- **23 invoices, 21 sellers.** Languages: English 8, German 7, French 2, Spanish 2, Italian 2, Dutch 2.
- **Group A, 9 public samples** with an embedded CII or UBL XML as ground truth, from 6 GitHub repositories that were never used before: Affliq/en16931 (4), Docentric/docentric-e-invoice-validator, audrenbdb/facturx, ipax77/BeInX, kutec-na/xrechnung, phax/phorm (1 each). Every repository scanned for v3, the v2 sources and ZUGFeRD/corpus (source of the first set) are excluded, as are files, sellers and PDF generators seen in the first set, v2, v3 or the dev files.
- **Group B, 14 synthetic invoices** rendered with three Typst Universe templates that were never used before: invoice-maker 1.1.0 (ISC; en, de, es, it), ledger-rail 0.1.0 (MIT AND MIT-0; en, nl, fr) and rubrol-invoice 0.1.0 (Apache-2.0; en). Ground truth is the input data. InvoiceGenerator, the v3 synthetic layout, is not used.
- Caveats, known before scoring: the Spanish, Italian, Dutch and French labels in group B were written by the set builder through the templates' translation hooks, and the builder read the template source. There are still no Russian or Kazakh invoices.
- **Headline result: v0.6.0 scores 68 / 80 fields (85.0%) on the 16 documents whose labels come only from independent sources** (rule 5 above). Headline subset = every document of the manifest except the files whose manifest group is `B:invoice-maker-es`, `B:invoice-maker-it`, `B:ledger-rail-nl` or `B:ledger-rail-fr` (the 4 Spanish and Italian and 3 Dutch and French synthetic documents whose labels the set builder wrote). 85.0% is higher than the 19-document figure of 77 / 95 (81.1%), which still included the 3 Dutch and French documents, only because those 3 all failed and were removed; the parser did not improve. The all-23 figure below (95 / 115, 82.6%) is secondary: it is raised by the 4 Spanish and Italian documents and lowered by the 3 Dutch and French ones.
- On all 23 documents, only 5 reach status `ok` (11 `NEEDS_REVIEW`, 5 `NO_ROWS`, 2 `MISMATCH`); 0 of those 5 were wrong.
- Scored once on 2026-11-29 (UTC+8), after the v0.6.0 code commit (ba7f313):

Headline subset, 16 documents with independent labels only:

| Held-out v4, 16 documents | v0.5.0 | v0.6.0 |
|---|---|---|
| Invoice number | 12 / 16 | 13 / 16 |
| Invoice date | 15 / 16 | 15 / 16 |
| Currency | 16 / 16 | 16 / 16 |
| Total | 11 / 16 | 12 / 16 |
| Subtotal | 12 / 16 | 12 / 16 |
| **All fields** | **66 / 80 (82.5%)** | **68 / 80 (85.0%)** |
| Fully correct documents | 5 | 9 |
| Line items correct | 6 / 16 | 12 / 16 |
| `ok` / `NEEDS_REVIEW` / `NO_ROWS` / `MISMATCH` | 3 / 10 / 2 / 1 | 3 / 9 / 2 / 2 |
| `ok` but wrong | 0 | 0 |

All 23 documents (secondary, not a headline):


| Held-out v4, 23 documents | v0.5.0 | v0.6.0 |
|---|---|---|
| Invoice number | 12 / 23 | 17 / 23 |
| Invoice date | 22 / 23 | 22 / 23 |
| Currency | 23 / 23 | 23 / 23 |
| Total | 13 / 23 | 14 / 23 |
| Subtotal | 15 / 23 | 19 / 23 |
| **All fields** | **85 / 115 (73.9%)** | **95 / 115 (82.6%)** |
| Fully correct documents | 5 | 11 |
| Line items correct | 6 / 23 | 16 / 23 |
| `ok` / `NEEDS_REVIEW` / `NO_ROWS` / `MISMATCH` | 3 / 10 / 9 / 1 | 5 / 11 / 5 / 2 |
| `ok` but wrong | 0 | 0 |

By part (v0.6.0): the 9 public samples 35 / 45 fields, 3 fully correct; the 7 headline synthetic documents (independent labels) 33 / 35 fields, 6 fully correct; the 14 synthetic documents in the full set 60 / 70 fields, 8 fully correct. The 4 Spanish and Italian synthetic documents use labels written by the set builder that v0.6.0 also added (10 / 20 fields on v0.5.0, 18 / 20 on v0.6.0). The 3 Dutch and French ledger-rail documents also use labels written by the set builder (9 / 15 fields on both v0.5.0 and v0.6.0, all `NO_ROWS`). Without all 7, the headline is 68 / 80 (85.0%) on v0.6.0 and 66 / 80 (82.5%) on v0.5.0. The 4 ledger-rail documents (the English one remains in the headline) returned no line items, no invoice number and a wrong total (unlabelled number, letter-spaced header and "Total due" label in the text layer).

## v0.6.0 on the development sets (not claims)

| Set | v0.5.0 fields | v0.6.0 fields | v0.6.0 fully correct | `ok` but wrong |
|---|---|---|---|---|
| v1, 143 documents | 595 / 714 | 667 / 714 | 85 | 0 |
| v2, 23 documents | 108 / 115 | 108 / 115 | 9 | 0 |
| v3, 24 documents | 88 / 120 | 120 / 120 | 18 | 0 |

v3 reaching 120 / 120 is the expected result of tuning on it, not an accuracy figure.
