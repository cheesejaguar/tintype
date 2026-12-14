"""Serve the Python service for the contract tests, under gunicorn as in production.

The same four ports as examples/contract.rs: public, paused, export and control.
MISSES_PYTHON names the folder holding its app.py. With FIRESTORE set, it uses
Google's own client against that address instead of a dictionary.
"""
from copy import deepcopy
from datetime import datetime
import json
import os
import sys
import threading

sys.path.insert(0, os.environ["MISSES_PYTHON"])
from app import create_app  # noqa: E402
from store import GoogleLedger, Misses  # noqa: E402

ORIGIN = "https://cheesejaguar.github.io"
KEY = b"s" * 32
PORTS = os.environ["PORTS"].split()


class Memory:
    """The store from the Python tests, with a lock for gunicorn's threads."""

    def __init__(self):
        self.docs = {}
        self.lock = threading.Lock()

    def get(self, path):
        return deepcopy(self.docs.get(path))

    def scan(self, name, *filters):
        for path, value in self.docs.items():
            if path.startswith(name + "/") and all(value.get(k) == v for k, _, v in filters):
                yield path.split("/")[1], deepcopy(value)

    def atomic(self, fn):
        with self.lock:
            docs = deepcopy(self.docs)
            result = fn(self.get, docs.__setitem__)
            self.docs = docs
            return result


def google(url):
    """Google's client over REST, with the request fields checked by its own types."""
    from google.cloud import firestore
    from google.cloud.firestore_v1.services.firestore import FirestoreClient
    from google.cloud.firestore_v1.services.firestore.transports.rest import FirestoreRestTransport
    from google.oauth2.credentials import Credentials
    token = Credentials("t0ken")
    ledger = object.__new__(GoogleLedger)
    ledger.db = firestore.Client(project="test", database="tintype-misses", credentials=token)
    ledger.db._firestore_api_internal = FirestoreClient(transport=FirestoreRestTransport(
        host=url.removeprefix("http://"), credentials=token, url_scheme="http"))
    return ledger


def decode(value):
    """A value in Firestore's JSON, as Python holds it."""
    (kind, inner), = value.items()
    if kind == "mapValue":
        return {k: decode(v) for k, v in inner.get("fields", {}).items()}
    if kind == "timestampValue":
        return datetime.fromisoformat(inner)
    return int(inner) if kind == "integerValue" else inner


db = google(os.environ["FIRESTORE"]) if "FIRESTORE" in os.environ else Memory()
clock = [1_800_000_000]
store = Misses(db, None, KEY)
common = dict(origin=ORIGIN, clock=lambda: clock[0])
apps = dict(zip(PORTS, (create_app(store, role="public", **common),
                        create_app(store, role="public", enabled=False, **common),
                        create_app(store, role="export", export_key=KEY, **common))))


def control(environ, start_response):
    body = environ["wsgi.input"].read()
    if environ["PATH_INFO"] == "/clock":
        clock[0] = json.loads(body)
    elif body:
        db.docs = {path: {k: decode(v) for k, v in fields.items()} for path, fields in json.loads(body).items()}
    start_response("200 OK", [])
    plain = getattr(db, "docs", {})
    return [json.dumps(plain, default=lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")).encode()]


def app(environ, start_response):
    return apps.get(environ["SERVER_PORT"], control)(environ, start_response)
