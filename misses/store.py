"""Google storage boundary. All writes to the ledger are Firestore transactions."""
import hashlib
import hmac
from datetime import datetime, timezone

from google.api_core.exceptions import NotFound
from google.cloud import firestore, storage
from google.cloud.firestore_v1.base_query import FieldFilter

from policy import (DAY, PENDING_LIMIT, PENDING_DAYS, KEEP_DAYS, IMAGE_LIMIT, NETWORK_LIMIT,
                    ID, Refused, day, increment, record, require, split, hashed)


class GoogleLedger:
    def __init__(self, project):
        self.db = firestore.Client(project=project, database="tintype-misses")

    def get(self, key):
        return self.db.document(key).get().to_dict()

    def scan(self, name, *filters):
        q = self.db.collection(name)
        for field, op, value in filters:
            q = q.where(filter=FieldFilter(field, op, value))
        for snap in q.stream():
            yield snap.id, snap.to_dict()

    def atomic(self, fn):
        @firestore.transactional
        def run(tx):
            def read(key):
                return self.db.document(key).get(transaction=tx).to_dict()

            def write(key, value):
                doc = self.db.document(key)
                if value is None:
                    tx.delete(doc)
                else:
                    tx.set(doc, value)
            return fn(read, write)
        return run(self.db.transaction())


class GoogleMedia:
    def __init__(self, project):
        client = storage.Client(project=project)
        self.buckets = {name: client.bucket(project + "-tintype-misses-" + name)
                        for name in ("pending", "approved")}

    def put(self, bucket, key, data):
        blob = self.buckets[bucket].blob(key)
        blob.cache_control = "private, no-store"
        blob.upload_from_string(data, content_type="application/octet-stream",
                                if_generation_match=0, timeout=30)

    def read(self, bucket, key):
        return self.buckets[bucket].blob(key).download_as_bytes(timeout=30)

    def remove(self, bucket, key):
        try:
            self.buckets[bucket].blob(key).delete(timeout=30)
        except NotFound:
            pass


def band_keys(fingerprint):
    # With at most six bits different, at least one of seven bands is identical.
    n = int(fingerprint, 16)
    return [f"bands/{i}-{(n >> (9*i)) & (1023 if i == 6 else 511)}" for i in range(7)]


def neighbors(get, fingerprint):
    bands = {key: get(key) or {} for key in band_keys(fingerprint)}
    n = int(fingerprint, 16)
    close = {key: v for b in bands.values() for key, v in b.items()
             if (int(v["dhash"], 16) ^ n).bit_count() <= 6}
    return bands, close


def expiry(now):
    return datetime.fromtimestamp(now + 2*DAY, timezone.utc)


