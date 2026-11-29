"""Fresh held-out set v4. Built by script; no document text is printed or read by a person.
Group A (public samples, ground truth = embedded CII/UBL XML):
 - candidates: PDFs (<5 MB, first 80 per repository) in GitHub repositories found by repository search
   (zugferd, factur-x, xrechnung, e-invoice, peppol, ubl, zatca, fatturapa, facturae, ksef, e-factura, invoice pdf ...),
   pinned commits, clear OSI licence only; every repository already scanned for heldout v3 is excluded, and so is
   ZUGFeRD/corpus (source of the 143 set)
 - keep: embedded invoice XML with number, issue date, currency and total; invoice type codes as in v3
 - drop: SHA256 of any file in the 143 set, v2, v3 or dev 11; seller name or PDF Producer+Creator pair seen in those sets;
   text layer < 200 chars; invoice number not printed in the text layer
 - dedupe (seller, number, total, detected language); at most 3 documents per seller
Group B (third-party layouts, synthetic data): 14 invoices rendered by render4.py with three Typst Universe templates
 (invoice-maker 1.1.0 ISC: en, de, es, it; ledger-rail 0.1.0 MIT AND MIT-0: en, nl, fr; rubrol-invoice 0.1.0 Apache-2.0: en).
 InvoiceGenerator (used in v3 and now a dev layout) is not used. es/it/nl/fr labels were supplied by the set builder
 through the templates' translation hooks. Ground truth = values passed in; kept only if number and total strings occur
 in the text layer (checked by script).
"""
import glob, hashlib, json, os, subprocess, collections, sys, datetime, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pool import info, norm, lang
H = os.path.dirname(os.path.abspath(__file__)); OUT = "/workspace/forge/heldout4"
fp = json.load(open(f"{H}/burned_fp.json")); B = set(fp["shas"]); S = set(fp["sellers"]); P = {tuple(x) for x in fp["pcs"]}
USED = {l.strip().lower() for l in open(f"{H}/used_repos_v3.txt")} | {"zugferd/corpus"}  # plus v2 sources appended to used_repos_v3.txt
OKL = {"MIT", "Apache-2.0", "AGPL-3.0", "GPL-3.0", "LGPL-3.0", "BSD-3-Clause", "BSD-2-Clause", "Unlicense", "EUPL-1.2", "GPL-2.0", "MPL-2.0", "ISC", "0BSD", "CC0-1.0"}
TYPES = ("380", "381", "383", "384", "388", "389", "751", "326", "875", "876", "877")
LIC = {}; scanned = []
for f in sorted(glob.glob(f"{H}/*.tree.json")):
    d = json.load(open(f))
    if d["repo"].lower() in USED: continue
    LIC[f"{d['repo']}@{d['sha'][:10]}"] = (d["license"], d["sha"]); scanned.append(f"{d['repo']}@{d['sha']} ({d['license']})")
drop = collections.Counter(); kept = []; seen = set(); seen_sha = set(); per_seller = collections.Counter()
shutil.rmtree(f"{OUT}/files", ignore_errors=True); os.makedirs(f"{OUT}/files")
for p in sorted(glob.glob(f"{H}/dl/**/*.pdf", recursive=True)):
    rel = os.path.relpath(p, f"{H}/dl"); parts = rel.split("/"); rk = parts[0] + "/" + parts[1]; path_in_repo = "/".join(parts[2:])
    if (parts[0] + "/" + parts[1].split("@")[0]).lower() in USED: drop["repository used before"] += 1; continue
    lic, full = LIC.get(rk, (None, None))
    if lic not in OKL: drop["licence not clear"] += 1; continue
    sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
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
    if g["invoice_no"] not in t: drop["number not printed"] += 1; continue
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
                 "number_printed": True, "gt": gt})
nA = len(kept)
for e in json.load(open(f"{H}/synth/gt.json")):
    if not all(e["probes_found"].values()): drop["synthetic probe missing"] += 1; continue
    p = f"{H}/synth/{e['file']}"; sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
    name = f"{len(kept):03d}.pdf"; shutil.copy(p, f"{OUT}/files/{name}")
    kept.append({"id": f"synthetic/typst/{e['file']}", "group": "B:" + e["template"].split()[0] + "-" + e["lang"], "path": name, "sha256": sha,
                 "source": f"rendered by heldout4/render4.py with Typst Universe template {e['template']}, seed 20261130",
                 "license": "generated data; layout " + e["template"].split("(")[1].rstrip(")"), "gt_source": "values passed to the renderer",
                 "lang": e["lang"], "seller_key": hashlib.sha256(norm(e["seller"]).encode()).hexdigest()[:12], "number_printed": True, "gt": e["gt"]})
man = {"name": "invoice-pdf-extractor fresh held-out set v4", "created": "2026-11-29",
       "frozen_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC+8"), "rules": __doc__, "sources_scanned": scanned,
       "conventions": {"total": "grand total incl. VAT (CII GrandTotalAmount / UBL TaxInclusiveAmount), not the amount due",
                       "credit_notes": "amounts as in the XML (EN 16931: positive)", "lines": "documents without line items are not scored on lines; line amounts are net line totals",
                       "dates": "ISO yyyy-mm-dd"}, "files": kept}
json.dump(man, open(f"{OUT}/manifest.json", "w"), indent=1, ensure_ascii=False)
print("group A", nA, "group B", len(kept) - nA, "total", len(kept)); print("dropped", dict(drop))
print("lang", dict(collections.Counter(e["lang"] for e in kept))); print("groups", dict(collections.Counter(e["group"] for e in kept)))
print("distinct sellers", len({e["seller_key"] for e in kept}), "licences", dict(collections.Counter(e["license"] for e in kept)))
print("type codes", dict(collections.Counter(e["gt"]["type_code"] for e in kept)), "with lines", sum(1 for e in kept if e["gt"]["line_count"]))
