#!/usr/bin/env python3
"""TPB v3 pilot (docs/benchmark/v3/PILOT.md): 600 photos, 600 AI twins, three versions, the gates.

Stages, run in order. Each one resumes where it stopped, and all state is under ROOT:

  fetch       CSAFE iPhone12.zip: size and MD5 checked, SHA-256 recorded
  list        natural-scene photos, perceptual hashes, scenes          -> photos.jsonl
  assign      the picking order and the first 600 assignments          -> order.json
  caption     one caption per assigned photo                           -> captions.jsonl
  generate    paid generators, one at a time (--count 4, then 100)     -> gen/<slug>/, meta.jsonl
  prompts     prompts and seeds for a local generator                  -> gen/<slug>/prompts.jsonl
  adopt       record a local generator's finished files in meta.jsonl
  versions    clean, social and screenshot copies of every pair        -> versions/, versions.jsonl
  recaption   captions of both classes' clean copies, for the text probe
  embed       SigLIP embeddings of 64-pixel thumbnails (needs torch and transformers)
  gates       every check in PILOT.md                                  -> gates.json

The OpenRouter key comes from OPENROUTER_API_KEY or ~/.tintype.env and is never printed or logged.
No detector runs here. Needs Pillow and numpy.
"""
import argparse
import base64
import collections
import datetime
import hashlib
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageOps

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
from build_tpb_v2 import NEAR, is_image, phash  # noqa: E402

ROOT = Path("/Volumes/veracity-data/data/tpb-v3/pilot")
API = "https://openrouter.ai/api/v1"
UA = "photo-benchmark-pilot/1"
ZIP = {"url": "https://ndownloader.figshare.com/files/49390186", "bytes": 26715207404,
       "md5": "867f20d52f359dbf693e49b8c1f1b48b"}
SOURCE = {"source": "figshare 26932084 v1, iPhone12.zip", "source_url": "https://doi.org/10.25380/iastate.26932084.v1",
          "licence": "CC BY 4.0"}
INSTRUCTION = REPO / "docs/generators/imagen-3/caption_prompt.txt"
CONFIG = REPO / "docs/benchmark/v3/pilot-generators.json"
PER_GENERATOR = 100
SPEND_CAP = 40.0
SEED, DRAWS, FOLDS = 20261223, 2000, 5
CLEAN = [(1024, 768), (960, 720), (896, 672), (832, 624), (768, 576)]
SOCIAL_LONG, SOCIAL_Q = 1080, (61, 92)
SHOT = {"viewport": (414, 896), "scale": 2, "content": 378}  # CSS pixels
VERSIONS = ("clean", "social", "screenshot")
SIGLIP = ("google/siglip-base-patch16-224", "7fd15f0689c79d79e38b1c2e2e2370a7bf2761ed")
GATES = {"encoding": 0.60, "ks": 0.10, "content": 0.70, "refusals": 0.10, "cost_ratio": 2.0}
LOCK = threading.Lock()
np.seterr(divide="ignore", over="ignore", invalid="ignore")  # numpy on Apple's BLAS warns on correct products; auroc_ci checks its input


# ------------------------------------------------------------------ helpers

def draw(salt, key, n):
    """A fixed integer in 0..n-1 for a key."""
    return int(hashlib.sha256(f"tpb-v3-{salt}:{key}".encode()).hexdigest()[:8], 16) % n


def order_key(salt, key):
    return hashlib.sha256(f"tpb-v3-{salt}:{key}".encode()).hexdigest()


