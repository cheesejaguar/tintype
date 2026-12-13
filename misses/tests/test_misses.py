"""No real user submissions or connections. All media is generated in memory."""
from copy import deepcopy
from io import BytesIO
from types import SimpleNamespace as NS
import hashlib
import hmac
import json
import secrets

import pytest
from PIL import Image
from google.cloud import vision

from app import BASE, PRIVATE, create_app, check_reviewer
from images import sanitize, Screening, replay
from policy import CONSENT, DAY, Refused, network_key, split
from store import Misses

ORIGIN = "https://cheesejaguar.github.io"
KEY = b"s"*32


class Memory:
    def __init__(self):
        self.docs = {}
        self.files = {}

    def get(self, path):
        return deepcopy(self.docs.get(path))

    def scan(self, name, *filters):
        for path, value in self.docs.items():
            if not path.startswith(name + "/"):
                continue
            if all(value.get(k) == v if op == "==" else value[k] <= v for k, op, v in filters):
                yield path.split("/")[1], deepcopy(value)

    def atomic(self, fn):
        docs = deepcopy(self.docs)
        def put(path, d):
            if d is None:
                docs.pop(path, None)
            else:
                docs[path] = d
        result = fn(self.get, put)
        self.docs = docs
        return result

    def put(self, bucket, key, data):
        assert (bucket, key) not in self.files
        self.files[bucket, key] = data

    def read(self, bucket, key):
        return self.files[bucket, key]

    def remove(self, bucket, key):
        self.files.pop((bucket, key), None)


def flag(**kwargs):
    return dict(dict(id=secrets.token_hex(16), platform="web", score=.24, verdict="real",
                     label="ai", model="0.6.0", generator="flux"), **kwargs)


def photo(**kwargs):
    return dict(flag(token=secrets.token_hex(32), us_adult=True, creator=True, permission=True,
                     consent_version=CONSENT), **kwargs)


def picture(fmt="JPEG", color="red", orientation=1):
    buf = BytesIO()
    exif = Image.Exif()
    exif[274] = orientation
    exif[270] = "forbidden"
    Image.new("RGB", (160, 128), color).save(buf, format=fmt, exif=exif)
    return buf.getvalue()


def send(client, fields, data=None):
    return client.post(BASE, data={"report": json.dumps(fields), "image": (
        BytesIO(picture() if data is None else data), "private-name.jpg")})


def checker(general=1, specialist="clear", escalate=None):
    def safe(**kwargs):
        return vision.AnnotateImageResponse(safe_search_annotation=vision.SafeSearchAnnotation(
            adult=general, medical=1, racy=2, violence=1))
    return Screening(NS(safe_search_detection=safe), lambda d: specialist, escalate)


@pytest.fixture
def env():
    mem = Memory()
    store = Misses(mem, mem, KEY)
    now = [1800000000]
    def client(role="public", **kw):
        return create_app(store, role=role, origin=ORIGIN, clock=lambda: now[0], **kw).test_client()
    return NS(db=mem, store=store, now=now, flags=client(), make=client,
              pilot=client(screening=checker(), rescore=lambda *args: .21),
              review=client("review", reviewer=lambda: None),
              export=client("export", export_key=KEY))


def test_no_pilot(env):
    assert env.flags.get(BASE+"/config").json["images_enabled"] is False
    assert send(env.flags, photo()).status_code == 503
    assert env.flags.post(BASE, json=photo()).status_code == 400
    assert not env.db.files and not env.db.docs
    assert env.flags.get("/").status_code == 404
    assert env.flags.get(PRIVATE+"/export").status_code == 404
    assert env.flags.post(BASE, json=flag(), headers={"Origin":"https://example.org"}).status_code == 403
    assert env.flags.options(BASE, headers={"Origin": ORIGIN}).headers["Access-Control-Allow-Origin"] == ORIGIN
    assert env.make(enabled=False).post(BASE, json=flag()).status_code == 503


def test_aggregates(env):
    report = flag()
    for _ in range(2):
        result = env.flags.post(BASE, json=report)
        assert result.status_code == 202 and result.json == {"id":report["id"], "received":True}
        assert "no-store" in result.headers["Cache-Control"]
    assert env.flags.post(BASE, json=flag(platform="ios", verdict="inconclusive", score=.4)).status_code == 202
    stats = env.store.stats()
    assert stats["days"][0]["reports"] == 2 and stats["days"][0]["inconclusive"] == 1
    assert stats["models"]["0.6.0"]["false_negatives"] == 1
    assert not env.db.files
    assert all(v not in str(env.db.docs) for v in [report["id"],"score","127.0.0.1","private-name"])
    assert not env.export.get(PRIVATE + "/export").json["rows"]


@pytest.mark.parametrize("bad", [dict(url="http://example.org"), dict(score=5), dict(model="x"),
                                  dict(views=True), dict(generator="custom"),dict(id=".."),
                                  dict(label="real"),dict(score=.6,platform="ios"),dict(score=float("nan"))])
