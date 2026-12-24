#!/usr/bin/env python3
"""Tests for pilot_tpb_v3.py on generated images. No dataset file, network or detector.

  python scripts/benchmark/test_pilot_tpb_v3.py            (needs Pillow and numpy)
  CHROME=/path/to/headless-shell python scripts/benchmark/test_pilot_tpb_v3.py
"""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pilot_tpb_v3 as P  # noqa: E402


def picture(seed, size=(1600, 1200)):
    rng = np.random.default_rng(seed)
    small = Image.fromarray(rng.integers(0, 256, (12, 16, 3), dtype=np.uint8))
    return small.resize(size, Image.Resampling.BICUBIC)


def photo(member, phone="p1", time=None, phash=0, scene=None):
    return {"member": member, "phone": phone, "time": time, "phash": f"{phash:016x}", "scene": scene or member, "sha256": "0"}


class Scenes(unittest.TestCase):
    def test_runs_and_near_duplicates(self):
        far = [0, 0xFFFF, 0xFFFF0000, 0xFFFF00000000, 0xFFFF000000000000]
        ps = [photo("a", time=0, phash=far[0]), photo("b", time=8, phash=far[1]), photo("c", time=60, phash=far[2]),
              photo("d", "p2", time=0, phash=far[3]), photo("e", "p2", time=500, phash=far[2] ^ 0b111111)]
        self.assertEqual(P.scenes(ps), {"a": "a", "b": "a", "c": "c", "d": "d", "e": "c"})

    def test_seven_bits_is_not_a_near_duplicate(self):
        ps = [photo("a", "p1", phash=0), photo("b", "p2", phash=0b1111111)]
        self.assertEqual(P.scenes(ps), {"a": "a", "b": "b"})

    def test_a_long_burst_is_cut(self):
        rng = np.random.default_rng(1)
        ps = [photo(f"{i:03d}", time=i * 5, phash=int(rng.integers(0, 2**63))) for i in range(100)]
        self.assertGreaterEqual(len(set(P.scenes(ps).values())), 4)