def read_jsonl(p):
    p = Path(p)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def append_jsonl(p, row):
    with LOCK, open(p, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def config():
    return json.loads(CONFIG.read_text())


def load_script(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), REPO / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ------------------------------------------------------------------ photos and scenes

def cmd_fetch(a):
    dest = a.root / "src/iPhone12.zip"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists() or dest.stat().st_size != ZIP["bytes"]:
        subprocess.run(["curl", "-fL", "--retry", "5", "-C", "-", "--limit-rate", "25M", "-A", UA, "-o", str(dest), ZIP["url"]], check=True)
    if dest.stat().st_size != ZIP["bytes"]:
        sys.exit(f"size {dest.stat().st_size}, expected {ZIP['bytes']}")
    md5, sha = hashlib.md5(), hashlib.sha256()
    with open(dest, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            md5.update(b)
            sha.update(b)
    if md5.hexdigest() != ZIP["md5"]:
        sys.exit(f"MD5 {md5.hexdigest()}, expected {ZIP['md5']}")
    (a.root / "src/iPhone12.json").write_text(json.dumps({**SOURCE, **ZIP, "sha256": sha.hexdigest(), "checked": now()}, indent=1))
    print("fetch: size and MD5 match; SHA-256", sha.hexdigest())


def natural_member(name):
    return "/natural/" in "/" + name and is_image(name) and "corrupt" not in name.lower()


def taken(im):
    """Capture time in seconds from EXIF DateTimeOriginal, or None."""
    try:
        v = im.getexif().get_ifd(0x8769).get(0x9003)
        return datetime.datetime.strptime(v, "%Y:%m:%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc).timestamp()
    except Exception:
        return None


def scenes(photos, gap=10, span=120):
    """Scene id per photo: consecutive shots of one phone (gaps up to `gap` s, at most `span` s long),
    joined with every photo whose perceptual hash is within NEAR bits. The id is the first member name."""
    parent = {p["member"]: p["member"] for p in photos}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def join(x, y):
        x, y = find(x), find(y)
        parent[max(x, y)] = min(x, y)

    phones = collections.defaultdict(list)
    for p in photos:
        if p["time"] is not None:
            phones[p["phone"]].append(p)
    for shots in phones.values():
        shots.sort(key=lambda p: (p["time"], p["member"]))
        start = prev = shots[0]
        for p in shots[1:]:
            if p["time"] - prev["time"] <= gap and p["time"] - start["time"] <= span:
                join(p["member"], start["member"])
            else:
                start = p
            prev = p
    h = np.array([int(p["phash"], 16) for p in photos], dtype=np.uint64)
    for i in range(len(photos) - 1):
        for j in np.nonzero(np.bitwise_count(h[i + 1:] ^ h[i]) <= NEAR)[0]:
            join(photos[i]["member"], photos[i + 1 + int(j)]["member"])
    return {m: find(m) for m in parent}


def cmd_list(a):
    zf = zipfile.ZipFile(a.root / "src/iPhone12.zip")
    names = [i.filename for i in zf.infolist() if not i.is_dir()]
    natural = sorted(n for n in names if natural_member(n))
    photos, bad = [], []
    lock = threading.Lock()

    def one(n):
        with lock:
            data = zf.read(n)
        try:
            im = Image.open(io.BytesIO(data))
            t, (w, h), fmt = taken(im), im.size, im.format
            im.load()
            ph = phash(data)
        except Exception as e:
            return n, None, repr(e)[:120]
        return n, {"member": n, "phone": n.split("/natural/")[0], "lens": n.split("/natural/")[1].split("/")[0], "time": t,
                   "width": w, "height": h, "format": fmt, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                   "phash": f"{ph:016x}"}, None

    with ThreadPoolExecutor(a.workers) as ex:
        for n, row, err in ex.map(one, natural):
            photos.append(row) if row else bad.append({"member": n, "error": err})
    sc = scenes(photos)
    with open(a.root / "photos.jsonl", "w") as f:
        for p in photos:
            f.write(json.dumps({**p, "scene": sc[p["member"]]}) + "\n")
    (a.root / "list.json").write_text(json.dumps({
        "members": len(names), "natural": len(natural), "decoded": len(photos), "undecodable": bad, "scenes": len(set(sc.values())),
        "without_time": sum(p["time"] is None for p in photos), "largest_scene": max(collections.Counter(sc.values()).values())}, indent=1))
    print((a.root / "list.json").read_text())


def picking_order(photos):
    """Every photo, one per scene per round. Scenes and the photos inside them are in hashed order.
    A photo within NEAR bits of an earlier pick waits until every other photo has been listed."""
    by = collections.defaultdict(list)
    for p in photos:
        by[p["scene"]].append(p)
    order = sorted(by, key=lambda s: order_key("pilot-scene", s))
    for s in order:
        by[s].sort(key=lambda p: order_key("pilot-photo", p["member"]))
    first, late = [], []
    kept = {s: [] for s in order}  # near-duplicates always share a scene, so comparing inside it is enough
    for r in range(max(map(len, by.values()))):
        for s in order:
            if r < len(by[s]):
                p = by[s][r]
                h = int(p["phash"], 16)
                dup = any(bin(h ^ k).count("1") <= NEAR for k in kept[s])
                kept[s].append(h)
                (late if dup else first).append(p)
    return first + late


def assign(order, slugs, per=PER_GENERATOR):
    """{slug: [member, ...]} for the first per x len(slugs) photos. A generator that already has a scene is
    passed over while another generator with room does not have it."""
    got, has = {s: [] for s in slugs}, {s: set() for s in slugs}
    for i, p in enumerate(order[:per * len(slugs)]):
        turn = [slugs[(i + k) % len(slugs)] for k in range(len(slugs))]
        room = [s for s in turn if len(got[s]) < per]
        s = next((s for s in room if p["scene"] not in has[s]), room[0])
        got[s].append(p["member"])
        has[s].add(p["scene"])
    return got


def replacement(order, used, slug_scenes):
    """The next unused photo in order whose scene this generator lacks, else the next unused photo."""
    free = [p for p in order if p["member"] not in used]
    return next((p for p in free if p["scene"] not in slug_scenes), free[0] if free else None)


def cmd_assign(a):
    out = a.root / "order.json"
    if out.exists():
        sys.exit("order.json exists; the assignment is fixed once")
    order = picking_order(read_jsonl(a.root / "photos.jsonl"))
    slugs = [g["slug"] for g in config()["generators"]]
    if len(order) < PER_GENERATOR * len(slugs):
        sys.exit(f"only {len(order)} photos")
    got = assign(order, slugs, PER_GENERATOR)
    scene = {p["member"]: p["scene"] for p in order}
    out.write_text(json.dumps({"order": [p["member"] for p in order], "assigned": got}, indent=0))
    for s in slugs:
        print(s, len(got[s]), "photos,", len({scene[m] for m in got[s]}), "scenes")


# ------------------------------------------------------------------ OpenRouter

def key():
    k = os.environ.get("OPENROUTER_API_KEY")
    env = Path.home() / ".tintype.env"
    if not k and env.exists():
        for line in env.read_text().splitlines():
            line = line.strip().removeprefix("export ").strip()
            if line.startswith("OPENROUTER_API_KEY="):
                k = line.split("=", 1)[1].strip().strip("'\"")
    return k or sys.exit("no OpenRouter key")


def http(path, k, body=None, timeout=300):
    req = urllib.request.Request(f"{API}/{path}", headers={"Authorization": f"Bearer {k}", "User-Agent": UA, "Content-Type": "application/json"},
                                 data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except Exception:
            return e.code, {"error": str(e)}
    except Exception as e:
        return 0, {"error": repr(e)[:200]}


class Budget:
    """Every request reserves its ceiling before it is sent. Nothing is sent that could pass the cap or the key's own limit."""

    def __init__(self, root, k, cap=SPEND_CAP):
        self.path, self.k, self.cap, self.held, self.lock = root / "spend.jsonl", k, cap, 0.0, threading.Lock()
        self.spent = sum(r["cost"] for r in read_jsonl(self.path))
        s, d = http("key", k, timeout=30)
        left = (d.get("data") or {}).get("limit_remaining") if s == 200 else None
        if s != 200:
            sys.exit(f"key check failed: HTTP {s}")
        self.limit = min(cap, self.spent + left - 0.5) if left is not None else cap

    def reserve(self, ceiling):
        with self.lock:
            if self.spent + self.held + ceiling > self.limit:
                return False
            self.held += ceiling
            return True

    def settle(self, ceiling, cost, status=200, **what):
        """A cost that is not reported counts at the ceiling, unless the service answered with an error.
        A dropped or timed-out request (status 0) may still have been billed, so it also counts at the ceiling."""
        if cost is None and status not in (0, 200):
            cost = 0.0
        with self.lock:
            self.held -= ceiling
            charged = ceiling if cost is None else cost
            self.spent += charged
            with open(self.path, "a") as f:
                f.write(json.dumps({"date": now(), "cost": charged, "reported": cost is not None, **what}) + "\n")


POLICY = re.compile(r"safety|moderat|content.?(filter|policy)|policy|blocked|sensitive|prohibited|flagged|responsible ai", re.I)
RETRY = {0, 408, 409, 425, 429, 500, 502, 503, 504, 520, 522, 524, 529}


def outcome(status, resp, image):
    """image, refusal (the request was understood and declined) or error (anything else)."""
    if image:
        return "image"
    text = json.dumps(resp)
    if "openrouter_key_limit" in text or "insufficient" in text.lower():
        return "error"
    if status == 200 or (status in (400, 403, 422, 451) and POLICY.search(text)):
        return "refusal"
    return "error"


def rendition(im, long_side=1536):
    im = upright_srgb(im)
    s = long_side / max(im.size)
    if s < 1:
        im = im.resize((round(im.width * s), round(im.height * s)), Image.Resampling.LANCZOS)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95)
    return b.getvalue()


def ask_caption(k, budget, model, ceiling, jpeg, what):
    """(caption or None, row). One reply is used, unedited; only a failed transport is asked again."""
    body = {"model": model, "max_tokens": 2000, "usage": {"include": True}, "messages": [{"role": "user", "content": [
        {"type": "text", "text": INSTRUCTION.read_text().strip()},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}}]}]}
    for attempt in range(4):
        if not budget.reserve(ceiling):
            return None, None
        status, d = http("chat/completions", k, body, timeout=120)
        cost = (d.get("usage") or {}).get("cost")
        budget.settle(ceiling, cost, status, kind="caption", what=what)
        if status not in RETRY:
            break
        time.sleep(2 ** attempt)
    text = None
    if status == 200 and d.get("choices"):
        text = (d["choices"][0]["message"].get("content") or "").strip() or None
    return text, {"caption_model": model, "caption_model_reported": d.get("model"), "status": status, "caption": text, "cost": cost,
                  "instruction_sha256": hashlib.sha256(INSTRUCTION.read_bytes()).hexdigest(), "date": now(),
                  "error": None if text else json.dumps(d)[:400]}


def photo_bytes(root, member):
    p = root / "orig/real" / (hashlib.sha256(member.encode()).hexdigest()[:16] + Path(member).suffix.lower())
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        with LOCK:
            data = zipfile.ZipFile(root / "src/iPhone12.zip").read(member)
        p.write_bytes(data)
    return p, p.read_bytes()


def current(root):
    """{slug: [members in use]}: the first assignment, with refused photos replaced in the order they were refused."""
    st = json.loads((root / "order.json").read_text())
    photos = {p["member"]: p for p in read_jsonl(root / "photos.jsonl")}
    order = [photos[m] for m in st["order"]]
    got = {s: list(ms) for s, ms in st["assigned"].items()}
    used = {m for ms in got.values() for m in ms}
    for r in read_jsonl(root / "dropped.jsonl"):
        ms = got[r["slug"]]
        i = ms.index(r["member"])
        ms.pop(i)
        new = replacement(order, used, {photos[m]["scene"] for m in ms})
        if new:
            used.add(new["member"])
            ms.append(new["member"])
    return got, photos


def drop(root, slug, member, reason):
    append_jsonl(root / "dropped.jsonl", {"slug": slug, "member": member, "reason": reason, "date": now()})


def captions(root):
    return {r["member"]: r["caption"] for r in read_jsonl(root / "captions.jsonl") if r.get("caption")}


def cmd_caption(a):
    c, k = config()["captions"], key()
    budget = Budget(a.root, k)
    while True:
        have = captions(a.root)
        got, _ = current(a.root)
        waiting = {g["slug"] for g in config()["generators"] if g["route"] == "waiting"}
        todo = [(s, m) for s, ms in got.items() for m in ms if m not in have and s not in waiting]
        if not todo:
            break
        stop = []

        def one(x):
            slug, m = x
            path, data = photo_bytes(a.root, m)
            text, row = ask_caption(k, budget, c["id"], c["ceiling"], rendition(Image.open(io.BytesIO(data))), m)
            if row is None:
                stop.append(m)
                return
            append_jsonl(a.root / "captions.jsonl", {"member": m, **row})
            if text is None:
                if row["status"] == 200:
                    drop(a.root, slug, m, "no caption")
                else:
                    stop.append(m)
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(one, todo))
        if stop:
            sys.exit(f"caption: stopped with {len(stop)} photos left (spend guard or errors); spent {budget.spent:.3f}")
    print(f"caption: {len(captions(a.root))} captions; spent {budget.spent:.3f}")


