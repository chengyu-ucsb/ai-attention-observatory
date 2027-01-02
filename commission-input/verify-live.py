import json
from hashlib import sha1
from urllib.request import urlopen
from urllib.parse import urljoin
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time
base = "https://chengyu-ucsb.github.io/ai-attention-observatory/"
def read(path):
    with urlopen(urljoin(base, path), timeout=45) as response:
        return response.read()
def check():
    nonce = "?verify=" + str(time.time_ns())
    pending = json.loads(read("data/art-commissions.json" + nonce))["pending"]
    manifest = json.loads(read("data/reader-manifest.json" + nonce))
    cards = {"doi:" + row["doi"].lower(): row for row in json.loads(read(manifest["index_url"])) if row.get("doi")}
    entries = json.loads(Path("commission-input/reviewed.json").read_text())
    def validate(entry):
        identity = entry["id"]
        assert identity not in pending, identity
        card = cards[identity]
        detail = json.loads(read(card["article_payload"]))
        assert detail["doi"].lower() == identity[4:]
        for idx, key in enumerate(["src", "thumbnail_src"]):
            path = entry["record"][key]
            assert card["editorial_art"][key] == detail["editorial_art"][key] == path
            img = read(path)
            assert sha1(b"blob " + str(len(img)).encode() + b"\0" + img).hexdigest() == entry["blobs"][idx]
        print("Verified card, detail and both WebPs", identity)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(validate, entries))
for retry in range(12):
    try:
        check()
        break
    except Exception as exc:
        if retry == 11:
            raise
        print("Waiting for Pages", repr(exc), flush=True)
        time.sleep(25)
