"""Assemble held-out set v4 and verify SHA256.

Group A is downloaded from its original repositories (pinned commits). Group B (synthetic data rendered
with Typst Universe templates) is copied from heldout4/synthetic/, because re-rendering changes the PDF bytes.

    python heldout4/fetch.py [--out heldout4/files]
"""
import hashlib, json, shutil, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "files"
out.mkdir(parents=True, exist_ok=True)
files = json.load(open(HERE / "manifest.json"))["files"]
bad = 0
for e in files:
    if e["id"].startswith("synthetic/"):
        data = (HERE / "synthetic" / e["id"].rsplit("/", 1)[1]).read_bytes()
    else:
        repo_rev, path = e["source"].split("/blob/", 1)
        repo = repo_rev.replace("https://github.com/", "")
        rev, rel = path.split("/", 1)
        url = f"https://raw.githubusercontent.com/{repo}/{rev}/" + urllib.parse.quote(rel)
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ipe-heldout4"})).read()
    (out / e["path"]).write_bytes(data)
    if hashlib.sha256(data).hexdigest() != e["sha256"]:
        bad += 1
        print("SHA256 MISMATCH", e["id"])
print(f"{len(files)} files in {out}; {bad} mismatches")
sys.exit(1 if bad else 0)