def request_body(g, prompt, ratio):
    shape = {"size": g["sizes"][ratio]} if "sizes" in g else {"aspect_ratio": ratio}
    return "images", {"model": g["id"], "prompt": prompt, **shape, **g["params"]}


def image_of(resp):
    """(bytes, mime) of the image in a reply, or (None, None)."""
    try:
        d = resp["data"][0]
        return base64.b64decode(d["b64_json"]), d.get("media_type")
    except (KeyError, IndexError, TypeError, ValueError):
        return None, None


def im_format(raw):
    return Image.open(io.BytesIO(raw)).format


def embedded_labels(raw):
    """Provenance labels found in a delivered file's metadata, by their marker strings."""
    marks = {"c2pa": (b"c2pa", b"jumb"), "iptc-ai": (b"trainedAlgorithmicMedia",), "aigc": (b"AIGC", b"TC260")}
    return sorted(k for k, v in marks.items() if any(x in raw for x in v))


def nearest(ratios, w, h):
    val = {r: int(r.split(":")[0]) / int(r.split(":")[1]) for r in ratios}
    return min(ratios, key=lambda r: abs(np.log(val[r] * h / w)))


def cmd_generate(a):
    g = next(x for x in config()["generators"] if x["slug"] == a.generator)
    if g["route"] != "openrouter":
        sys.exit("local generator: use prompts, the local script, then adopt")
    k = key()
    budget = Budget(a.root, k)
    d = a.root / "gen" / g["slug"]
    d.mkdir(parents=True, exist_ok=True)
    meta = a.root / "meta.jsonl"
    halt = []
    for _ in range(PER_GENERATOR * 2):
        rows = [r for r in read_jsonl(meta) if r["slug"] == g["slug"]]
        done = {r["member"] for r in rows if r["outcome"] == "image"}
        got, photos = current(a.root)
        caps = captions(a.root)
        want = [m for m in got[g["slug"]][:a.count] if m not in done]
        if not want or halt:
            break
        ready = [m for m in want if m in caps]
        if not ready:
            sys.exit(f"{len(want)} photos have no caption yet; run caption")

        def one(m):
            if halt:
                return
            p = photos[m]
            im = upright_srgb(Image.open(io.BytesIO(photo_bytes(a.root, m)[1])))
            ratio = nearest(g["ratios"], *im.size)
            path, body = request_body(g, caps[m], ratio)
            if g.get("seeded"):
                body["seed"] = draw(f"seed:{g['slug']}", m, 2**31)
            for attempt in range(4):
                if not budget.reserve(g["ceiling"]):
                    halt.append("spend guard")
                    return
                t0 = time.time()
                status, resp = http(path, k, body)
                raw, mime = image_of(resp)
                cost = (resp.get("usage") or {}).get("cost")
                budget.settle(g["ceiling"], cost, status, kind="image", slug=g["slug"], what=m)
                if raw or status not in RETRY:
                    break
                time.sleep(2 ** attempt)
            resp.pop("user_id", None)
            row = {"slug": g["slug"], "generator": g["name"], "member": m, "scene": p["scene"], **SOURCE, "photo_sha256": p["sha256"],
                   "prompt": caps[m], "caption_model": config()["captions"]["id"], "model_requested": g["id"], "model": resp.get("model"),
                   "provider": resp.get("provider"), "request": {x: y for x, y in body.items() if x != "prompt"}, "seed": body.get("seed"),
                   "status": status, "outcome": outcome(status, resp, raw), "cost": cost, "seconds": round(time.time() - t0, 1), "date": now(),
                   "subject": re.split(r"(?<=[.!?])\s", caps[m])[0][:200]}
            if raw:
                f = d / (hashlib.sha256(m.encode()).hexdigest()[:16] + {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}.get(im_format(raw), ".bin"))
                f.write_bytes(raw)
                row.update(path=str(f.relative_to(a.root)), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw), mime=mime, format=im_format(raw),
                           size=list(Image.open(io.BytesIO(raw)).size), labels=embedded_labels(raw))
            else:
                row["reply"] = json.dumps(resp)[:600]
            append_jsonl(meta, row)
            if row["outcome"] == "refusal":
                drop(a.root, g["slug"], m, "refused")
            elif row["outcome"] == "error":
                halt.append(f"HTTP {status}: {row['reply'][:200]}")
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(one, ready))
    rows = [r for r in read_jsonl(meta) if r["slug"] == g["slug"]]
    n = sum(r["outcome"] == "image" for r in rows)
    spent = sum(r["cost"] for r in read_jsonl(a.root / "spend.jsonl") if r.get("slug") == g["slug"])
    print(f"{g['slug']}: {n} images, {sum(r['outcome'] == 'refusal' for r in rows)} refused, ${spent:.3f} "
          f"(${spent / max(n, 1):.4f} an image, registered ${g['estimate']}); pilot total ${budget.spent:.3f}"
          + (f"\nSTOPPED: {halt[0]}" if halt else ""))
    sys.exit(1 if halt else 0)


