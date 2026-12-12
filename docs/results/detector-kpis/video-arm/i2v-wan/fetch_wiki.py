"""PROTOCOL-I2V-WAN: fetch the wikimedia-qi train rows (split == train, not excluded) on the 5090.
Writes wiki/<pageid>.jpg and wiki.jsonl (pageid, sha256, bytes, width, height, dhash). Resumable."""
import hashlib, io, json, sys, time, urllib.request
from pathlib import Path
from PIL import Image

UA = "tintype-generator-twins/0.1 (research data collection; https://github.com/cheesejaguar/tintype)"
root = Path(sys.argv[1])
dest = root / "wiki"; dest.mkdir(exist_ok=True)
outp = root / "wiki.jsonl"
done = {json.loads(l)["pageid"] for l in open(outp, encoding="utf-8")} if outp.exists() else set()
rows = [json.loads(l) for l in open(root / "pool.jsonl", encoding="utf-8")]
todo = [r for r in rows if r["split"] == "train" and not r.get("excluded") and r["pageid"] not in done]
print("to fetch", len(todo), "already", len(done), flush=True)


def dhash(img):
    g = img.convert("L").resize((9, 8)); px = list(g.getdata()); b = 0
    for y in range(8):
        for x in range(8):
            b = (b << 1) | (px[y * 9 + x] > px[y * 9 + x + 1])
    return f"{b:016x}"


fails = 0
for i, r in enumerate(todo):
    for attempt in range(4):
        try:
            req = urllib.request.Request(r["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = resp.read()
            img = Image.open(io.BytesIO(data)); img.load()
            break
        except Exception as e:
            print("retry", r["pageid"], e, flush=True); time.sleep(10 * (attempt + 1))
    else:
        fails += 1; continue
    (dest / f"{r['pageid']}.jpg").write_bytes(data)
    with open(outp, "a", encoding="utf-8") as f:
        f.write(json.dumps({"pageid": r["pageid"], "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                            "width": img.width, "height": img.height, "dhash": dhash(img)}) + "\n")
    if i % 100 == 0:
        print(i, flush=True)
    time.sleep(0.3)
print("all done; failed", fails, flush=True)