class Misses:
    def __init__(self, ledger, media, key):
        self.db, self.media, self.key = ledger, media, key

    def reserve(self, now, network, data, digest=None):
        """Spend an attempt before calling a paid service. Flag-only requests end here."""
        image = digest is not None
        today, ident = day(now), data["id"]
        receipt = "tickets/" + hashed(self.key, ident)
        quota = "networks/" + network
        usage = "usage/" + today
        def transaction(get, put):
            previous = get(receipt)
            if previous:
                require(previous.get("image") == image and previous.get("digest") == digest, 409)
                require(previous["status"] == "done", 409)
                return False
            count = get(quota) or {"expires": expiry(now)}
            total = get(usage) or {"expires": expiry(now)}
            kind = "images" if image else "flags"
            require(count.get(kind, 0) < (NETWORK_LIMIT if image else 30) and
                    total.get(kind, 0) < (IMAGE_LIMIT if image else 2000), 429)
            for item in (count, total):
                increment(item, kind)
            if image:
                capacity = get("limits/queue") or {"pending": 0}
                require(capacity["pending"] < PENDING_LIMIT, 429)
                require(get("items/" + ident) is None, 409)
                increment(capacity, "pending")
                put("limits/queue", capacity)
                put("items/" + ident, {"status": "screening", "digest": digest, "receipt": receipt,
                                       "expires": now + 900, "id": ident})
            else:
                stats = get("days/" + today) or {}
                record(stats, data, False)
                put("days/" + today, stats)
            put(usage, total)
            put(quota, count)
            put(receipt, {"image": image, "digest": digest, "expires": expiry(now),
                          "status": "processing" if image else "done"})
            return True
        return self.db.atomic(transaction)

    def admit(self, now, data, meta, score):
        ident = data["id"]
        ticket = "tickets/" + hashed(self.key, ident)
        def transaction(get, put):
            current = get("items/" + ident)
            require(current and current["status"] == "screening" and current["expires"] > now, 409)
            reservation = get(ticket)
            require(reservation and reservation["status"] == "processing", 409)
            stats = get("days/" + day(now)) or {}
            bands, close = neighbors(get, meta["dhash"])
            groups = {v["group"] for v in close.values()}
            # Ambiguous cluster joins and conflicting labels never reach an export.
            if len(groups) > 1 or any(v["label"] != data["label"] or v["sha256"] == meta["sha256"]
                                      for v in close.values()):
                return False
            group = next(iter(groups), meta["sha256"][:32])
            item = dict(current, **data, **meta, score_replayed=score, group=group,
                        status="pending", related=len(close), submitted=now,
                        expires=now + PENDING_DAYS*DAY, screened=True)
            record(stats, data, True)
            for path, band in bands.items():
                # Avoid Firestore's per-document bound even for hash floods.
                require(len(band) < 2000, 429)
                band[ident] = {k: item[k] for k in ("dhash", "group", "label", "sha256")}
                put(path, band)
            put("days/" + day(now), stats)
            put("items/" + ident, item)
            put(ticket, dict(reservation, status="done"))
            return True
        return self.db.atomic(transaction)

    def erase(self, ident, now, *, digest=None, reason="withdrawn", tombstone=True):
        require(ID.fullmatch(ident))
        path = "items/" + ident
        def transaction(get, put):
            item = get(path)
            if not item:
                # Deletion may arrive while a slow POST is still in transit.
                if tombstone and digest:
                    ticket = "tickets/" + hashed(self.key, ident)
                    if not get(ticket):
                        put(ticket, {"image": True, "status": "cancelled", "digest": digest,
                                     "expires": expiry(now)})
                return False
            if digest and not hmac.compare_digest(digest, item["digest"]):
                return False
            if item["status"] == "deleting":
                return True
            if reason == "expired" and item["expires"] > now:
                return False
            if reason == "failed" and item["status"] != "screening":
                return False
            if reason == "rejected":
                require(item["status"] == "pending", 409)
            capacity = get("limits/queue")
            stats = get("days/" + day(now)) or {}
            bands = {k: get(k) for k in band_keys(item["dhash"])} if "dhash" in item else {}
            for key, band in bands.items():
                if band:
                    band.pop(ident, None)
                    put(key, band or None)
            if item["status"] in ("screening", "pending"):
                capacity["pending"] -= 1
                put("limits/queue", capacity)
            if reason == "rejected":
                increment(stats, "rejected")
                put("days/" + day(now), stats)
            put(path, {"status": "deleting", "expires": now, "digest": item["digest"]})
            # The review and sweep roles never need the intake HMAC key.
            put(item["receipt"], {"image": True, "status": "cancelled", "digest": item["digest"],
                                  "expires": expiry(now)})
            return True
        if self.db.atomic(transaction):
            # Deny future access first. The sweeper can resume failed object deletions.
            for bucket in ("pending", "approved"):
                self.media.remove(bucket, ident)
            def finish(get, put):
                if (get(path) or {}).get("status") == "deleting":
                    put(path, None)
            self.db.atomic(finish)

    def read(self, ident, status, now):
        require(ID.fullmatch(ident), 404)
        item = self.db.get("items/" + ident)
        require(item and item["status"] == status and item["expires"] > now
                and item.get("screened") is True, 404)
        raw = self.media.read(status, ident)
        require(hashlib.sha256(raw).hexdigest() == item["sha256"], 503)
        return item, raw

    def approve(self, ident, now, evidence):
        require(evidence in ("verified-camera", "verified-generator", "verified-source"))
        item, raw = self.read(ident, "pending", now)
        require(evidence == "verified-source" or evidence ==
                ("verified-camera" if item["label"] == "real" else "verified-generator"))
        from google.api_core.exceptions import PreconditionFailed
        try:
            self.media.put("approved", ident, raw)
        except PreconditionFailed:
            # A previous attempt may have copied the object before its transaction failed.
            require(self.media.read("approved", ident) == raw, 409)
        def transaction(get, put):
            row = get("items/" + ident)
            require(row == item and row["expires"] > now, 409)
            stats = get("days/" + day(now)) or {}
            capacity = get("limits/queue")
            capacity["pending"] -= 1
            increment(stats, "approved")
            put("limits/queue", capacity)
            put("days/" + day(now), stats)
            put("items/" + ident, dict(row, status="approved", evidence=evidence, cleanup=True,
                                      reviewed=now, expires=row["submitted"] + KEEP_DAYS*DAY))
        try:
            self.db.atomic(transaction)
        except Exception:
            if (self.db.get("items/" + ident) or {}).get("status") != "approved":
                self.media.remove("approved", ident)
            raise
        self.cleanup_pending(ident)

    def cleanup_pending(self, ident):
        # A crash after approval must not leave a second copy in the review bucket.
        self.media.remove("pending", ident)
        def finish(get, put):
            row = get("items/" + ident)
            if row and row.get("cleanup") and row["status"] == "approved":
                del row["cleanup"]
                put("items/" + ident, row)
        self.db.atomic(finish)

    def sweep(self, now):
        for ident, _ in list(self.db.scan("items", ("expires", "<=", now))):
            self.erase(ident, now, reason="expired")
        for ident, _ in list(self.db.scan("items", ("cleanup", "==", True))):
            self.cleanup_pending(ident)

    def stats(self):
        output = {"days": [], "generators": {}, "models": {},
                  "pending": (self.db.get("limits/queue") or {}).get("pending", 0)}
        def add(target, entries):
            for key, value in entries.items():
                target[key] = target.get(key, 0) + value
        for date, counts in sorted(self.db.scan("days")):
            daily = {k: counts.get(k, 0) for k in ("reports", "images", "approved", "rejected",
                     "false_positives", "false_negatives", "edited", "inconclusive")}
            output["days"].append(dict(daily, date=date))
            add(output["generators"], counts.get("generators", {}))
            for version, numbers in counts.get("models", {}).items():
                model = output["models"].setdefault(version, dict(reports=0, false_positives=0,
                                                                  false_negatives=0))
                add(model, {k: numbers.get(k, 0) for k in model})
        return output

    def rows(self, now):
        rows = []
        for ident, item in self.db.scan("items", ("status", "==", "approved")):
            if item["expires"] <= now:
                continue
            require(item.get("screened") is True and item.get("evidence") and
                    item["label"] in ("ai", "real"), 503)
            rows.append(dict(id=ident, group=item["group"], label=int(item["label"] == "ai"),
                             generator=item.get("generator", "unknown") if item["label"] == "ai" else "camera",
                             sha256=item["sha256"], split=split(item["group"]), dhash=item["dhash"],
                             expires_at=item["expires"], ext=item["ext"]))
        return sorted(rows, key=lambda r: r["id"])
