"""Send the same requests to the Python service and to this one. Nothing leaves the Mac.

Every reply must match in status, headers and bytes, and every stored document
must match too. See ../README.md for how to run it.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
import http.client
import json
import os
from pathlib import Path
import random
import secrets
import socket
import subprocess
import sys
import threading
import time

import pytest

HERE = Path(__file__).parent
ORIGIN = "https://cheesejaguar.github.io"
KEY = b"s" * 32
DAY = 86400
START = 1_800_000_000
BASE = "/v1/misses"
COMPARISONS = BASE + "/comparisons"
STATS = "/internal/misses/stats"
HEADERS = ("content-type", "cache-control", "referrer-policy", "x-content-type-options", "x-frame-options",
           "content-security-policy", "access-control-allow-origin", "access-control-allow-methods",
           "access-control-allow-headers", "access-control-expose-headers", "vary", "retry-after",
           "x-misses-signature", "location")
JSON = [("Content-Type", "application/json")]


CHUNKED = [*JSON, ("Transfer-Encoding", "chunked")]


def chunked(body):
    return b"%x\r\n%s\r\n0\r\n\r\n" % (len(body), body)


class Server:
    def __init__(self, command, env=None):
        with_ports = [socket.create_server(("127.0.0.1", 0)) for _ in range(4)]
        self.ports = [s.getsockname()[1] for s in with_ports]
        for s in with_ports:
            s.close()
        ports = list(map(str, self.ports))
        command = command(ports)
        self.log = open(os.environ.get("CONTRACT_LOG", os.devnull), "ab")
        self.process = subprocess.Popen(command, cwd=HERE, stderr=self.log, stdout=self.log, env=dict(
            os.environ, PORTS=" ".join(ports), PYTHONDONTWRITEBYTECODE="1", **(env or {})))
        self.role = dict(zip(("public", "paused", "export", "control"), self.ports))
        self.kept = threading.local()
        for _ in range(200):
            try:
                for port in self.ports:
                    socket.create_connection(("127.0.0.1", port)).close()
                return
            except OSError:
                time.sleep(.05)
        raise RuntimeError("the server did not start")

    def raw(self, method, path, headers=(), body=b"", role="public"):
        """One request, over a kept connection so that thousands fit in the Mac's ports."""
        kept = self.kept.__dict__
        while True:
            fresh = role not in kept
            connection = kept.setdefault(role, http.client.HTTPConnection("127.0.0.1", self.role[role], timeout=40))
            try:
                return self.exchange(connection, method, path, headers, body)
            except (http.client.RemoteDisconnected, ConnectionError):
                connection.close()
                del kept[role]
                if fresh:
                    raise  # Not merely an idle connection that timed out.

    @staticmethod
    def exchange(connection, method, path, headers, body):
        connection.putrequest(method, path, skip_accept_encoding=True)
        for name, value in headers:
            connection.putheader(name, value)
        if not any(name in ("Content-Length", "Transfer-Encoding") for name, _ in headers):
            connection.putheader("Content-Length", str(len(body)))
        connection.endheaders()
        unread = False
        try:
            connection.send(body)
        except (BrokenPipeError, ConnectionResetError):
            unread = True  # It answered without reading the whole body.
        reply = connection.getresponse()
        data = reply.read()
        if unread:
            connection.close()
        return reply.status, {k: reply.getheader(k) for k in HEADERS}, data

    def control(self, path, value=None):
        body = b"" if value is None else json.dumps(value).encode()
        return self.raw("POST" if body else "GET", path, body=body, role="control")[2]

    def state(self):
        return json.loads(self.control("/state"))

    def stop(self):
        self.process.terminate()
        self.process.wait()


def gunicorn(ports):
    binds = [arg for port in ports for arg in ("--bind", "127.0.0.1:" + port)]
    return [sys.executable, "-m", "gunicorn", *binds, "--workers", "1", "--threads", "4", "reference:app"]


def rust(ports):
    return [str(HERE.parent / "target/release/examples/contract"), *ports]


@pytest.fixture(scope="session")
def servers():
    pair = Server(gunicorn), Server(rust)
    yield pair
    for server in pair:
        server.stop()


