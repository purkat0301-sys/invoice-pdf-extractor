"""Command-line interface: invoice-pdf extract file.pdf -o out/"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .extract import ExtractError, extract_path
from .export import write_outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="invoice-pdf",
        description=(
            "Extract invoice line items and bank-statement transactions "
            "from digital (text-layer) PDFs into Excel, CSV and JSON."
        ),
    )
    parser.add_argument("--version", action="version", version=f"invoice-pdf-extractor {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("extract", help="Extract one or more PDFs")
    p.add_argument("files", nargs="+", help="PDF files")
    p.add_argument("-o", "--out", default="out", help="Output directory (default: out)")
    p.add_argument("--type", choices=["auto", "invoice", "bank_statement"], default="auto")
    p.add_argument("--password", help="Password for encrypted PDFs")
    p.add_argument(
        "--no-fail-on-review",
        action="store_true",
        help="Exit 0 even when a document has status NO_ROWS, NEEDS_REVIEW or MISMATCH",
    )
    args = parser.parse_args(argv)

    docs = []
    errors = 0
    review = 0
    for path in args.files:
        name = Path(path).name
        try:
            result = extract_path(path, doc_type=args.type, password=args.password)
        except ExtractError as exc:
            result = {"source": path, "doc_type": "unknown", "error": exc.code, "message": exc.message, "meta": {}}
            print(f"{name}: ERROR {exc.code} — {exc.message}", file=sys.stderr)
            errors += 1
        else:
            if result.get("error") == "no_text_layer":
                print(f"{name}: no text layer. {result.get('message')}", file=sys.stderr)
                errors += 1
            else:
                kind = result.get("doc_type")
                n = len(result.get("lines") or result.get("transactions") or [])
                status = result.get("status") or ("ok" if result.get("validation_ok") else "NEEDS_REVIEW")
                if status != "ok":
                    review += 1
                issues = result.get("validation_issues") or []
                extra = f" ({'; '.join(issues)})" if issues else ""
                accts = result.get("accounts")
                more = f" accounts={len(accts)}" if accts else ""
                print(f"{name}: {kind} pages={result['meta']['pages']}{more} rows={n} status={status}{extra}")
        docs.append(result)

    out = Path(args.out)
    write_outputs(docs, out)
    print(f"wrote {out}/results.xlsx, documents.csv, invoice_lines.csv, transactions.csv, results.json")
    if errors:
        return 1
    if review and not args.no_fail_on_review:
        print(f"{review} document(s) need review (status NO_ROWS, NEEDS_REVIEW or MISMATCH); exit code 3", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