class Picking(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(2)
        self.photos = [photo(f"s{s:03d}/{i}", phash=int(rng.integers(0, 2**63)), scene=f"s{s:03d}") for s in range(150) for i in range(6)]
        self.order = P.picking_order(self.photos)
        self.slugs = list("ABCDEF")

    def test_scenes_are_spread_evenly(self):
        self.assertEqual(len(self.order), 900)
        for r in range(4):
            self.assertEqual(len({p["scene"] for p in self.order[r * 150:(r + 1) * 150]}), 150)

    def test_no_scene_repeats_inside_a_generator(self):
        got = P.assign(self.order, self.slugs)
        self.assertEqual({len(v) for v in got.values()}, {100})
        self.assertEqual(len({m for v in got.values() for m in v}), 600)
        for v in got.values():
            self.assertEqual(len({m.split("/")[0] for m in v}), 100)

    def test_replacement_avoids_used_photos_and_scenes(self):
        got = P.assign(self.order, self.slugs)
        used = {m for v in got.values() for m in v}
        new = P.replacement(self.order, used, {m.split("/")[0] for m in got["A"]})
        self.assertNotIn(new["member"], used)
        self.assertNotIn(new["scene"], {m.split("/")[0] for m in got["A"]})

    def test_near_duplicates_wait(self):
        ps = [photo("x1", phash=0, scene="x"), photo("x2", phash=1, scene="x"), photo("y1", phash=2**40 - 1, scene="y"), photo("y2", phash=2**62 - 1, scene="y")]
        self.assertIn(P.picking_order(ps)[-1]["member"], ("x1", "x2"))


class Processing(unittest.TestCase):
    def test_both_classes_get_one_plan(self):
        for size in ((1152, 864), (1184, 864), (1536, 1024), (1152, 896), (1024, 1024)):
            for m in map(str, range(40)):
                plan = P.pair_plan(m, (4032, 3024), size)
                for v in P.VERSIONS:
                    self.assertTrue(P.fits((4032, 3024), plan[v]) and P.fits(size, plan[v]))
                self.assertLessEqual(max(plan["social"]), 1080)
                self.assertTrue(61 <= plan["social_q"] <= 92)
        self.assertEqual(P.pair_plan("m", (3024, 4032), (864, 1152))["screenshot"], (756, 1008))
        self.assertIsNone(P.pair_plan("m", (4032, 3024), (700, 700)))

    def test_never_enlarges(self):
        with self.assertRaises(ValueError):
            P.one_resize(picture(0, (800, 600)), (800, 600))

    def test_files_carry_no_metadata_and_match(self):
        am = P.load_script("audit-manifests")
        with tempfile.TemporaryDirectory() as d:
            heads = []
            for i, size in enumerate(((4032, 3024), (1152, 864))):
                src = io.BytesIO()
                picture(i, size).save(src, "JPEG" if i == 0 else "PNG", **({"exif": b"Exif\0\0MM\0*\0\0\0\x08\0\0"} if i == 0 else {}))
                P.save_jpeg(P.one_resize(P.upright_srgb(Image.open(src)), (896, 672)), Path(d) / f"{i}.jpg", 90)
                h = am.inspect(Path(d) / f"{i}.jpg")
                self.assertEqual((h["width"], h["height"], str(h["jpeg_q"])), (896, 672, "90"))
                heads.append({k: v for k, v in h.items() if k != "bytes"})
            self.assertEqual(heads[0], heads[1])

    @unittest.skipUnless(os.environ.get("CHROME"), "set CHROME to test captures")
    def test_the_browser_does_not_resample(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            for k, shot in enumerate(((756, 567), (756, 1008))):
                im = Image.fromarray(np.random.default_rng(k).integers(0, 256, (shot[1], shot[0], 3), dtype=np.uint8))
                P.screenshot(os.environ["CHROME"], im, f"m{k}", shot, d / f"{k}.png", d)
                cap = np.asarray(Image.open(d / f"{k}.png"))
                self.assertEqual(cap.shape, (1792, 828, 3))
                want, hits = np.asarray(im), 0
                for y in range(cap.shape[0] - shot[1] + 1):
                    if (cap[y, 36:36 + shot[0]] == want[0]).all():
                        hits += (cap[y:y + shot[1], 36:36 + shot[0]] == want).all()
                self.assertEqual(hits, 1)


class Money(unittest.TestCase):
    def budget(self, d, left):
        with mock.patch.object(P, "http", return_value=(200, {"data": {"limit_remaining": left}})):
            return P.Budget(Path(d), "k")

    def test_never_passes_the_cap_or_the_key(self):
        with tempfile.TemporaryDirectory() as d:
            b = self.budget(d, 100)
            self.assertEqual(b.limit, 40)
            n = 0
            while b.reserve(0.12):
                n += 1
            self.assertLessEqual(n * 0.12, 40)
        with tempfile.TemporaryDirectory() as d:
            self.assertAlmostEqual(self.budget(d, 31.29).limit, 30.79)

    def test_unreported_cost_is_charged_at_the_ceiling(self):
        with tempfile.TemporaryDirectory() as d:
            b = self.budget(d, 100)
            b.reserve(0.12)
            b.settle(0.12, None)
            self.assertAlmostEqual(self.budget(d, 100).spent, 0.12)
            b.reserve(0.12)
            b.settle(0.12, None, 0)
            b.reserve(0.12)
            b.settle(0.12, None, 429)
            self.assertAlmostEqual(self.budget(d, 100).spent, 0.24)
            self.assertAlmostEqual(b.held, 0)

    def test_refusals_are_not_errors(self):
        self.assertEqual(P.outcome(200, {}, b"x"), "image")
        self.assertEqual(P.outcome(200, {"choices": [{"message": {"content": "I can't"}}]}, None), "refusal")
        self.assertEqual(P.outcome(400, {"error": {"message": "Rejected by the safety system"}}, None), "refusal")
        self.assertEqual(P.outcome(403, {"error": {"message": "blocked", "metadata": {"limit_source": "openrouter_key_limit"}}}, None), "error")
        for status, text in ((400, "unknown parameter: size"), (402, "credits"), (404, "no endpoints"), (500, "oops")):
            self.assertEqual(P.outcome(status, {"error": text}, None), "error")


class Settings(unittest.TestCase):
    def test_registered_requests(self):
        gs = {g["slug"]: g for g in P.config()["generators"]}
        self.assertEqual({s: g["route"] for s, g in gs.items() if g["route"] != "openrouter"}, {"sdxl-1.0-base": "local"})
        self.assertEqual(len(gs), 6)
        for g in gs.values():
            if g["route"] == "openrouter":
                path, body = P.request_body(g, "a street", P.nearest(g["ratios"], 3024, 4032))
                self.assertEqual((path, body["n"]), ("images", 1))
                self.assertEqual(body.get("size", body.get("aspect_ratio")), "864x1152" if "sizes" in g else "3:4")
                self.assertFalse("size" in body and "aspect_ratio" in body)
                self.assertGreater(g["ceiling"], g["estimate"])
        self.assertEqual(P.embedded_labels(b"..jumb..trainedAlgorithmicMedia"), ["c2pa", "iptc-ai"])
        raw, mime = P.image_of({"data": [{"b64_json": "YWJj", "media_type": "image/jpeg"}]})
        self.assertEqual((raw, mime), (b"abc", "image/jpeg"))


class Statistics(unittest.TestCase):
    def setUp(self):
        self.scene = [f"s{i // 2}" for i in range(600)] * 2
        self.label = [0] * 600 + [1] * 600
        self.rng = np.random.default_rng(3)

    def test_probe_finds_nothing_in_noise(self):
        x = self.rng.normal(size=(1200, 64))
        a, lo, hi = P.auroc_ci(P.linear_probe(x, self.label, self.scene), self.label, self.scene)
        self.assertLess(a, 0.60)
        self.assertTrue(lo < a < hi and hi - lo < 0.10)

    def test_probe_finds_a_planted_signal(self):
        x = self.rng.normal(size=(1200, 64))
        x[600:, 5] += 1.5
        a, lo, _ = P.auroc_ci(P.linear_probe(x, self.label, self.scene), self.label, self.scene)
        self.assertGreater(lo, 0.75)

    def test_ks(self):
        self.assertEqual(P.ks([1, 2, 3], [1, 2, 3]), 0)
        self.assertEqual(P.ks([1, 2], [3, 4]), 1)

    def test_encoding_probe(self):
        mp = P.load_script("metadata-probe")
        enc = [f for f in mp.FEATURE_SETS["encoding"] if f != "bytes_per_pixel"]

        def rows(ai_q):
            q = {s: str(61 + P.draw("social-q", s, 32)) for s in set(self.scene)}
            return [{"path": str(i), "label": y, "scene": s, "head": {"format": "jpeg", "jpeg_q": ai_q if y and ai_q else q[s], "jpeg_std": "1",
                     "subsampling": "4:2:0", "width": 1080, "height": 810, "bytes": 1}} for i, (y, s) in enumerate(zip(self.label, self.scene))]
        self.assertLessEqual(P.header_probe(rows(None), enc, mp)[0], P.GATES["encoding"])
        self.assertGreater(P.header_probe(rows("95"), enc, mp)[0], 0.95)

    def test_caption_probe(self):
        w = "harbour street window garden bicycle river lamp bench tree sky wall path".split()
        text = [" ".join(self.rng.choice(w, 30)) for _ in range(1200)]
        self.assertLess(P.auroc_ci(P.linear_probe(P.tfidf(text), self.label, self.scene), self.label, self.scene, draws=50)[0], 0.60)
        text[600:] = [t + " flawless glowing" for t in text[600:]]
        self.assertGreater(P.auroc_ci(P.linear_probe(P.tfidf(text), self.label, self.scene), self.label, self.scene, draws=50)[0], 0.95)


class WholeRun(unittest.TestCase):
    """Every stage on a made-up archive and a made-up service, with 4 images per generator."""

    CONFIG = {"captions": {"id": "cap", "ceiling": 0.01}, "generators": [
        {"slug": "paid", "name": "Paid", "id": "x/paid", "route": "openrouter",
         "ratios": ["4:3", "3:4"], "seeded": True, "params": {}, "estimate": 0.04, "ceiling": 0.10},
        {"slug": "later", "name": "Later", "id": "x/later", "route": "waiting", "params": {}, "estimate": 0.009},
        {"slug": "local", "name": "Local", "id": "x/local", "revision": "r", "route": "local", "size": [1152, 896], "params": {"steps": 1}, "estimate": 0}]}

    def service(self, path, k, body=None, timeout=0):
        if path == "key":
            return 200, {"data": {"limit_remaining": 30}}
        self.calls += 1
        part = body.get("prompt")
        if part is None:
            self.captions += 1
            return 200, {"model": "cap", "choices": [{"message": {"content": f" A quiet street, view {self.captions}. "}}], "usage": {"cost": 0.0005}}
        self.assertEqual(part, part.strip())
        self.prompts.append(part)
        n = len(self.prompts)
        if n == 1:
            return 0, {"error": "timed out"}
        if n == 3:
            return 400, {"error": {"message": "Rejected by the safety system"}, "usage": {"cost": 0.001}}
        w, h = (1184, 864) if body["aspect_ratio"] == "4:3" else (864, 1184)
        b = io.BytesIO()
        picture(1000 + n, (w, h)).save(b, "PNG")
        return 200, {"data": [{"b64_json": P.base64.b64encode(b.getvalue()).decode()}], "usage": {"cost": 0.04}}

    def test_every_stage(self):
        self.calls = self.captions = 0
        self.prompts = []
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "config.json").write_text(json.dumps(self.CONFIG))
            (d / "src").mkdir()
            with P.zipfile.ZipFile(d / "src/iPhone12.zip", "w") as z:
                for i in range(18):
                    b = io.BytesIO()
                    ex = Image.Exif()
                    ex.get_ifd(0x8769)[0x9003] = f"2021:05:01 10:{i:02d}:00"
                    picture(i, (1600, 1200) if i % 3 else (1200, 1600)).save(b, "JPEG", quality=95, exif=ex)
                    z.writestr(f"iPhone12/iPhone12_1/natural/wide/IMG_{i:04d}.JPG", b.getvalue())
                z.writestr("iPhone12/iPhone12_1/natural/wide/._IMG_0001.JPG", b"x")
                z.writestr("iPhone12/iPhone12_1/natural/wide/IMG_9999.JPG", b"not a picture")
                z.writestr("iPhone12/iPhone12_1/blank/wide/IMG_0500.JPG", b.getvalue())

            def run(cmd, **kw):
                P_args = type("A", (), {"root": d, "workers": 1, **kw})
                try:
                    getattr(P, f"cmd_{cmd}")(P_args)
                except SystemExit as e:
                    return e.code
            with mock.patch.object(P, "CONFIG", d / "config.json"), mock.patch.object(P, "PER_GENERATOR", 4), mock.patch.object(P, "http", self.service), \
                    mock.patch.object(P, "key", lambda: "k"), mock.patch.object(P.time, "sleep"), mock.patch("builtins.print"):
                run("list")
                info = json.loads((d / "list.json").read_text())
                self.assertEqual((info["natural"], info["decoded"], len(info["undecodable"]), info["without_time"]), (19, 18, 1, 0))
                run("assign")
                self.assertIn("exists", run("assign"))
                run("caption")
                self.assertEqual(self.captions, 8)
                self.assertIn("run caption", run("generate", generator="paid", count=4))   # one refusal, replacement not captioned yet
                run("caption")
                self.assertEqual(self.captions, 9)
                self.assertEqual(run("generate", generator="paid", count=4), 0)
                before = self.calls
                self.assertEqual(run("generate", generator="paid", count=4), 0)            # nothing left to do
                self.assertEqual(self.calls, before)
                meta = P.read_jsonl(d / "meta.jsonl")
                self.assertEqual([r["outcome"] for r in meta].count("image"), 4)
                self.assertEqual([r["outcome"] for r in meta].count("refusal"), 1)
                self.assertTrue(all(r["prompt"] in self.prompts for r in meta))
                self.assertEqual(len({r["seed"] for r in meta}), len(meta))
                self.assertTrue(all(0 <= r["seed"] < 2**31 for r in meta))
                run("prompts", generator="local")
                for r in P.read_jsonl(d / "gen/local/prompts.jsonl"):
                    self.assertTrue(0 <= r["seed"] < 2**32)
                    picture(r["seed"] % 999, (r["width"], r["height"])).save(d / f"gen/local/{r['id']}.png")
                run("adopt", generator="local")
                run("adopt", generator="local")
                shot = P.screenshot if os.environ.get("CHROME") else lambda c, im, m, s, out, tmp: im.save(out, "PNG")
                with mock.patch.object(P, "screenshot", shot):
                    chrome = os.environ.get("CHROME")
                    self.assertIn("unknown", run("versions", chrome=chrome, hold=["nobody"]))
                    run("versions", chrome=chrome, hold=["paid"])          # a held generator gets no copies
                    self.assertEqual({r["slug"] for r in P.read_jsonl(d / "versions.jsonl")}, {"local"})
                    self.assertEqual(len(list((d / "versions/clean/ai").iterdir())), 4)
                    run("versions", chrome=chrome, hold=[])                # and gets them once released
                    run("versions", chrome=chrome, hold=[])
                rows = P.read_jsonl(d / "versions.jsonl")
                self.assertEqual((len(rows), sum(len(r["files"]) for r in rows)), (8, 48))
                self.assertEqual([p for p in d.iterdir() if p.name.startswith("tpb3-shot-")], [])
                run("recaption")
                paths = [f["path"] for r in rows for f in r["files"].values()]
                np.savez(d / "siglip.npz", paths=np.array(paths), x=np.random.default_rng(0).normal(size=(len(paths), 16)))
                run("gates")
                res = json.loads((d / "gates.json").read_text())
            for v in P.VERSIONS:
                self.assertEqual((res["versions"][v]["ks_long_side"]["d"], res["versions"][v]["ks_aspect"]["d"]), (0, 0))
            g = res["generators"]["paid"]
            self.assertEqual((g["images"], g["refused"], g["refusal_rate"], g["refusal_gate"]), (4, 1, 0.2, "FAIL"))
            self.assertAlmostEqual(g["cost_per_image"], (0.10 + 4 * 0.04 + 0.001) / 4)     # the dropped request counts at its ceiling
            self.assertEqual(res["generators"]["local"]["images"], 4)
            real = {r["files"]["clean/real"]["sha256"] for r in rows}
            self.assertEqual(len(real), 8)


if __name__ == "__main__":
    unittest.main()
