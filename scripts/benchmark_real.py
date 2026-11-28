#!/usr/bin/env python3
"""Score the extractor against real invoices from the invoice2data test set (MIT).

Expected values come from invoice2data's own tests/compare/*.json files.
Fields scored: document type (all are invoices) and, when the expected file has them: invoice number, date, total, subtotal,
currency, number of line items. For the line count, entries that invoice2data marks as
section headers or notes are not counted. Also reports the status the tool gave.

These 11 files are a development set: the parser was tuned while looking at them, so the
"after" score is not a blind accuracy figure.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__import__("os").environ.get("IPE_SRC") or Path(__file__).resolve().parents[1] / "src")))
from invoice_pdf_extractor.extract import extract_path  # noqa: E402

REAL = Path(__file__).resolve().parents[1] / "tests" / "real"


def norm_no(s):
    return re.sub(r"[^0-9a-z]", "", str(s or "").lower())


def score(pdf: Path) -> dict:
    exp = json.loads(pdf.with_suffix(".json").read_text(encoding="utf-8"))[0]
    got = extract_path(pdf)
    checks = {"doc_type": got.get("doc_type") == "invoice"}
    if "invoice_number" in exp:
        checks["invoice_no"] = norm_no(got.get("invoice_no")) == norm_no(exp["invoice_number"])
    if "date" in exp:
        checks["date"] = got.get("invoice_date") == exp["date"]
    if "amount" in exp:
        checks["total"] = got.get("total") is not None and abs(got["total"] - float(exp["amount"])) < 0.011
    if "amount_untaxed" in exp:
        checks["subtotal"] = got.get("subtotal") is not None and abs(got["subtotal"] - float(exp["amount_untaxed"])) < 0.011
    if "currency" in exp:
        checks["currency"] = got.get("currency") == exp["currency"]
    exp_lines = [ln for ln in (exp.get("lines") or exp.get("line_items") or [])
                 if not set(ln) <= {"sectionheader", "line_note"}]
    if exp_lines:
        checks["line_count"] = len(got.get("lines") or []) == len(exp_lines)
    return {"file": pdf.name, "doc_type": got.get("doc_type"), "status": got.get("status", "ok" if got.get("validation_ok") else "issues"),
            "rows": len(got.get("lines") or got.get("transactions") or []), "checks": checks}


def main() -> int:
    names = [a for a in sys.argv[1:] if not a.startswith("-")]
    pdfs = [REAL / (n if n.endswith(".pdf") else n + ".pdf") for n in names] or sorted(REAL.glob("*.pdf"))
    results = [score(p) for p in pdfs]
    ok_f = sum(sum(r["checks"].values()) for r in results)
    all_f = sum(len(r["checks"]) for r in results)
    perfect = sum(all(r["checks"].values()) for r in results)
    for r in results:
        bad = [k for k, v in r["checks"].items() if not v]
        print(f"{r['file']:<28} {r['doc_type']:<15} {r['status']:<13} rows={r['rows']:<3} "
              f"{sum(r['checks'].values())}/{len(r['checks'])} fields" + (f"  wrong: {', '.join(bad)}" if bad else ""))
    print(f"\n{len(results)} invoices: {perfect} fully correct, {ok_f}/{all_f} fields correct ({100 * ok_f / max(all_f, 1):.0f}%)")
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