def cmd_prompts(a):
    """Prompts, sizes and seeds for a local generator. No photo leaves this folder."""
    g = next(x for x in config()["generators"] if x["slug"] == a.generator)
    got, photos = current(a.root)
    caps = captions(a.root)
    d = a.root / "gen" / g["slug"]
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "prompts.jsonl", "w") as f:
        for m in got[g["slug"]]:
            w, h = upright_srgb(Image.open(io.BytesIO(photo_bytes(a.root, m)[1]))).size
            size = g["size"] if w >= h else g["size"][::-1]
            f.write(json.dumps({"id": hashlib.sha256(m.encode()).hexdigest()[:16], "member": m, "prompt": caps[m], "width": size[0], "height": size[1],
                                "seed": draw(f"seed:{g['slug']}", m, 2**32)}) + "\n")


def cmd_adopt(a):
    g = next(x for x in config()["generators"] if x["slug"] == a.generator)
    _, photos = current(a.root)
    d = a.root / "gen" / g["slug"]
    done = {r["member"] for r in read_jsonl(a.root / "meta.jsonl") if r["slug"] == g["slug"]}
    for r in read_jsonl(d / "prompts.jsonl"):
        f = d / f"{r['id']}.png"
        if r["member"] in done or not f.exists():
            continue
        raw = f.read_bytes()
        append_jsonl(a.root / "meta.jsonl", {
            "slug": g["slug"], "generator": g["name"], "member": r["member"], "scene": photos[r["member"]]["scene"], **SOURCE,
            "photo_sha256": photos[r["member"]]["sha256"], "prompt": r["prompt"], "caption_model": config()["captions"]["id"],
            "model_requested": g["id"], "model": f"{g['id']}@{g['revision']}", "provider": "local", "request": g["params"], "seed": r["seed"],
            "status": 200, "outcome": "image", "cost": 0.0, "date": now(), "path": str(f.relative_to(a.root)),
            "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "mime": "image/png", "size": list(Image.open(io.BytesIO(raw)).size)})


# ------------------------------------------------------------------ versions

def upright_srgb(im):
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if icc:
        try:
            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"),
                                           renderingIntent=ImageCms.Intent.PERCEPTUAL, outputMode="RGB")
        except ImageCms.PyCMSError:
            pass
    return im.convert("RGB")


def crop_box(size, target):
    """The largest centred box of the target's shape."""
    (w, h), (tw, th) = size, target
    bw, bh = (h * tw / th, h) if w * th > h * tw else (w, w * th / tw)
    return ((w - bw) / 2, (h - bh) / 2, (w + bw) / 2, (h + bh) / 2)


def fits(size, target):
    b = crop_box(size, target)
    return b[2] - b[0] > target[0] and b[3] - b[1] > target[1]


def one_resize(im, target):
    if not fits(im.size, target):
        raise ValueError(f"target {target} is not smaller than {im.size}")
    return im.resize(target, Image.Resampling.LANCZOS, box=crop_box(im.size, target))


def pair_plan(member, a, b):
    """Target sizes and quality shared by a photo (size a) and its twin (size b). None if the pair cannot be processed."""
    wide = a[0] >= a[1]

    def turn(t):
        return t if wide else (t[1], t[0])
    start = draw("clean-size", member, len(CLEAN))
    clean = next((turn(t) for t in CLEAN[start:] + CLEAN[:start] if fits(a, turn(t)) and fits(b, turn(t))), None)
    social = (SOCIAL_LONG, SOCIAL_LONG * 3 // 4)
    if not (fits(a, turn(social)) and fits(b, turn(social))):
        longest = min(max(x[2] - x[0], x[3] - x[1]) for x in (crop_box(a, turn((4, 3))), crop_box(b, turn((4, 3)))))
        n = int(longest * 0.95) // 4
        social = (4 * n, 3 * n)
    c = SHOT["content"] * SHOT["scale"]
    shot = (c, c * 3 // 4) if wide else (c, c * 4 // 3)
    if clean is None or not (fits(a, shot) and fits(b, shot)):
        return None
    lo, hi = SOCIAL_Q
    return {"clean": clean, "social": turn(social), "screenshot": shot, "social_q": lo + draw("social-q", member, hi - lo + 1)}


def save_jpeg(im, path, q):
    im.save(path, "JPEG", quality=q, subsampling=2, optimize=False, progressive=False)


NAMES = ["Alex", "Sam", "Jordan", "Riley", "Casey", "Morgan", "Jamie", "Taylor"]
LINES = ["Look at this.", "From today.", "What do you think?", "Saw this earlier.", "Sharing this one.", "No caption needed.", "Thoughts?", "One from the camera roll."]
TINTS = ["#5b7db1", "#8a6fb0", "#4f9a7c", "#b3785a", "#a35d74", "#6b8f3a", "#3f8fa6", "#9a8240"]


def feed_html(member, image_uri, shot):
    """Our own feed layout. Everything around the picture is drawn from the photo's id, so a pair shares it."""
    def pick(salt, items):
        return items[draw("feed-" + salt, member, len(items))]
    dark = draw("feed-dark", member, 2)
    bg, fg, dim, line = ("#101214", "#eceef0", "#8d949b", "#26292d") if dark else ("#ffffff", "#15181b", "#6c737a", "#e6e8ea")
    w, h = shot[0] / SHOT["scale"], shot[1] / SHOT["scale"]

    def post(tag, body):
        return (f'<div class=p><div class=r><div class=a style="background:{pick(tag + "c", TINTS)}"></div><div><b>{pick(tag + "n", NAMES)}</b>'
                f'<i>{1 + draw("feed-" + tag + "h", member, 23)} h</i></div></div><p>{pick(tag + "t", LINES)}</p>{body}'
                f'<div class=f><span>{draw("feed-" + tag + "l", member, 900)} likes</span><span>{draw("feed-" + tag + "r", member, 60)} replies</span></div></div>')
    return (f"<!doctype html><meta charset=utf-8><style>*{{margin:0;box-sizing:border-box}}html,body{{background:{bg};color:{fg};overflow:hidden;"
            f"font:15px/20px -apple-system,Helvetica,Arial,sans-serif}}.t{{height:52px;padding:16px 18px;font-weight:700;border-bottom:1px solid {line}}}"
            f".p{{padding:12px 18px;border-bottom:1px solid {line}}}.r{{display:flex;gap:10px;height:36px}}.a{{width:36px;height:36px;border-radius:18px}}"
            f"i{{display:block;font-style:normal;font-size:12px;line-height:14px;color:{dim}}}p{{height:20px;margin:8px 0}}img{{display:block;width:{w}px;height:{h}px}}"
            f".f{{display:flex;gap:18px;height:18px;margin-top:10px;font-size:13px;line-height:18px;color:{dim}}}</style><div class=t>Feed</div>"
            + post("a", f'<img src="{image_uri}">') + post("b", "") + post("c", ""))


def screenshot(chrome, im, member, shot, out, tmp):
    """One capture at device-pixel size: the picture is already at its final size, so the browser does not resample it."""
    stem = tmp / out.stem
    im.save(f"{stem}.src.png")
    Path(f"{stem}.html").write_text(feed_html(member, Path(f"{stem}.src.png").resolve().as_uri(), shot))
    w, h = SHOT["viewport"]
    subprocess.run([chrome, "--headless", "--hide-scrollbars", "--force-color-profile=srgb", f"--force-device-scale-factor={SHOT['scale']}",
                    f"--window-size={w},{h}", f"--user-data-dir={stem}.profile", f"--screenshot={stem}.png", Path(f"{stem}.html").resolve().as_uri()],
                   check=True, capture_output=True, timeout=60)
    cap = Image.open(f"{stem}.png").convert("RGB")
    if cap.size != (w * SHOT["scale"], h * SHOT["scale"]):
        raise ValueError(f"capture is {cap.size}")
    Image.fromarray(np.asarray(cap)).save(out, "PNG")


def cmd_versions(a):
    import shutil
    import tempfile
    got, photos = current(a.root)
    twins = {(r["slug"], r["member"]): r for r in read_jsonl(a.root / "meta.jsonl") if r["outcome"] == "image"}
    done = {(r["slug"], r["member"]) for r in read_jsonl(a.root / "versions.jsonl")}
    held = set(a.hold)  # generators whose labelled files must not be copied without their labels until the user decides
    if held - {g["slug"] for g in config()["generators"]}:
        sys.exit(f"unknown generator in --hold: {sorted(held)}")
    for v in VERSIONS:
        for c in ("real", "ai"):
            (a.root / "versions" / v / c).mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="tpb3-shot-", dir=a.root))

    def one(x):
        slug, m = x
        real = upright_srgb(Image.open(io.BytesIO(photo_bytes(a.root, m)[1])))
        ai = upright_srgb(Image.open(a.root / twins[x]["path"]))
        plan = pair_plan(m, real.size, ai.size)
        row = {"slug": slug, "member": m, "scene": photos[m]["scene"], "plan": plan, "real_size": real.size, "ai_size": ai.size, "files": {}}
        if plan:
            for c, im in (("real", real), ("ai", ai)):
                stem = hashlib.sha256(f"{slug}:{m}:{c}".encode()).hexdigest()[:16]
                for v in VERSIONS:
                    out = a.root / "versions" / v / c / f"{stem}.{'png' if v == 'screenshot' else 'jpg'}"
                    small = one_resize(im, plan[v])
                    if v == "screenshot":
                        screenshot(a.chrome, small, m, plan[v], out, tmp)
                    else:
                        save_jpeg(small, out, 90 if v == "clean" else plan["social_q"])
                    row["files"][f"{v}/{c}"] = {"path": str(out.relative_to(a.root)), "sha256": hashlib.sha256(out.read_bytes()).hexdigest()}
        append_jsonl(a.root / "versions.jsonl", row)
    try:
        todo = [(s, m) for s, ms in got.items() for m in ms if s not in held and (s, m) in twins and (s, m) not in done]
        with ThreadPoolExecutor(a.workers) as ex:
            list(ex.map(one, todo))
    finally:
        shutil.rmtree(tmp)  # made above by this run
    rows = read_jsonl(a.root / "versions.jsonl")
    print(f"versions: {sum(bool(r['plan']) for r in rows)} pairs made, {sum(not r['plan'] for r in rows)} could not be processed")


def cmd_recaption(a):
    c, k = config()["captions"], key()
    budget = Budget(a.root, k)
    out = a.root / "probe-captions.jsonl"
    have = {r["path"] for r in read_jsonl(out) if r.get("caption")}
    todo = [f["path"] for r in read_jsonl(a.root / "versions.jsonl") for v, f in r["files"].items() if v.startswith("clean/") and f["path"] not in have]

    def one(p):
        text, row = ask_caption(k, budget, c["id"], c["ceiling"], (a.root / p).read_bytes(), p)
        if row:
            append_jsonl(out, {"path": p, **row})
    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(one, todo))
    print(f"recaption: {len({r['path'] for r in read_jsonl(out) if r.get('caption')})} captions; spent {budget.spent:.3f}")


