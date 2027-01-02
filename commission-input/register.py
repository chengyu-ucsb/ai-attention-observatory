import json
import os
import subprocess
from pathlib import Path

def git(*args):
    return subprocess.check_output(["git", *args])

def public_build():
    subprocess.run(["python", "scripts/build_public.py"], check=True)

def pending():
    return json.loads(Path("data/article-art-state.json").read_text())["commissioning"]["pending"]

source = os.environ["GITHUB_SHA"]
import urllib.request
live = json.load(urllib.request.urlopen("https://chengyu-ucsb.github.io/ai-attention-observatory/data/art-commissions.json", timeout=60))
print("Live queue before registration", live)
entries = json.loads(git("show", source + ":commission-input/reviewed.json"))
public_build()
eligible = pending()
path = Path("data/article-art-overrides.json")
manifest = json.loads(path.read_text())
ready = []
for entry in entries:
    identity, record = entry["id"], entry["record"]
    if identity not in eligible or identity in manifest["overrides"]:
        continue
    for field, proof in zip(("src", "thumbnail_src"), entry["blobs"]):
        name = record[field]
        assert git("rev-parse", source + ":" + name).decode().strip() == proof
        assert not Path(name).exists()
        Path(name).write_bytes(git("show", source + ":" + name))
    manifest["overrides"][identity] = record
    ready.append(identity)
if not ready:
    raise SystemExit("No eligible unregistered commissions remain")
path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
for identity in ready:
    subprocess.run(["python", "scripts/article_art_queue.py", "--approve-reviewed", identity], check=True)
public_build()
assert set(ready).isdisjoint(pending())
assert set(ready) <= json.loads(Path("data/article-art-state.json").read_text())["commissioning"]["approved"].keys()
print("Reviewed IDs", ready)