class Pair:
    def __init__(self, servers):
        self.python, self.rust = servers
        self.seed({})
        self.clock(START)

    def both(self, act):
        return act(self.python), act(self.rust)

    def clock(self, now):
        self.both(lambda s: s.control("/clock", now))

    def seed(self, documents):
        self.both(lambda s: s.control("/state", documents))

    def send(self, method, path, headers=(), body=b"", role="public"):
        """Send to both, insist they agree, and return the shared answer."""
        python, rust = self.both(lambda s: s.raw(method, path, headers, body, role))
        if python[0] == 204:  # Flask types an empty reply. There is nothing to read.
            python[1]["content-type"] = None
        assert python == rust, (method, path, headers, body[:300])
        return python

    def post(self, path, report, headers=(), role="public"):
        body = report if isinstance(report, bytes) else json.dumps(report).encode()
        return self.send("POST", path, [*JSON, *headers], body, role)

    def same_state(self):
        python, rust = self.both(Server.state)
        assert python == rust
        return python


@pytest.fixture
def pair(servers):
    pair = Pair(servers)
    yield pair
    pair.same_state()


def flag(**changes):
    return dict(dict(id=secrets.token_hex(16), platform="web", score=.24, verdict="real", label="ai",
                     model="0.6.0", generator="flux"), **changes)


def flip(**changes):
    return dict(dict(id=secrets.token_hex(16), platform="ios", model="0.6.0", transform="repost",
                     direction="ai_to_real"), **changes)


def sender(i):
    return [("X-Forwarded-For", f"10.{i >> 8 & 255}.{i & 255}.1")]


def integer(n):
    return {"integerValue": str(n)}


def test_config(pair):
    for role in ("public", "paused"):
        for headers in ([], [("Origin", ORIGIN)]):
            for method in ("GET", "HEAD"):
                assert pair.send(method, BASE + "/config", headers, role=role)[0] == 200


def test_routes_methods_and_origins(pair):
    paths = ["/", BASE, BASE + "/", BASE + "/config", BASE + "/config/", COMPARISONS, BASE + "/delete",
             BASE + "/a/delete", BASE + "/a/b/delete", BASE + "/" + "a" * 32 + "/delete", BASE + "x", STATS,
             "/photo/a", "/decision/a", "/static/review.js", "/favicon.ico"]
    origins = [[], [("Origin", ORIGIN)], [("Origin", "https://example.org")], [("Origin", "null")], [("Origin", "")],
               [("Origin", ORIGIN + "/")], [("Origin", ORIGIN.upper())], [("Origin", ORIGIN), ("Origin", ORIGIN)]]
    seen = set()
    for role in ("public", "paused", "export"):
        for path in paths:
            for method in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
                if role == "export" and method == "OPTIONS" and path == STATS:
                    continue  # Flask's own answer. See "Differences" in the README.
                for query in ("", "?", "?a=1"):
                    for origin in origins if query == "" else origins[:2]:
                        seen.add(pair.send(method, path + query, origin, role=role)[0])
    assert seen == {200, 204, 400, 403, 404, 405, 415, 503}
    assert pair.same_state() == {}


def test_the_listed_differences(pair):
    """Every way the two are meant to differ. The README explains each one."""
    def answers(method, path, headers=(), body=b"", role="public"):
        return tuple(reply[0] for reply in pair.both(lambda s: s.raw(method, path, headers, body, role)))
    # Photos: no list and no download. The dashboard asks for neither while its photo volume is off.
    assert answers("GET", "/internal/misses/export", role="export") == (200, 404)
    assert answers("GET", "/internal/misses/image/" + "a" * 32, role="export") == (404, 404)
    ident, token = secrets.token_hex(16), secrets.token_hex(32)
    digest = hashlib.sha256(bytes.fromhex(token)).hexdigest()
    item = {"status": {"stringValue": "deleting"}, "digest": {"stringValue": digest}, "receipt": {"stringValue": "tickets/a"}}
    pair.seed({"items/" + ident: item})
    pair.python.control("/state", {})  # It would delete the photo from storage, which the test lacks.
    assert answers("POST", f"{BASE}/{ident}/delete", JSON, json.dumps({"token": token}).encode()) == (204, 503)
    pair.seed({})
    # Python reads the first 2,048 bytes of a chunked body and ignores the rest.
    assert answers("POST", BASE, CHUNKED, chunked(json.dumps(flag()).encode().ljust(3000))) == (202, 413)
    # Spellings that only Flask and Python's JSON reader understand. No client uses them.
    assert answers("OPTIONS", STATS, role="export") == (200, 405)
    assert answers("GET", "/v1/misses/%63onfig") == (200, 404)
    assert answers("GET", "/v1//misses/config") == (308, 404)
    assert answers("POST", BASE, [*JSON, ("X-Forwarded-For", "fe80::1%eth0")], json.dumps(flag()).encode()) == (202, 503)
    for encoding in ("utf-8-sig", "utf-16", "utf-32"):
        assert answers("POST", BASE, JSON, json.dumps(flag()).encode(encoding)) == (202, 400)
    pair.seed({})