def test_bad_feedback(env, bad):
    assert env.flags.post(BASE, json=flag(**bad)).status_code == 400
    assert not env.db.docs


def test_limits(env):
    assert network_key(KEY,0,"::ffff:192.0.2.10") == network_key(KEY,0,"192.0.2.11")
    assert network_key(KEY,0,"::1") != network_key(KEY,DAY,"::1")
    for i in range(31):
        resp = env.flags.post(BASE, json=flag(), headers={"X-Forwarded-For": f"10.0.{i}.1, 192.0.2.1"})
        assert resp.status_code == (202 if i < 30 else 429)
    for i in range(4):
        assert send(env.pilot,photo()).status_code == (202 if i < 3 else 429)
    today = next(k for k in env.db.docs if k.startswith("usage/"))
    env.db.docs[today]["images"] = 100
    env.db.docs = {k:v for k,v in env.db.docs.items() if not k.startswith("networks/")}
    assert send(env.pilot, photo()).status_code == 429
    env.now[0] += DAY
    env.db.docs["limits/queue"]["pending"] = 500
    assert send(env.pilot, photo()).status_code == 429
    assert not env.pilot.get(BASE + "/config").json["images_enabled"]


@pytest.mark.parametrize("bad", [dict(creator=False),dict(permission=1),dict(us_adult=False),
                                  dict(consent_version="old"),dict(score=.45),dict(label="edited")])
def test_consent(env, bad):
    assert send(env.pilot,photo(**bad)).status_code == 400
    assert not env.db.docs


