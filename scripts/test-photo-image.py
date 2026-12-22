#!/usr/bin/env python3
"""Local Docker smoke and paired startup tests. No pulls or external HTTP.

Run with Python 3.9+ from a checkout: python3 scripts/test-photo-image.py [image]
Use a native 64-bit Linux Docker engine with at least two CPUs and 1 GiB free.
A fresh process can reuse cached filesystem pages. This measures local startup,
not registry download, VM boot, or a managed platform's cold-start overhead.
"""
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import statistics
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
TOKEN = secrets.token_urlsafe(32)
WRONG = secrets.token_urlsafe(32)
CANARY = "private-" + secrets.token_hex(12)
ORIGIN = "https://example.org"
DETECT = "/v1/detect"
BATCH = "/v1/batch"
BOUNDARY = "tintype-" + secrets.token_hex(16)
ENV_AUTH = ("-e", "TINTYPE_API_TOKEN")
HOST = os.environ.get("DOCKER_HOST") or "unix:///var/run/docker.sock"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def docker(*args, timeout=30):
    # Keep the synthetic credential out of command lines and error messages.
    check(HOST.startswith("unix:///"), "use a local Docker socket")
    env = dict(os.environ, TINTYPE_API_TOKEN=TOKEN)
    env.pop("DOCKER_CONTEXT", None)
    proc = subprocess.run(["docker", "--host", HOST, *args], env=env, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode:
        raise RuntimeError(f"docker {args[0]} failed ({proc.returncode})")
    return proc.stdout + (proc.stderr if args[0] == "logs" else "")


def logs(cid):
    out = docker("logs", cid)
    for value in (TOKEN, WRONG, CANARY):
        check(value not in out, "credential or private filename leaked in logs")
    return out


@contextmanager
def container(image, options=(), argv=()):
    start = time.perf_counter()
    cid = docker("run", "--pull=never", "-d", "--read-only", "--cap-drop=ALL",
                 "--security-opt=no-new-privileges", "--cpus=2", "--memory=1g",
                 "--memory-swap=1g", "-e", "RAYON_NUM_THREADS=2",
                 "-p", "127.0.0.1::8080", *options, image, *argv).strip()
    check(re.fullmatch(r"[a-f0-9]{64}", cid), "invalid Docker container ID")
    try:
        yield cid, start
    finally:
        try:
            docker("stop", "-t", "5", cid)
            logs(cid)
        finally:
            # Only this run's exact ID is ever removed.
            docker("rm", "-f", cid)


def peak_mib(cid):
    # Read the container's own cgroup on Linux CI. Desktop VMs can hide it.
    pid = docker("inspect", "-f", "{{.State.Pid}}", cid).strip()
    try:
        entries = Path(f"/proc/{int(pid)}/cgroup").read_text().splitlines()
    except OSError:
        return None
    for entry in entries:
        _, controllers, group = entry.split(":", 2)
        if cid not in group or ".." in Path(group).parts:
            continue
        if not controllers:
            base, name = "/sys/fs/cgroup", "memory.peak"
        elif "memory" in controllers.split(","):
            base, name = "/sys/fs/cgroup/memory", "memory.max_usage_in_bytes"
        else:
            continue
        try:
            return int((Path(base) / group.lstrip("/") / name).read_text()) / (1 << 20)
        except (OSError, ValueError):
            pass
    return None


def request(port, path, status=200, *, method="GET", files=(), token=None, origin=None,
            declared=None, timeout=100):
    headers = {}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    if origin:
        headers["Origin"] = origin
    body = None
    if files or declared is not None:
        method = "POST"
        headers["Content-Type"] = f"multipart/form-data; boundary={BOUNDARY}"
        parts = []
        for filename, data in files:
            parts.extend([f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="file"; '
                          f'filename="{filename}"\r\n\r\n'.encode(), data, b"\r\n"])
        body = b"".join(parts) + f"--{BOUNDARY}--\r\n".encode()
        if declared is not None:
            # The size guard should answer before reading an oversized body.
            headers["Content-Length"] = str(declared)
            body = None
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        start = time.perf_counter()
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        payload = response.read()
        elapsed = (time.perf_counter() - start) * 1000
        check(response.status == status, f"{method} {path}: got {response.status}, expected {status}")
        check(TOKEN.encode() not in payload and WRONG.encode() not in payload, "token in response")
        return json.loads(payload) if payload else None, response.headers, elapsed
    finally:
        conn.close()


def ready(cid, start, demo=False):
    addr = docker("port", cid, "8080/tcp").strip()
    check(re.fullmatch(r"127\.0\.0\.1:\d+", addr), "expected a single loopback binding")
    port = int(addr.split(":")[1])
    while time.perf_counter() - start < 60:
        try:
            health, _, _ = request(port, "/health", timeout=2)
        except (OSError, http.client.HTTPException):
            time.sleep(0.025)
            continue
        elapsed = (time.perf_counter() - start) * 1000
        check(health["status"] == "ok" and health["version"], "unhealthy worker")
        check(("demo" in health) == demo, "unexpected mode")
        return port, elapsed
    raise RuntimeError("readiness timeout")


def outcome(result):
    score, verdict = result["score"], result["verdict"]
    check(result["kind"] == "image" and 0 <= score <= 1, "invalid score")
    check(verdict == ("ai-generated" if score > .5 else "likely-real"), "inconsistent verdict")
    return score, verdict, result["views"], result.get("second_opinion", False)


def benchmark(image, fixtures):
    print("All times in ms. Columns: ready, primary, secondary, load wall, PNG, WebP, "
          "repeat PNG, repeat WebP. Both loader flags equal arm.", flush=True)
    measurements = {0: [], 1: []}
    reference = {}
    for run, arm in enumerate((0, 1, 1, 0, 0, 1), 1):
        options = (*ENV_AUTH, "-e", f"TINTYPE_PARALLEL_LOAD={arm}",
                   "-e", f"TINTYPE_DIRECT_WEIGHTS={arm}")
        with container(image, options) as (cid, start):
            port, latency = ready(cid, start)
            at_ready = peak_mib(cid)
            samples = []
            for filename, data in fixtures * 2:
                result, headers, ms = request(port, DETECT, token=TOKEN, files=[(filename, data)])
                check("total;dur=" in headers.get("Server-Timing", ""), "missing Server-Timing")
                actual = outcome(result)
                check(reference.setdefault(filename, actual) == actual, f"parity failed: run {run}")
                samples.append(ms)
            at_end = peak_mib(cid)
            stage = re.search(r"photo startup: parallel=(true|false) primary_ms=(\d+) "
                              r"secondary_ms=(\d+) wall_ms=(\d+)", logs(cid))
            check(stage and stage[1] == ("true" if arm else "false"), "wrong startup mode or timing")
            row = [latency, *map(float, stage.groups()[1:]), *samples]
            measurements[arm].append(row)
            peak = f"{at_ready:.1f}/{at_end:.1f}" if None not in (at_ready, at_end) else "unavailable"
            print(f"run {run} arm={arm}", *(f"{v:.1f}" for v in row),
                  f"cgroup peak MiB ready/final={peak}", flush=True)
    for arm, rows in measurements.items():
        print(f"median arm={arm}", *(f"{statistics.median(col):.1f}" for col in zip(*rows)))
    check({r[3] for r in reference.values()} == {True, False}, "expected both scoring paths")
    print("Exact score, verdict, views and second opinion parity:", *reference.values(), flush=True)
    return reference


def smoke(image, fixtures, reference):
    video = (CANARY + ".mp4", (ROOT / "tests/fixtures/video.mp4").read_bytes())
    broken = (CANARY + ".png", b"broken")
    with container(image) as (cid, _):
        code = docker("wait", cid, timeout=12).strip()
        check(code == "1" and "TINTYPE_API_TOKEN" in logs(cid), "missing token did not fail closed")

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "token"
        path.write_text(TOKEN + "\n", encoding="ascii")
        # The file lives inside a private directory. Container UID differs from the runner.
        path.chmod(0o444)
        mount = ("--mount", f"type=bind,source={path},target=/run/secrets/token,readonly",
                 "-e", "TINTYPE_API_TOKEN_FILE=/run/secrets/token")
        with container(image, (*mount, *ENV_AUTH)) as (cid, _):
            check(docker("wait", cid, timeout=12).strip() == "1" and "set only one" in logs(cid),
                  "ambiguous credentials accepted")
        with container(image, mount) as (cid, start):
            port, _ = ready(cid, start)
            docker("exec", cid, "/tintype-photo", "healthcheck")
            request(port, "/healthz")
            for auth, route in [(None, DETECT), (WRONG, DETECT), (None, BATCH)]:
                _, headers, _ = request(port, route, 401, method="POST", token=auth)
                check(headers.get("WWW-Authenticate") == "Bearer", "bad authentication challenge")
            request(port, DETECT, 413, declared=(64 << 20) + 1, token=TOKEN, timeout=5)
            request(port, BATCH, 400, files=[broken] * 17, token=TOKEN)
            request(port, DETECT, 400, files=[broken] * 2, token=TOKEN)
            request(port, DETECT, 400, method="POST", token=TOKEN)
            request(port, DETECT + "?mode=unknown", 400, files=[broken], token=TOKEN)
            for bad in [video, broken]:
                result, _, _ = request(port, DETECT, 422, files=[bad], token=TOKEN)
                check(result["error"]["code"] == "unreadable_media", "unexpected invalid input response")
            group = [fixtures[0], broken, fixtures[1]]
            result, _, _ = request(port, BATCH, files=group, token=TOKEN)
            rows = result["results"]
            check([r["name"] for r in rows] == [f[0] for f in group], "batch order")
            check(rows[1]["error"]["code"] == "unreadable_media", "batch did not isolate failure")
            for index in [0, 2]:
                check(outcome(rows[index]) == reference[group[index][0]], "batch parity")

    argv = ("serve", "--bind", "0.0.0.0:8080", "--device", "cpu", "--demo", "--demo-origin", ORIGIN)
    with container(image, argv=argv) as (cid, start):
        port, _ = ready(cid, start, demo=True)
        _, headers, _ = request(port, DETECT, 204, method="OPTIONS", origin=ORIGIN)
        check(headers.get("Access-Control-Allow-Origin") == ORIGIN and
              headers.get("Access-Control-Allow-Methods") == "POST", "CORS preflight")
        request(port, DETECT, 403, origin="https://foreign.example", method="POST")
        request(port, DETECT, 413, origin=ORIGIN, declared=12_000_000, timeout=5)
        request(port, DETECT, 415, origin=ORIGIN, files=[video])
        request(port, BATCH, 404, origin=ORIGIN, method="POST")
        name, data = fixtures[1]
        result, headers, _ = request(port, DETECT, origin=ORIGIN, files=[(name, data)])
        check(outcome(result) == reference[name] and CANARY not in result["name"], "demo response")
        check(headers.get("Access-Control-Allow-Origin") == ORIGIN and
              headers.get("Cache-Control") == "no-store" and headers.get("RateLimit"), "demo headers")
    print("PASS: readiness, auth, file secrets, limits, invalid media, batch, demo CORS and log canaries.")


def main():
    check(len(sys.argv) <= 2, "usage: test-photo-image.py [image]")
    image = sys.argv[1] if len(sys.argv) == 2 else "tintype-photo:ci"
    check(image and not image.startswith("-"), "invalid image argument")
    user = docker("image", "inspect", "-f", "{{.Config.User}}", image).strip().split(":")[0]
    check(user.isdigit() and int(user) > 0, "expected a non-root numeric image user")
    fixtures = [(CANARY + Path(f).suffix, (ROOT / "site/assets" / f).read_bytes())
                for f in ("demo.png", "kingfisher.webp")]
    reference = benchmark(image, fixtures)
    smoke(image, fixtures, reference)


if __name__ == "__main__":
    main()