def test_photos_are_refused(pair):
    fields = flag(platform="ios", token="a" * 64, us_adult=True, creator=True, permission=True, consent_version="2026-12-12")
    form = (b'--x\r\nContent-Disposition: form-data; name="report"\r\n\r\n' + json.dumps(fields).encode()
            + b'\r\n--x\r\nContent-Disposition: form-data; name="image"; filename="photo"\r\nContent-Type: image/jpeg\r\n\r\n')
    for size in (0, 100, 3_000_000):
        body = form + b"\xff" * size + b"\r\n--x--\r\n"
        for role in ("public", "paused"):
            for origin in ([], [("Origin", ORIGIN)]):
                headers = [("Content-Type", "multipart/form-data; boundary=x"), *origin]
                assert pair.send("POST", BASE, headers, body, role)[0] == 503
    assert pair.send("POST", COMPARISONS, [("Content-Type", "multipart/form-data; boundary=x")], form)[0] == 415
    assert pair.post(BASE, fields)[0] == 400
    assert pair.same_state() == {}


def test_content_types_and_sizes(pair):
    for path in (BASE, COMPARISONS, BASE + "/" + "a" * 32 + "/delete"):
        for kind in ("application/json; charset=utf-8", "Application/JSON", " application/json ;x", "text/plain", "",
                     "application/x-www-form-urlencoded", "application/jsonx", "application/json,text/plain", ";", "x/y;"):
            pair.send("POST", path, [("Content-Type", kind)], b"{}")
        assert pair.send("POST", path, [], b"{}")[0] == 415
        for size, status in ((2047, 400), (2048, 400), (2049, 413), (5000, 413), (200_000, 413)):
            assert pair.post(path, b" " * size)[0] == status
    report = json.dumps(flag()).encode()
    assert pair.post(BASE, report.ljust(2048))[0] == 202
    assert pair.post(BASE, json.dumps(flag()).encode().ljust(2049))[0] == 413
    assert pair.send("POST", BASE, CHUNKED, chunked(json.dumps(flag()).encode()))[0] == 202


def mutations(report):
    """Break each rule in policy.py, one at a time."""
    for name in report:
        yield {k: v for k, v in report.items() if k != name}
    for name in [*report, "views", "jpeg_quality", "second_opinion", "downsampled", "declared_before_scan", "generator"]:
        for value in (None, True, False, 0, 1, -1, 1.0, .5, 64, 65, 100, 101, 10**30, "", "1", "x", "0.6.0", "a" * 32,
                      [], ["ai"], {}, {"a": 1}):
            yield dict(report, **{name: value})
    for extra in ("url", "token", "us_adult", "creator", "permission", "consent_version", "image", "email", "Score", "id ", ""):
        yield dict(report, **{extra: "a"})


def test_every_refusal(pair):
    count, seen = 0, {}
    web, ios = flag(), flag(platform="ios", declared_before_scan=True)
    for path, report in ((BASE, web), (BASE, ios), (COMPARISONS, flip()), (COMPARISONS, web), (BASE, flip())):
        for bad in mutations(report):
            if bad.get("id") == report["id"]:
                bad["id"] = secrets.token_hex(16)
            count += 1
            status = pair.post(path, bad, sender(count))[0]
            seen[status] = seen.get(status, 0) + 1
    print(seen)
    assert set(seen) == {202, 400, 409}
    values = [*"0123456789abcdefABCDEF", "g", " "]
    for ident in [c * 32 for c in values] + ["a" * 31, "a" * 33, "a" * 32 + "\n", "１" * 32]:
        count += 1
        pair.post(BASE, flag(id=ident), sender(count))