def thumbnail(im):
    im = im.convert("RGB")
    s = 64 / max(im.size)
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.Resampling.LANCZOS)


def cmd_embed(a):
    import torch
    from transformers import AutoImageProcessor, SiglipVisionModel
    name, rev = SIGLIP
    proc = AutoImageProcessor.from_pretrained(name, revision=rev)
    model = SiglipVisionModel.from_pretrained(name, revision=rev).eval().to(a.device)
    paths = [f["path"] for r in read_jsonl(a.root / "versions.jsonl") for f in r["files"].values()]
    vec = []
    with torch.inference_mode():
        for i in range(0, len(paths), 64):
            ims = [thumbnail(Image.open(a.root / p)) for p in paths[i:i + 64]]
            vec.append(model(**proc(images=ims, return_tensors="pt").to(a.device)).pooler_output.float().cpu().numpy())
    np.savez(a.root / "siglip.npz", paths=np.array(paths), x=np.concatenate(vec))


# ------------------------------------------------------------------ statistics

def fold_of(scene):
    return draw("pilot-fold", scene, FOLDS)


def auroc_ci(score, label, scene, draws=DRAWS, seed=SEED):
    """AUROC over pairs scored by the same fold's model, with a 95% interval from resampling scenes."""
    score, label = np.asarray(score, float), np.asarray(label)
    if not np.isfinite(score).all():
        raise ValueError("a score is not finite")
    names = sorted(set(scene))
    at = {n: i for i, n in enumerate(names)}
    idx = np.array([at[s] for s in scene])
    fold = np.array([fold_of(s) for s in scene])
    rng = np.random.default_rng(seed)
    w = np.vstack([np.ones(len(names)), rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=draws)]).astype(float)
    wins = pairs = 0
    for f in range(FOLDS):
        p, n = np.nonzero((fold == f) & (label == 1))[0], np.nonzero((fold == f) & (label == 0))[0]
        if not len(p) or not len(n):
            continue
        d = score[p][:, None] - score[n][None, :]
        m = (d > 0) + 0.5 * (d == 0)
        wp, wn = w[:, idx[p]], w[:, idx[n]]
        wins = wins + ((wp @ m) * wn).sum(1)
        pairs = pairs + wp.sum(1) * wn.sum(1)
    a = wins / pairs
    return float(a[0]), float(np.percentile(a[1:], 2.5)), float(np.percentile(a[1:], 97.5))


