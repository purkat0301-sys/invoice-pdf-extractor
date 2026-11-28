"""Download the fresh held-out set v2 from its original repositories (pinned commits) and verify SHA256.

    python heldout2/fetch.py [--out heldout2/files]
"""
import hashlib, json, sys, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else HERE / "files"
out.mkdir(parents=True, exist_ok=True)
bad = 0
for e in json.load(open(HERE / "manifest.json"))["files"]:
    repo_rev, path = e["source"].split("/blob/", 1)
    repo = repo_rev.replace("https://github.com/", "")
    rev, rel = path.split("/", 1)
    url = f"https://raw.githubusercontent.com/{repo}/{rev}/" + urllib.parse.quote(rel)
    data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ipe-heldout2"})).read()
    (out / e["path"]).write_bytes(data)
    if hashlib.sha256(data).hexdigest() != e["sha256"]:
        bad += 1
        print("SHA256 MISMATCH", e["id"])
print(f"{len(json.load(open(HERE / 'manifest.json'))['files'])} files in {out}; {bad} mismatches")
sys.exit(1 if bad else 0)