@pytest.mark.parametrize("fmt", ["JPEG","PNG","WEBP"])
def test_clean(fmt):
    raw=picture(fmt,orientation=6)
    data, meta=sanitize(raw)
    assert "forbidden" not in str(data)
    assert (meta["width"],meta["height"]) == (128,160)
    assert not Image.open(BytesIO(data)).getexif()
    assert meta["sha256"] == hashlib.sha256(data).hexdigest()
    if fmt == "JPEG":
        # A lossless 90° DCT rotation transposes each quantization matrix.
        quant = Image.open(BytesIO(raw)).quantization
        assert Image.open(BytesIO(data)).quantization == {
            k: [tab[(i%8)*8+i//8] for i in range(64)] for k,tab in quant.items()}
        plain = picture(fmt)
        assert Image.open(BytesIO(sanitize(plain)[0])).quantization == quant


def test_malformed(env, monkeypatch):
    for raw in [b"garbage",picture()[:70],picture("GIF")]:
        assert send(env.pilot,photo(),raw).status_code == 400
    assert not env.db.files
    assert env.flags.post(BASE,data=b"x"*3000,content_type="application/json").status_code == 413
    monkeypatch.setattr("images.MAX_PIXELS",10)
    with pytest.raises(Refused):
        sanitize(picture())


def test_safe_failure(env):
    routed = []
    for general, partner, expected in [(1, None,503),(0,"clear",503),(4,"clear",202),
                                        (1,"escalate",202),(1,"reject",202)]:
        env.now[0] += DAY
        client=env.make(screening=checker(general, partner, lambda _: routed.append(1)),
                        rescore=lambda *a: pytest.fail("replay before clearance"))
        assert send(client,photo()).status_code == expected
        assert not env.db.files and not list(env.db.scan("items"))
    assert routed == [1]
    failure = env.make(screening=NS(screen=lambda _: 1/0),rescore=lambda *a:None)
    assert send(failure,photo()).status_code == 503
    assert env.store.stats()["pending"] == 0


def test_changed_verdict(env):
    client=env.make(screening=checker(),rescore=lambda *a:.89)
    assert send(client,photo()).status_code == 202
    assert not env.db.files and env.store.stats()["pending"] == 0


def decision(env, report, action, **kw):
    return env.review.post("/decision/"+report["id"],json=dict(action=action, **kw),
                           headers={"Origin":ORIGIN,"X-Tintype-Review":"1"})


def test_approve_withdraw(env):
    report=photo()
    ident=report["id"]
    assert send(env.pilot,report).status_code == 202
    assert send(env.pilot,report).status_code == 202
    assert report["token"] not in str(env.db.docs)
    assert env.store.stats()["pending"] == 1
    assert env.export.get(PRIVATE+"/image/"+ident).status_code == 404
    assert b"AI-generated image" in env.review.get("/").data
    assert env.review.get("/photo/"+ident).status_code == 200
    assert env.review.post("/decision/"+ident,json={}).status_code == 403
    assert decision(env, report,"approve").status_code == 400
    assert decision(env, report,"approve",checked=True,evidence="verified-generator").status_code == 204
    assert env.review.get("/photo/"+ident).status_code == 404
    r=env.export.get(PRIVATE+"/export")
    assert r.headers["X-Misses-Signature"] == hmac.digest(KEY,r.data,"sha256").hex()
    row,=r.json["rows"]
    assert row["split"] == split(row["group"]) and row["label"] == 1
    data=env.export.get(PRIVATE+"/image/"+ident).data
    assert hashlib.sha256(data).hexdigest() == row["sha256"]
    path=BASE+"/"+ident+"/delete"
    assert env.pilot.post(path,json={"token":"a"*64}).status_code == 204 and env.db.files
    for _ in range(2):
        assert env.pilot.post(path,json={"token":report["token"]}).status_code == 204
    assert not env.db.files and not env.store.rows(env.now[0])
    assert not list(env.db.scan("bands"))


def test_cancel_duplicate_reject(env):
    r=photo()
    env.pilot.post(BASE+"/"+r["id"]+"/delete",json={"token":r["token"]})
    assert send(env.pilot,r).status_code == 409
    first=photo()
    send(env.pilot,first)
    send(env.pilot,photo())
    send(env.pilot,photo(),picture(color="green"))
    rows=list(env.db.scan("items"))
    assert len(rows)==2 and rows[0][1]["group"] == rows[1][1]["group"]
    assert rows[1][1]["related"] == 1
    assert decision(env, first,"reject").status_code == 204
    assert env.store.stats()["pending"]==1


@pytest.mark.parametrize("approved", [True,False])
def test_expiration(env,approved):
    r=photo()
    send(env.pilot,r)
    if approved:
        assert decision(env,r,"approve",checked=True,evidence="verified-source").status_code == 204
    env.now[0] += DAY * (730 if approved else 30)
    assert not env.store.rows(env.now[0])
    assert b"Nothing to review" in env.review.get("/").data
    env.store.sweep(env.now[0])
    assert not env.db.files and env.store.stats()["pending"]==0


def test_private_role(env,monkeypatch):
    c=env.make("review",reviewer=lambda:check_reviewer("aud","owner"))
    assert c.get("/").status_code==403
    monkeypatch.setattr("app.id_token.verify_token",lambda *a,**kw:
        {"email":"wrong","iss":"https://cloud.google.com/iap","sub":"other"})
    assert c.get("/",headers={"X-Goog-IAP-JWT-Assertion":"forged"}).status_code==403
    assert env.export.get("/").status_code==404
    assert env.flags.get("/photo/"+"a"*32).status_code==404


def test_replay(monkeypatch):
    host="https://private.run.app"
    monkeypatch.setattr("images.requests.get",lambda *a,**kw:NS(status_code=200,json=lambda:{"version":"0.6.0"}))
    def detect(url, **kw):
        assert kw["params"] == {"mode":"standard"} and "data" not in kw
        assert kw["headers"] == {"X-Serverless-Authorization":"Bearer iam", "Authorization":"Bearer key"}
        return NS(status_code=200,json=lambda:
            dict(score=.8,kind="image",verdict="ai-generated",profile="default"))
    monkeypatch.setattr("images.requests.post", detect)
    assert replay(host,"key","0.6.0",b"benign","jpg",identity="iam")==.8
    for endpoint,model in [(host,"0.7.0"),("https://example.org","0.6.0")]:
        with pytest.raises(Refused):
            replay(endpoint,"key",model,b"benign","jpg",identity="iam")


def test_private_reject_does_not_need_public_secret(env):
    r = photo()
    assert send(env.pilot, r).status_code == 202
    env.store.key = None
    assert decision(env, r, "reject").status_code == 204
    assert not env.db.files and env.store.stats()["pending"] == 0


def test_object_deletion_recovery(env, monkeypatch):
    r = photo()
    assert send(env.pilot, r).status_code == 202
    remove = env.db.remove
    def offline(*args):
        raise TimeoutError()
    monkeypatch.setattr(env.db, "remove", offline)
    assert decision(env, r, "approve", checked=True, evidence="verified-generator").status_code == 503
    assert len(env.db.files) == 2
    monkeypatch.setattr(env.db, "remove", remove)
    sweeper = Misses(env.db, env.db, None)
    sweeper.sweep(env.now[0])
    assert list(env.db.files) == [("approved", r["id"])]
    monkeypatch.setattr(env.db, "remove", offline)
    assert env.flags.post(BASE+"/"+r["id"]+"/delete", json={"token":r["token"]}).status_code == 503
    assert not env.store.rows(env.now[0])
    assert env.export.get(PRIVATE+"/image/"+r["id"]).status_code == 404
    monkeypatch.setattr(env.db, "remove", remove)
    sweeper.sweep(env.now[0])
    assert not env.db.files and not list(env.db.scan("items"))


def test_production_image_flag_is_insufficient(monkeypatch):
    from app import google_app
    monkeypatch.setenv("ROLE", "public")
    monkeypatch.setenv("SITE_ORIGIN", ORIGIN)
    monkeypatch.setenv("FEEDBACK_ENABLED", "true")
    monkeypatch.setenv("IMAGES_ENABLED", "true")
    with pytest.raises(RuntimeError, match="Specialist"):
        google_app()