def ridge_logistic(x, y, lam):
    """L2 logistic regression by Newton steps, classes weighted equally, the intercept not penalised."""
    n, d = x.shape
    s = np.where(y == 1, 0.5 / max(1, (y == 1).sum()), 0.5 / max(1, (y == 0).sum()))
    z = np.hstack([np.ones((n, 1)), x])
    pen = np.r_[0.0, np.full(d, lam)]
    t = np.zeros(d + 1)

    def loss(t):
        m = z @ t
        return (s * (np.logaddexp(0, m) - y * m)).sum() + 0.5 * (pen * t * t).sum()
    cur = loss(t)
    for _ in range(50):
        p = 1 / (1 + np.exp(-np.clip(z @ t, -500, 500)))
        g = z.T @ (s * (p - y)) + pen * t
        hess = (z * (s * p * (1 - p))[:, None]).T @ z + np.diag(pen + 1e-10)
        step, k = np.linalg.solve(hess, g), 1.0
        while loss(t - k * step) > cur + 1e-12 and k > 1e-4:
            k /= 2
        t = t - k * step
        new = loss(t)
        if cur - new < 1e-9:
            break
        cur = new
    return t


LAMBDAS = (1e-4, 1e-3, 1e-2, 1e-1, 1.0)


def linear_probe(x, label, scene):
    """Out-of-fold scores. Folds hold whole scenes; the penalty is chosen inside each training part, also by scene."""
    x, y = np.asarray(x, float), np.asarray(label)
    fold = np.array([fold_of(s) for s in scene])
    out = np.zeros(len(y))

    def reduce(tr, te):
        mu, sd = x[tr].mean(0), x[tr].std(0) + 1e-6
        a, b = (x[tr] - mu) / sd, (x[te] - mu) / sd
        a, b = a / np.sqrt(x.shape[1]), b / np.sqrt(x.shape[1])
        _, sv, vt = np.linalg.svd(a, full_matrices=False)
        v = vt[sv > 1e-8 * sv[0]].T
        return a @ v, b @ v

    for f in range(FOLDS):
        te = fold == f
        if not te.any():
            continue
        inner = np.zeros((len(LAMBDAS), len(y)))
        for g in range(FOLDS):
            if g == f:
                continue
            tr, va = (fold != f) & (fold != g), fold == g
            a, b = reduce(tr, va)
            for i, lam in enumerate(LAMBDAS):
                t = ridge_logistic(a, y[tr], lam)
                inner[i, va] = t[0] + b @ t[1:]
        keep = ~te
        best = max(range(len(LAMBDAS)), key=lambda i: auroc_ci(inner[i, keep], y[keep], [s for s, q in zip(scene, keep) if q], draws=1)[0])
        a, b = reduce(keep, te)
        t = ridge_logistic(a, y[keep], LAMBDAS[best])
        out[te] = t[0] + b @ t[1:]
    return out


