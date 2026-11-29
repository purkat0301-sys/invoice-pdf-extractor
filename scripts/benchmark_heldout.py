"""Score invoice-pdf-extractor on the frozen held-out set (see HELDOUT.md).

    python heldout/fetch.py            # download the documents once
    python scripts/benchmark_heldout.py [--json results.json]

    python heldout2/fetch.py           # fresh held-out set v2 (frozen 2026-11-29)
    python scripts/benchmark_heldout.py --set heldout2 [--json results.json]

The first set ("heldout", 143 documents) was used for development from v0.4.0 on and is now a
regression set. "heldout2" (23 documents, scored once on v0.4.0) and "heldout3" (24 documents, scored once
on v0.5.0) are development sets now. The current held-out number comes from "heldout4" (23 documents,
EN/DE/FR/ES/IT/NL, frozen 2026-11-29 08:30 UTC+8, scored once on v0.6.0):

    python heldout4/fetch.py
    python scripts/benchmark_heldout.py --set heldout4 [--json results.json]

Read-only with respect to the manifest. Nothing here was used to tune the parser.
"""
import collections, json, re, sys, time
from pathlib import Path

from invoice_pdf_extractor import extract_path

ROOT = Path(__file__).resolve().parent.parent
SET = sys.argv[sys.argv.index("--set") + 1] if "--set" in sys.argv else "heldout"
if SET not in ("heldout", "heldout2", "heldout3", "heldout4"):
    sys.exit("--set must be heldout, heldout2, heldout3 or heldout4")
manifest = ROOT / SET / "manifest.json"
files = ROOT / SET / "files"
out = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
engine = "cli"
with_local = False


def run(p):
    g = extract_path(p)
    return dict(doc_type=g.get("doc_type"), no=g.get("invoice_no"), date=g.get("invoice_date"), total=g.get("total"),
                sub=g.get("subtotal"), cur=g.get("currency"), lines=g.get("lines") or [], status=g.get("status", "error"))


norm = lambda s: re.sub(r"[^0-9a-z]", "", str(s or "").lower())
close = lambda a, b: a is not None and b is not None and abs(float(a) - float(b)) < 0.011

def amounts_equal(got, exp):
    got = sorted(float(x) for x in got if x is not None)
    return len(got) == len(exp) and all(close(a, b) for a, b in zip(got, exp))

man = json.load(open(manifest))
results = []
t0 = time.time()
for e in man["files"]:
    local = False
    gt = e["gt"]
    try:
        g = run(Path(files) / e["path"])
    except Exception as ex:  # a crash is a result, not something to hide
        g = dict(doc_type="ERROR " + type(ex).__name__, no=None, date=None, total=None, sub=None, cur=None, lines=[], status="error")
    c = {"doc_type": g["doc_type"] == "invoice",
         "invoice_no": norm(g["no"]) == norm(gt["invoice_no"]),
         "date": g["date"] == gt["invoice_date"],
         "currency": g["cur"] == gt["currency"],
         "total": close(g["total"], gt["total"])}
    if gt.get("subtotal") is not None:
        c["subtotal"] = close(g["sub"], gt["subtotal"])
    fields = ["invoice_no", "date", "currency", "total", "subtotal"]
    lines_scored = bool(gt.get("line_count"))
    if lines_scored:
        c["line_count"] = len(g["lines"]) == gt["line_count"]
        c["line_amounts"] = amounts_equal([ln.get("amount") for ln in g["lines"]], gt["line_amounts"])
    wrong = [k for k, v in c.items() if not v]
    results.append({"id": e["id"], "group": e["group"], "local": local, "status": g["status"], "doc_type": g["doc_type"],
                    "rows": len(g["lines"]), "gt_rows": gt.get("line_count"), "checks": c, "wrong": wrong,
                    "fully_correct": not wrong, "got": {k: g[k] for k in ("no", "date", "total", "sub", "cur")}})

def summarize(rs, title):
    if not rs:
        return
    n = len(rs)
    fc = sum(r["fully_correct"] for r in rs)
    ff = [(k, v) for r in rs for k, v in r["checks"].items() if k in ("invoice_no", "date", "currency", "total", "subtotal")]
    fa = sum(v for _, v in ff)
    lr = [r for r in rs if "line_count" in r["checks"]]
    lc = sum(r["checks"]["line_count"] and r["checks"]["line_amounts"] for r in lr)
    st = collections.Counter(r["status"] for r in rs)
    silent = [r["id"] for r in rs if r["status"] == "ok" and not r["fully_correct"]]
    print(f"\n== {title}: {n} documents")
    print(f"  fully correct documents : {fc}/{n} ({100*fc/n:.1f}%)")
    print(f"  field accuracy          : {fa}/{len(ff)} ({100*fa/len(ff):.1f}%)  [invoice_no, date, currency, total, subtotal]")
    print(f"  line items correct      : {lc}/{len(lr)} docs with ground-truth lines ({100*lc/max(len(lr),1):.1f}%), count AND amounts")
    print(f"  invoice date correct    : {sum(r['checks']['date'] for r in rs)}/{n}")
    print(f"  status                  : ok={st.get('ok',0)} NEEDS_REVIEW={st.get('NEEDS_REVIEW',0)} NO_ROWS={st.get('NO_ROWS',0)} MISMATCH={st.get('MISMATCH',0)} other={n-st.get('ok',0)-st.get('NEEDS_REVIEW',0)-st.get('NO_ROWS',0)-st.get('MISMATCH',0)}")
    print(f"  status ok but wrong     : {len(silent)}")
    per = collections.defaultdict(list)
    for r in rs:
        per[r["group"]].append(r)
    for gname, grp in sorted(per.items()):
        gs = collections.Counter(r["status"] for r in grp)
        print(f"    {gname:<36} n={len(grp):<3} fully correct {sum(r['fully_correct'] for r in grp):<3} "
              f"ok={gs.get('ok',0)} review={gs.get('NEEDS_REVIEW',0)} no_rows={gs.get('NO_ROWS',0)} mismatch={gs.get('MISMATCH',0)} other={len(grp)-gs.get('ok',0)-gs.get('NEEDS_REVIEW',0)-gs.get('NO_ROWS',0)-gs.get('MISMATCH',0)}")

print(f"engine={engine}  seconds={time.time()-t0:.0f}")
summarize(results, "HELD-OUT SET")
miss = collections.Counter(k for r in results for k in r["wrong"])
print("\nmost common wrong checks (held-out set):", dict(miss.most_common()))
if out:
    json.dump(results, open(out, "w"), indent=1, ensure_ascii=False)
