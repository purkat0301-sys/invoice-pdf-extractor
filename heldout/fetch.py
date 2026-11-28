"""Download the held-out documents from their original sources (pinned revisions) and verify SHA256.

    python heldout/fetch.py [--out heldout/files]

ZUGFeRD corpus (Apache-2.0), Azure-Samples/document-intelligence-code-samples (MIT) and the Russian
test split from huggingface.co/datasets/necrasov-ilya/ru-invoice-extraction-benchmark (Apache-2.0).
The Russian documents are plain text there; they are rendered to one-line-per-row PDFs here with fpdf2
and DejaVu Sans (pip install fpdf2; DejaVu is common on Linux). Their SHA256 can differ between fpdf2
versions, so a mismatch for ru/ files is a warning, not an error.
"""
import hashlib, io, json, sys, urllib.parse, urllib.request, zipfile
from pathlib import Path

HERE = Path(__file__).parent
ZREV = "02d4b5684738cb2d9faac2cec6599dc0e86c16d5"
AREV = "66364dd9562934d5a55cfdc629336a691c60a219"
HREV = "097b4b1789ff6b90d1077cc5f67bff28e79b5fad"
out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "files"
manifest = json.load(open(HERE / "manifest.json"))

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "invoice-pdf-extractor-heldout-fetch"})) as r:
        return r.read()

zip_cache = {}
bad = warn = 0
for e in manifest["files"]:
    dst = out / e["path"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    if e["id"].startswith("zf/"):
        rel = e["id"][3:]
        data = get(f"https://raw.githubusercontent.com/ZUGFeRD/corpus/{ZREV}/" + urllib.parse.quote(rel))
    elif e["id"].startswith("az/"):
        name = e["id"][3:]
        if "member" in e["source"]:
            member = e["source"].split("member ")[1].rstrip(")")
            if "z" not in zip_cache:
                zip_cache["z"] = zipfile.ZipFile(io.BytesIO(get(
                    f"https://raw.githubusercontent.com/Azure-Samples/document-intelligence-code-samples/{AREV}/Data/invoice/invoice-sample_data_with_labels.zip")))
            data = zip_cache["z"].read("sample_data_with_labels/" + member)
        else:
            data = get(f"https://raw.githubusercontent.com/Azure-Samples/document-intelligence-code-samples/{AREV}/Data/invoice/{name}")
    else:  # ru/invoice-0NN
        from fpdf import FPDF
        if "ru" not in zip_cache:
            zip_cache["ru"] = {json.loads(l)["id"]: json.loads(l) for l in get(
                f"https://huggingface.co/datasets/necrasov-ilya/ru-invoice-extraction-benchmark/resolve/{HREV}/data/test.jsonl").decode("utf-8").splitlines()}
        d = zip_cache["ru"][e["id"][3:]]
        pdf = FPDF(); pdf.add_page()
        pdf.add_font("dv", "", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"); pdf.set_font("dv", size=8.5)
        for line in d["text"].splitlines():
            pdf.multi_cell(0, 4.6, line if line.strip() else " ", new_x="LMARGIN", new_y="NEXT")
        import datetime; pdf.set_creation_date(datetime.datetime(2026, 1, 1))
        data = bytes(pdf.output())
    dst.write_bytes(data)
    got = hashlib.sha256(data).hexdigest()
    if got != e["sha256"]:
        if e["id"].startswith("ru/"):
            warn += 1
        else:
            bad += 1; print("SHA256 MISMATCH", e["id"])
print(f"{len(manifest['files'])} files in {out}; {bad} mismatches; {warn} warnings (rendered Russian PDFs)")
sys.exit(1 if bad else 0)