def test_verdicts_labels_and_scores(pair):
    scores = ["0", "0.0", "-0", "-0.0", "1", "1.0", "1.0000000000000002", "-1e-9", "1e-400", "1e400", "1E-1", "0.39999999999999997",
              "0.4", "0.40000000000000002", "0.40000000000000008", "0.49999999999999994", "0.5", "0.50000000000000011",
              "0.59999999999999998", "0.6", "0.60000000000000009", "0.6000000000000000000000000000001", "0.99999999999999999999",
              "NaN", "Infinity", "-Infinity", "01", ".5", "5.", "+1", "0x1", "1e", "true", "null", '"0.5"']
    count, seen = 0, {}
    for platform in ("web", "ios"):
        for score in scores:
            for verdict in ("ai", "real", "inconclusive", "edited"):
                for label in ("ai", "real", "edited", "inconclusive"):
                    count += 1
                    body = (f'{{"id":"{secrets.token_hex(16)}","platform":"{platform}","model":"0.6.0","score":{score},'
                            f'"verdict":"{verdict}","label":"{label}"}}').encode()
                    status = pair.post(BASE, body, sender(count))[0]
                    seen[status] = seen.get(status, 0) + 1
    print(seen)
    assert set(seen) == {202, 400}


def test_json_itself(pair):
    good = json.dumps(flag())
    bodies = [b"", b" ", b"[]", b"null", b"1", b'"a"', b"{", b"}", b"{}", b"{}{}", b"{,}", good.encode() + b"x", good.encode() + b"\n\t\r ",
              good.encode() + b"\x00", good.encode()[:-1] + b",}", good.encode()[:-1] + b',"views":5,"views":5}',
              good.encode()[:-1] + b',"\\u0069d":"' + b"a" * 32 + b'"}', good.encode()[:-1] + b',"a":{"b":1,"b":2}}',
              good.replace('"web"', '"\\u0077eb"').encode(), good.replace('"web"', '"w\\eb"').encode(),
              good.replace('"web"', '"web\\ud800"').encode(), good.replace('"web"', "'web'").encode(),
              good.replace('"web"', '"web" // a').encode(), good.replace('"web"', '"w\teb"').encode(),
              good.encode()[:-1] + b',"\xff":1}', good.encode()[:-1] + b',"\xed\xa0\x80":1}', b"[" * 2000, b'{"a":' * 400, b"\xa0" + good.encode()]
    statuses = [pair.post(BASE, body.replace(json.loads(good)["id"].encode(), secrets.token_hex(16).encode()))[0] for body in bodies]
    assert statuses.count(202) == 2