def tfidf(texts):
    """Word and word-pair TF-IDF, rows of unit length, terms in at least 3 texts. The labels are not used."""
    docs = []
    for t in texts:
        w = re.findall(r"[a-z]+", t.lower())
        docs.append(collections.Counter(w + [f"{p} {q}" for p, q in zip(w, w[1:])]))
    df = collections.Counter(k for d in docs for k in d)
    vocab = {k: i for i, k in enumerate(sorted(k for k, n in df.items() if n >= 3))}
    x = np.zeros((len(docs), len(vocab)))
    for i, d in enumerate(docs):
        for k, n in d.items():
            if k in vocab:
                x[i, vocab[k]] = (1 + np.log(n)) * (np.log(len(docs) / df[k]) + 1)
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)


def ks(a, b):
    a, b = np.sort(a), np.sort(b)
    at = np.concatenate([a, b])
    return float(np.abs(np.searchsorted(a, at, "right") / len(a) - np.searchsorted(b, at, "right") / len(b)).max())


def header_probe(rows, features, mp):
    """metadata-probe.py's model on the named columns, with whole scenes held out."""
    ex = [mp.Example(r["label"], "pilot", (r["label"], r["scene"]), r["path"], tuple(mp.bins_of(r["head"])[f] for f in features), i) for i, r in enumerate(rows)]
    fold, out = [fold_of(r["scene"]) for r in rows], [0.0] * len(rows)
    for f in range(FOLDS):
        tr = [e for e, k in zip(ex, fold) if k != f]
        if tr and f in fold:
            model = mp.Model(features).fit(tr)
            for i, k in enumerate(fold):
                if k == f:
                    out[i] = model.score(ex[i].bins)
    return auroc_ci(out, [r["label"] for r in rows], [r["scene"] for r in rows])


