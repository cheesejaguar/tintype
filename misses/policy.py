"""Untrusted wire data and collections policy. No network or storage."""
import hashlib
import hmac
import json
import math
import re
from datetime import datetime, timezone
from ipaddress import ip_address, ip_network

CONSENT = "2026-12-12"
MAX_BYTES, MAX_PIXELS = 10_000_000, 50_000_000
PENDING_LIMIT, IMAGE_LIMIT, NETWORK_LIMIT = 500, 100, 3
DAY = 86400
PENDING_DAYS, KEEP_DAYS = 30, 730
ID = re.compile("[0-9a-f]{32}")
SECRET = re.compile("[0-9a-f]{64}")
GENERATORS = {"chatgpt", "gemini", "midjourney", "stable-diffusion", "flux",
              "firefly", "grok", "other", "unknown"}
REQUIRED = {"id", "platform", "model", "score", "label", "verdict"}
OPTIONS = {"generator", "views", "jpeg_quality", "second_opinion", "downsampled"}
ATTEST = {"us_adult", "creator", "permission"}
IMAGE = ATTEST | {"token", "consent_version"}


class Refused(Exception):
    def __init__(self, status=400):
        self.status = status


def require(condition, status=400):
    if not condition:
        raise Refused(status)


def day(now):
    return datetime.fromtimestamp(now, timezone.utc).date().isoformat()


def hashed(secret, value):
    return hmac.digest(secret, value.encode(), "sha256").hex()


def network_key(secret, now, address):
    try:
        addr = ip_address(address)
    except ValueError:
        raise Refused(503) from None
    if addr.version == 6 and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    subnet = ip_network((addr, 24 if addr.version == 4 else 64), strict=False)
    return hashed(secret, f"{day(now)}:{subnet}")


def read_json(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs))
        return obj
    require(len(data) <= 2048, 413)
    try:
        obj = json.loads(data, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        raise Refused() from None
    require(isinstance(obj, dict))
    return obj


def check_token(token):
    require(isinstance(token, str) and SECRET.fullmatch(token))
    return hashlib.sha256(bytes.fromhex(token)).hexdigest()


def verdict(platform, score):
    if platform == "ios" and 0.4 <= score <= 0.6:
        return "inconclusive"
    return "ai" if score > .5 else "real"


def validate(data, image, models):
    keys = REQUIRED | (IMAGE if image else set())
    require(keys <= data.keys() <= keys | OPTIONS)
    require(all(isinstance(data[k], str) for k in REQUIRED - {"score"}))
    require(ID.fullmatch(data["id"]) and data["model"] in models)
    require(data["platform"] in ("ios", "web"))
    score = data["score"]
    require(type(score) in (int, float) and 0 <= score <= 1 and math.isfinite(score))
    require(verdict(data["platform"], score) == data["verdict"])
    require(data["label"] in ("real", "ai", "edited") and data["label"] != data["verdict"])
    if "generator" in data:
        require(data["label"] == "ai" and isinstance(data["generator"], str)
                and data["generator"] in GENERATORS)
    for key, upper in (("views", 64), ("jpeg_quality", 100)):
        if key in data:
            require(type(data[key]) is int and 1 <= data[key] <= upper)
    for key in ("downsampled", "second_opinion"):
        if key in data:
            require(type(data[key]) is bool)
    if image:
        require(data["consent_version"] == CONSENT and all(data[k] is True for k in ATTEST))
        require(data["label"] != "edited" and (score < .4 or score > .6))
        check_token(data["token"])
    return {k: v for k, v in data.items() if k != "token"}


def category(data):
    if data["label"] == "edited":
        return "edited"
    if data["verdict"] == "inconclusive":
        return "inconclusive"
    return "false_positives" if data["label"] == "real" else "false_negatives"


def increment(d, key):
    d[key] = d.get(key, 0) + 1


def record(day_stats, data, image):
    # These are unverified reports. Do not store a raw report or score for flags.
    for counters in (day_stats, day_stats.setdefault("models", {}).setdefault(data["model"], {})):
        increment(counters, "reports")
        increment(counters, category(data))
    if image:
        increment(day_stats, "images")
    if data["label"] == "ai":
        increment(day_stats.setdefault("generators", {}), data.get("generator", "unknown"))


def split(group):
    return "regression" if int(group[:8], 16) % 5 == 0 else "train"