def test_random_reports(pair):
    """Thousands of random combinations, most of them near the edge of valid."""
    rng = random.Random(20261214)
    choices = dict(platform=["web", "ios", "ios", "web", "x"], model=["0.6.0"] * 12 + ["0.7.0"], score=[0, 1, .1, .24, .4, .45, .5, .55, .6, .61, .9],
                   verdict=["ai", "real", "inconclusive"], label=["ai", "real", "edited"])
    options = dict(generator=["flux", "chatgpt", "gemini", "midjourney", "stable-diffusion", "firefly", "grok", "other", "unknown", "camera"],
                   views=[1, 6, 64, 65], jpeg_quality=[1, 85, 100, 0], second_opinion=[True, False], downsampled=[True, False],
                   declared_before_scan=[True, True, False])
    seen = {}
    for i in range(4000):
        if i % 1000 == 999:
            pair.clock(START + DAY * (i // 1000 + 1))
        if rng.random() < .2:
            path, report = COMPARISONS, flip(transform=rng.choice(["repost", "resize", "jpeg", "screen", "crop"]),
                                             direction=rng.choice(["ai_to_real", "real_to_ai"]))
        else:
            path, report = BASE, {"id": secrets.token_hex(16), **{k: rng.choice(v) for k, v in choices.items()}}
            if rng.random() < .8:  # Give the verdict this score earns.
                middle = report["platform"] == "ios" and .4 <= report["score"] <= .6
                report["verdict"] = "inconclusive" if middle else "ai" if report["score"] > .5 else "real"
            report.update({k: rng.choice(v) for k, v in options.items() if rng.random() < .15})
        status = pair.post(path, report, sender(rng.randrange(400)), rng.choices(["public", "paused"], [30, 1])[0])[0]
        seen[status] = seen.get(status, 0) + 1
    print(seen)
    assert set(seen) == {202, 400, 503} and seen[202] > 1000
    pair.same_state()
    assert pair.send("GET", STATS, role="export")[0] == 200


def test_retries_and_conflicts(pair):
    report, change = flag(), flip()
    for _ in range(3):
        assert pair.post(BASE, report)[0] == 202
        assert pair.post(COMPARISONS, change)[0] == 202
    assert pair.post(BASE, flag(id=change["id"]))[0] == 409
    assert pair.post(COMPARISONS, flip(id=report["id"]))[0] == 409
    # A changed answer under a used ID is taken for a repeat.
    assert pair.post(BASE, flag(id=report["id"], label="edited", generator="flux"))[0] == 400
    assert pair.post(BASE, {k: v for k, v in flag(id=report["id"], label="edited").items() if k != "generator"})[0] == 202
    pair.clock(START + DAY)
    assert pair.post(BASE, report)[0] == 202
    day, = json.loads(pair.send("GET", STATS, role="export")[2])["stats"]["days"]
    assert day["reports"] == day["flips"] == 1


def test_receipts_from_older_releases(pair):
    ids = [secrets.token_hex(16) for _ in range(6)]
    none, digest = {"nullValue": None}, {"stringValue": "ab"}
    tickets = [(False, none, "done"), (False, none, "processing"), (True, digest, "done"), (True, digest, "processing"),
               (True, digest, "cancelled"), (False, digest, "done")]
    expires = {"timestampValue": "2027-01-17T08:00:00Z"}
    pair.seed({"tickets/" + hmac.digest(KEY, ident.encode(), "sha256").hex(): {
        "image": {"booleanValue": image}, "digest": token, "status": {"stringValue": status}, "expires": expires}
        for ident, (image, token, status) in zip(ids, tickets)})
    assert [pair.post(BASE, flag(id=ident))[0] for ident in ids] == [202, 409, 409, 409, 409, 409]
    assert [pair.post(COMPARISONS, flip(id=ident))[0] for ident in ids] == [409] * 6


def test_quotas_and_day_rollover(pair):
    first = flag()
    for i in range(30):
        # Only the last address counts, whatever the caller puts in front.
        assert pair.post(BASE, first if i == 0 else flag(), [("X-Forwarded-For", f"10.0.{i}.1, 192.0.2.{i}")])[0] == 202
    for address in ("192.0.2.99", "::ffff:192.0.2.1"):
        status, headers, _ = pair.post(BASE, flag(), [("X-Forwarded-For", address), ("Origin", ORIGIN)])
        assert status == 429 and headers["retry-after"] == str(DAY - START % DAY)
        assert pair.post(COMPARISONS, flip(), [("X-Forwarded-For", address)])[0] == 429
        assert pair.post(BASE, first, [("X-Forwarded-For", address)])[0] == 202
    midnight = START - START % DAY + DAY
    for now, status in ((midnight - 1, 429), (midnight, 202), (midnight + 1, 202)):
        pair.clock(now)
        assert pair.post(BASE, flag(), [("X-Forwarded-For", "192.0.2.5")])[0] == status
    today = "usage/2027-01-16"
    pair.seed({today: {"flags": integer(1998), "images": integer(7), "expires": {"timestampValue": "2027-01-18T00:00:00Z"}}})
    assert [pair.post(BASE, flag(), sender(i))[0] for i in range(4)] == [202, 202, 429, 429]
    assert pair.post(COMPARISONS, flip(), sender(9))[0] == 429
    assert pair.same_state()[today] == {"flags": 2000, "images": 7, "expires": "2027-01-18T00:00:00Z"}


def test_networks_and_dates(pair):
    """The same network and day must get the same name from both, or quotas would split."""
    rng = random.Random(7)
    fixed = ["1.2.3.4", "255.255.255.255", "0.0.0.0", "::", "::1", "2001:db8::", "2001:db8:0:1::5", "2001:0:0:1::", "1::2:0:0:1", "fe80::1",
             "::ffff:1.2.3.4", "::1.2.3.4", "64:ff9b::1.2.3.4", "2001:DB8::A", "2001:db8:0:0:1:0:0:1", "0:0:1::", "1:0:0:2::", "0:1::"]
    bad = ["unknown", "1.2.3", "1.2.3.4.5", "01.2.3.4", "1.2.3.256", "1.2.3.4:80", "[::1]", "::1::", "1.2.3.4/24", "12345::", "1.2.3.4,", ","]
    addresses = fixed + [".".join(str(rng.randrange(256)) for _ in range(4)) for _ in range(100)]
    for _ in range(300):
        words = [rng.choice([0, 0, 1, rng.randrange(65536)]) for _ in range(8)]
        addresses.append(":".join(f"{w:x}" for w in words))
    for i, address in enumerate(addresses):
        if i % 20 == 0:
            pair.clock(rng.randrange(DAY * 366 * 130))
        assert pair.post(BASE, flag(), [("X-Forwarded-For", address)])[0] == 202, address
    assert [pair.post(BASE, flag(), [("X-Forwarded-For", a)])[0] for a in bad] == [503] * len(bad)
    # No header at all: the peer's own address. Two headers join.
    assert pair.post(BASE, flag())[0] == 202
    assert pair.post(BASE, flag(), [("X-Forwarded-For", "")])[0] == 202
    assert pair.post(BASE, flag(), [("X-Forwarded-For", "x"), ("X-Forwarded-For", "10.0.0.1")])[0] == 202
    assert len(pair.same_state()) > 400


def test_withdrawals(pair):
    ident, token = secrets.token_hex(16), secrets.token_hex(32)
    path = f"{BASE}/{ident}/delete"
    for role in ("public", "paused"):
        for origin in ([], [("Origin", ORIGIN)]):
            assert pair.post(path, {"token": token}, origin, role)[0] == 204
    for bad in ({}, {"token": ""}, {"token": token.upper() + "A"}, {"token": "A" * 64}, {"token": token[1:]}, {"token": None}, {"token": 5},
                {"token": token, "id": ident}, {"Token": token}, []):
        assert pair.post(path, bad)[0] == 400
    for name in ("config", "comparisons", "x", ident.upper(), ident + "0", ".."):
        assert pair.post(f"{BASE}/{name}/delete", {"token": token})[0] == 400
    assert pair.post(BASE, flag(id=ident))[0] == 202
    assert pair.post(path, {"token": token})[0] == 204
    assert pair.post(BASE, flag(id=ident))[0] == 202
    digest = hashlib.sha256(bytes.fromhex(secrets.token_hex(32))).hexdigest()
    pair.seed({"items/" + ident: {"status": {"stringValue": "pending"}, "digest": {"stringValue": digest}}})
    assert pair.post(path, {"token": token})[0] == 204


def counts(**numbers):
    return {k: integer(v) for k, v in numbers.items()}


def group(**fields):
    return {"mapValue": {"fields": fields}}


def test_export(pair):
    assert pair.send("GET", STATS, role="export")[0] == 200
    pair.seed({
        "days/2026-12-13": {**counts(reports=3, images=2, approved=1, rejected=1, false_positives=2, edited=1),
                            "generators": group(**counts(flux=1, unknown=2)),
                            "models": group(**{"0.6.0": group(**counts(reports=3, false_positives=2, edited=1))})},
        "days/2026-12-12": {**counts(reports=1, inconclusive=1), "models": group(**{"0.5.0": group(**counts(reports=1))})},
        "days/2026-12-14": {}, "limits/queue": counts(pending=4), "daysx/1": counts(reports=9), "usage/2026-12-14": counts(flags=9)})
    for i, report in enumerate((flag(), flip(), flag(platform="ios", declared_before_scan=True))):
        assert pair.post(COMPARISONS if "transform" in report else BASE, report, sender(i))[0] == 202
    for method in ("GET", "HEAD"):
        status, headers, body = pair.send(method, STATS, role="export")
        assert status == 200
    body = pair.send("GET", STATS, role="export")[2]
    assert pair.send("GET", STATS, role="export")[1]["x-misses-signature"] == hmac.digest(KEY, body, "sha256").hex()
    assert json.loads(body)["stats"]["pending"] == 4


def test_concurrent_reports(pair):
    """Forty reports, each sent four times at once, then a rush past one network's quota."""
    reports = [(COMPARISONS, flip()) if i % 4 == 0 else (BASE, flag()) for i in range(40)]
    rush = [flag() for _ in range(45)]
    for server in (pair.python, pair.rust):
        with ThreadPoolExecutor(16) as pool:
            sent = [pool.submit(server.raw, "POST", path, JSON + sender(i), json.dumps(report).encode())
                    for _ in range(4) for i, (path, report) in enumerate(reports)]
            assert {f.result()[0] for f in sent} == {202}
            sent = [pool.submit(server.raw, "POST", BASE, JSON + [("X-Forwarded-For", "192.0.2.1")], json.dumps(r).encode()) for r in rush]
            assert sorted(f.result()[0] for f in sent) == [202] * 30 + [429] * 15
    stats = json.loads(pair.send("GET", STATS, role="export")[2])["stats"]
    assert stats["days"][0]["reports"] == 60 and stats["days"][0]["flips"] == 10
    for server in (pair.python, pair.rust):  # Which 30 of the 45 got in is a race.
        state = server.state()
        assert len([k for k in state if k.startswith("tickets/")]) == 70
        assert state["usage/2027-01-15"]["flags"] == 70
    pair.seed({})


def test_both_programs_share_one_database(pair):
    """Mixed traffic during the switch: Google's own client and this program, one store."""
    store = pair.rust.control("/firestore").decode()
    python = Server(gunicorn, {"FIRESTORE": store})
    try:
        reports = [flag() for _ in range(24)]
        for i, report in enumerate(reports):
            order = (python, pair.rust, python) if i % 2 else (pair.rust, python, pair.rust)
            assert [s.raw("POST", BASE, JSON + sender(i), json.dumps(report).encode())[0] for s in order] == [202] * 3
        change = json.dumps(flip()).encode()
        assert [s.raw("POST", COMPARISONS, JSON, change)[0] for s in (python, pair.rust)] == [202, 202]
        # Thirty from one network, whoever answers.
        shared = [("X-Forwarded-For", "192.0.2.1")]
        statuses = [s.raw("POST", BASE, JSON + shared, json.dumps(flag()).encode())[0]
                    for _ in range(16) for s in (python, pair.rust)]
        assert statuses == [202] * 30 + [429] * 2
        exports = [s.raw("GET", STATS, role="export") for s in (python, pair.rust)]
        assert exports[0] == exports[1]
        # Both at once. Google's client gives up after five collisions, so send again.
        rush = [flag() for _ in range(30)]

        def send(job):
            i, (server, report) = job
            for _ in range(20):
                status = server.raw("POST", BASE, JSON + sender(1000 + i), json.dumps(report).encode())[0]
                if status != 503:
                    return status, server is pair.rust
            raise AssertionError("never accepted")
        jobs = [(i, (server, report)) for i, report in enumerate(rush) for server in (python, pair.rust)]
        with ThreadPoolExecutor(8) as pool:
            assert {status for status, _ in pool.map(send, jobs)} == {202}
        stats = json.loads(pair.rust.raw("GET", STATS, role="export")[2])["stats"]
        assert stats["days"][0]["reports"] == 24 + 30 + 30 and stats["days"][0]["flips"] == 1
    finally:
        python.stop()
        pair.seed({})


def test_both_programs_write_the_same_commit(pair):
    """Google's client and this one send the same documents for the same report."""
    from google.cloud.firestore_v1.types import firestore
    python = Server(gunicorn, {"FIRESTORE": pair.rust.control("/firestore").decode()})
    try:
        for path, report in ((BASE, flag()), (COMPARISONS, flip()), (BASE, flag(platform="ios", declared_before_scan=True))):
            commits = []
            for server in (python, pair.rust):
                pair.rust.control("/state", {"days/2027-01-15": {"images": integer(1), "note": {"doubleValue": .5}}})
                pair.rust.control("/calls")
                assert server.raw("POST", path, JSON, json.dumps(report).encode())[0] == 202
                body, = [body for method, body in json.loads(pair.rust.control("/calls")) if method == "commit"]
                writes = firestore.CommitRequest.from_json(json.dumps(body)).writes
                commits.append(sorted(writes, key=lambda write: write.update.name))
            assert commits[0] == commits[1] and len(commits[0]) == 4
    finally:
        python.stop()
        pair.seed({})


def test_calls_fit_googles_types(pair):
    """Google's own message types must accept each request this program makes, with no unknown field."""
    from google.cloud.firestore_v1.types import firestore
    pair.rust.control("/calls")
    assert pair.post(BASE, flag())[0] == 202
    assert pair.post(BASE + "/" + "a" * 32 + "/delete", {"token": "a" * 64})[0] == 204
    assert pair.post(BASE, flag(id="x" * 32))[0] == 400
    pair.rust.control("/state", {"tickets/" + hmac.digest(KEY, b"a" * 32, "sha256").hex(): {"image": {"booleanValue": True}}})
    assert pair.rust.raw("POST", BASE, JSON, json.dumps(flag(id="a" * 32)).encode())[0] == 409
    assert pair.rust.raw("GET", STATS, role="export")[0] == 200
    kinds = dict(beginTransaction=firestore.BeginTransactionRequest, batchGet=firestore.BatchGetDocumentsRequest,
                 commit=firestore.CommitRequest, rollback=firestore.RollbackRequest, runQuery=firestore.RunQueryRequest)
    seen = set()
    for method, body in json.loads(pair.rust.control("/calls")):
        kinds[method].from_json(json.dumps(body), ignore_unknown_fields=False)
        seen.add(method)
    assert seen == set(kinds)
    pair.seed({})


@pytest.mark.skipif("DARKROOM_CHECKOUT" not in os.environ, reason="set DARKROOM_CHECKOUT to the dashboard's checkout")
def test_darkroom_accepts_the_export(pair, monkeypatch):
    monkeypatch.syspath_prepend(os.environ["DARKROOM_CHECKOUT"])
    from darkroom import misses
    now = int(time.time())
    pair.clock(now)
    for i, report in enumerate((flag(), flag(platform="ios", declared_before_scan=True), flip(), flip(transform="jpeg", direction="real_to_ai"))):
        assert pair.post(COMPARISONS if "transform" in report else BASE, report, sender(i))[0] == 202
    client = object.__new__(misses.Client)  # Skips only the Google sign-in.
    client.key = KEY

    def get(endpoint, limit):
        status, headers, body = pair.rust.raw("GET", "/internal/misses/" + endpoint, role="export")
        assert status == 200 and len(body) <= limit
        return body, headers["x-misses-signature"]
    client._get = get
    stats = misses._summary(client.fetch("stats"))["stats"]
    day, = stats["days"]
    assert (day["reports"], day["declared_reports"], day["flips"], day["flip_jpeg"]) == (2, 1, 2, 1)
    assert stats["models"]["0.6.0"]["flips"] == 2 and stats["generators"] == {"flux": 2} and stats["pending"] == 0
    # A changed byte, a wrong key and an old export are all refused.
    client._get = lambda *a: (get(*a)[0].replace(b'"reports":2', b'"reports":3'), get(*a)[1])
    with pytest.raises(misses.Refused, match="signature"):
        client.fetch("stats")
    client._get, client.key = get, b"x" * 32
    with pytest.raises(misses.Refused, match="signature"):
        client.fetch("stats")
    client.key = KEY
    pair.clock(now - 600)
    with pytest.raises(misses.Refused, match="stale"):
        client.fetch("stats")


def test_logs_stay_silent():
    """Run last: nothing from any request above may appear in either program's output."""
    log = os.environ.get("CONTRACT_LOG")
    if not log:
        pytest.skip("set CONTRACT_LOG to check what was logged")
    text = Path(log).read_text()
    lines = [line for line in text.splitlines() if line.startswith("Misses service unavailable")]
    assert "10.0." not in text and "192.0.2" not in text and "0.6.0" not in text and "token" not in text
    print(sorted(set(lines)))