def cmd_gates(a):
    am, mp = load_script("audit-manifests"), load_script("metadata-probe")
    enc = [f for f in mp.FEATURE_SETS["encoding"] if f != "bytes_per_pixel"]
    pairs = [r for r in read_jsonl(a.root / "versions.jsonl") if r["plan"]]
    emb = np.load(a.root / "siglip.npz")
    vec = dict(zip(emb["paths"].tolist(), emb["x"]))
    words = {r["path"]: r["caption"] for r in read_jsonl(a.root / "probe-captions.jsonl") if r.get("caption")}
    res = {"pairs": len(pairs), "scenes": len({r["scene"] for r in pairs}), "versions": {}}

    def verdict(x, limit):
        return "pass" if x <= limit else "FAIL"
    for v in VERSIONS:
        rows = []
        for r in pairs:
            for c, lab in (("real", 0), ("ai", 1)):
                f = r["files"][f"{v}/{c}"]["path"]
                rows.append({"path": f, "label": lab, "scene": r["scene"], "slug": r["slug"], "head": am.inspect(a.root / f)})
        size = {lab: [(x["head"]["width"], x["head"]["height"]) for x in rows if x["label"] == lab] for lab in (0, 1)}
        lab, sc = [x["label"] for x in rows], [x["scene"] for x in rows]
        e, h = header_probe(rows, enc, mp), header_probe(rows, mp.FEATURE_SETS["header"], mp)
        score = linear_probe(np.stack([vec[x["path"]] for x in rows]), lab, sc)
        content = auroc_ci(score, lab, sc)
        kl = ks([max(s) for s in size[0]], [max(s) for s in size[1]])
        ka = ks([s[0] / s[1] for s in size[0]], [s[0] / s[1] for s in size[1]])
        per = {}
        for slug in sorted({x["slug"] for x in rows}):
            i = [k for k, x in enumerate(rows) if x["slug"] == slug]
            per[slug] = auroc_ci(score[i], [lab[k] for k in i], [sc[k] for k in i])
        res["versions"][v] = {
            "encoding": {"auroc": e, "gate": verdict(e[0], GATES["encoding"])}, "header": {"auroc": h},
            "ks_long_side": {"d": kl, "gate": verdict(kl, GATES["ks"])}, "ks_aspect": {"d": ka, "gate": verdict(ka, GATES["ks"])},
            "content": {"auroc": content, "gate": verdict(content[0], GATES["content"]), "by_generator": per}}
    rows = [(r["files"][f"clean/{c}"]["path"], lab, r["scene"]) for r in pairs for c, lab in (("real", 0), ("ai", 1))]
    whole = {r["files"]["clean/real"]["path"]: r["files"]["clean/ai"]["path"] for r in pairs}
    ok = {p for x, y in whole.items() if x in words and y in words for p in (x, y)}
    rows = [r for r in rows if r[0] in ok]
    if rows:
        lab, sc = [r[1] for r in rows], [r[2] for r in rows]
        t = auroc_ci(linear_probe(tfidf([words[r[0]] for r in rows]), lab, sc), lab, sc)
        s = res["versions"]["clean"]["content"]["auroc"]
        apart = t[1] > s[2] or s[1] > t[2]
        res["caption_text"] = {"files": len(rows), "auroc": t, "agrees_with_thumbnails": (t[0] <= GATES["content"]) == (s[0] <= GATES["content"]) and not apart}
    meta, spend = read_jsonl(a.root / "meta.jsonl"), read_jsonl(a.root / "spend.jsonl")
    res["generators"] = {}
    for g in config()["generators"]:
        m = [r for r in meta if r["slug"] == g["slug"]]
        n, no = sum(r["outcome"] == "image" for r in m), sum(r["outcome"] == "refusal" for r in m)
        cost = sum(r["cost"] for r in spend if r.get("slug") == g["slug"]) / n if n else None
        rate = no / (n + no) if n + no else None
        res["generators"][g["slug"]] = {
            "images": n, "refused": no, "refusal_rate": rate, "refusal_gate": None if rate is None else "pass" if rate < GATES["refusals"] else "FAIL",
            "cost_per_image": cost, "estimate": g["estimate"],
            "cost_gate": "n/a (local)" if g["route"] == "local" else None if cost is None else verdict(cost, GATES["cost_ratio"] * g["estimate"])}
    res["spent"] = sum(r["cost"] for r in spend)
    (a.root / "gates.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--workers", type=int, default=4)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("fetch", "list", "assign", "caption", "recaption", "gates"):
        sub.add_parser(name)
    p = sub.add_parser("generate")
    p.add_argument("--generator", required=True)
    p.add_argument("--count", type=int, choices=[4, PER_GENERATOR], required=True)
    for name in ("prompts", "adopt"):
        sub.add_parser(name).add_argument("--generator", required=True)
    p = sub.add_parser("versions")
    p.add_argument("--chrome", required=True, help="a Chromium or headless shell binary")
    p.add_argument("--hold", nargs="*", default=[], metavar="SLUG", help="generators to leave out for now")
    sub.add_parser("embed").add_argument("--device", default="cpu")
    a = ap.parse_args()
    globals()[f"cmd_{a.cmd}"](a)


if __name__ == "__main__":
    main()
