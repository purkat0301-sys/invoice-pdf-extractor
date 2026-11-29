"""Fresh held-out set v3 (multi-language). Built by script; no document text is printed or read by a person.
Group A (public samples, ground truth = embedded XML, CII or UBL):
 - candidates: every PDF (<5 MB) in the repositories listed in sources_scanned (pinned commits), clear OSI licence only
 - keep: embedded CII/UBL invoice XML with number, issue date, currency and total; type code 380/381/383/384/388/389/751/326/875/876/877
 - drop: SHA256 equal to any file of the 143 set, heldout v2 or dev 11; seller name in the 143 set or heldout v2;
   PDF Producer+Creator pair seen in the 143 set or heldout v2; text layer < 200 chars
 - dedupe (seller, number, total, detected language), so a translated rendering of the same invoice counts as its own layout; at most 3 documents per seller
Group B (third-party layout, synthetic data): 12 invoices rendered by InvoiceGenerator 1.2.0 (BSD) in its own
 en / cs / pt_BR translations and babel number and date formats; ground truth = the values passed in.
Language per document is detected by keyword counts on the text layer (aggregate only).
"""
import glob, hashlib, json, os, re, shutil, subprocess, collections, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pool import info, norm, lang
H = os.path.dirname(os.path.abspath(__file__))
OUT = "/workspace/forge/heldout3"
fp = json.load(open(f"{H}/burned_fp.json")); B = set(fp["shas"]); S = set(fp["sellers"]); P = {tuple(x) for x in fp["pcs"]}
OKL = {"MIT", "Apache-2.0", "AGPL-3.0", "GPL-3.0", "LGPL-3.0", "BSD-3-Clause", "BSD-2-Clause", "Unlicense", "EUPL-1.2", "GPL-2.0"}
TYPES = ("380", "381", "383", "384", "388", "389", "751", "326", "875", "876", "877")
LIC = {}; scanned = []
for f in sorted(glob.glob(f"{H}/*.tree.json")):
    d = json.load(open(f)); LIC[f"{d['repo']}@{d['sha'][:10]}"] = (d["license"], d["sha"]); scanned.append(f"{d['repo']}@{d['sha']} ({d['license']})")
drop = collections.Counter(); kept = []; seen = set(); seen_sha = set(); per_seller = collections.Counter()
shutil.rmtree(f"{OUT}/files", ignore_errors=True); os.makedirs(f"{OUT}/files")
for p in sorted(glob.glob(f"{H}/dl/**/*.pdf", recursive=True)):
    rel = os.path.relpath(p, f"{H}/dl"); parts = rel.split("/"); rk = parts[0] + "/" + parts[1]; path_in_repo = "/".join(parts[2:])
    lic, full = LIC.get(rk, (None, None))
    if lic not in OKL: drop["licence not clear"] += 1; continue
    data = open(p, "rb").read(); sha = hashlib.sha256(data).hexdigest()
    if sha in B: drop["same sha as burned/dev"] += 1; continue
    if sha in seen_sha: drop["duplicate sha"] += 1; continue
    seen_sha.add(sha)
    try: g, pc = info(p)
    except Exception: drop["unreadable"] += 1; continue
    if not g: drop["no invoice xml"] += 1; continue
    if g["type_code"] not in TYPES: drop["not an invoice type"] += 1; continue
    if not (g["invoice_no"] and g["invoice_date"] and g["currency"] and g["total"] is not None): drop["incomplete xml"] += 1; continue
    if norm(g["seller"]) in S: drop["seller in burned sets"] += 1; continue
    if pc in P: drop["generator in burned sets"] += 1; continue
    t = subprocess.run(["pdftotext", p, "-"], capture_output=True, text=True).stdout
    if len(t.strip()) < 200: drop["no text layer"] += 1; continue
    k = (norm(g["seller"]), g["invoice_no"], g["total"], lang(t))
    if k in seen: drop["same seller+number+total"] += 1; continue
    if per_seller[norm(g["seller"])] >= 3: drop["seller cap 3"] += 1; continue
    seen.add(k); per_seller[norm(g["seller"])] += 1
    name = f"{len(kept):03d}.pdf"; shutil.copy(p, f"{OUT}/files/{name}")
    gt = {x: g[x] for x in ("invoice_no", "invoice_date", "currency", "total", "subtotal", "line_count", "line_amounts", "type_code")}
    repo = parts[0] + "/" + parts[1].split("@")[0]
    kept.append({"id": f"{repo}/{path_in_repo}", "group": "A:" + repo, "path": name, "sha256": sha,
                 "source": f"https://github.com/{repo}/blob/{full}/{path_in_repo}", "license": lic, "gt_source": f"embedded {g['fmt']} XML",
                 "lang": lang(t), "seller_country": g["country"], "seller_key": hashlib.sha256(norm(g["seller"]).encode()).hexdigest()[:12],
                 "number_printed": g["invoice_no"] in t, "gt": gt})
nA = len(kept)
for e in json.load(open(f"{H}/synth/gt.json")):
    p = f"{H}/synth/{e['file']}"; data = open(p, "rb").read(); sha = hashlib.sha256(data).hexdigest()
    t = subprocess.run(["pdftotext", p, "-"], capture_output=True, text=True).stdout
    name = f"{len(kept):03d}.pdf"; shutil.copy(p, f"{OUT}/files/{name}")
    kept.append({"id": f"synthetic/InvoiceGenerator/{e['file']}", "group": "B:InvoiceGenerator-" + e["lang"], "path": name, "sha256": sha,
                 "source": "rendered by heldout3/synth_invoicegenerator.py with InvoiceGenerator 1.2.0 (https://github.com/creckx/InvoiceGenerator, BSD), seed 20261129",
                 "license": "generated data; layout BSD (InvoiceGenerator)", "gt_source": "values passed to the renderer",
                 "lang": e["lang"], "locale": e["locale"], "seller_key": hashlib.sha256(norm(e["seller"]).encode()).hexdigest()[:12],
                 "number_printed": e["gt"]["invoice_no"] in t, "gt": e["gt"]})
man = {"name": "invoice-pdf-extractor fresh held-out set v3 (multi-language)", "created": "2026-11-29",
       "frozen_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC+8"), "rules": __doc__,
       "sources_scanned": scanned,
       "conventions": {"total": "grand total incl. VAT (CII GrandTotalAmount / UBL TaxInclusiveAmount), not the amount due",
                       "credit_notes": "amounts as in the XML (EN 16931: positive)", "lines": "documents without XML line items are not scored on lines; line amounts are net line totals",
                       "dates": "ISO yyyy-mm-dd"},
       "files": kept}
json.dump(man, open(f"{OUT}/manifest.json", "w"), indent=1, ensure_ascii=False)
print("group A", nA, "group B", len(kept) - nA, "total", len(kept))
print("dropped (group A)", dict(drop))
print("lang", dict(collections.Counter(e["lang"] for e in kept)))
print("groups", dict(collections.Counter(e["group"] for e in kept)))
print("distinct sellers", len({e["seller_key"] for e in kept}), "number printed", sum(e["number_printed"] for e in kept))
print("type codes", dict(collections.Counter(e["gt"]["type_code"] for e in kept)), "with lines", sum(1 for e in kept if e["gt"]["line_count"]))
