"""Three Cloud Run services with disjoint routes. The public role has no reader routes."""
import hmac
from io import BytesIO
import json
import os
import time

from flask import Flask, Request, Response, request, render_template, jsonify
from werkzeug.exceptions import HTTPException
from google.auth.transport.requests import Request as AuthRequest
from google.oauth2 import id_token

from images import sanitize
from policy import (CONSENT, DAY, ID, MAX_BYTES, MAX_PIXELS, PENDING_LIMIT, Refused,
                    check_token, network_key, read_json, require, validate, verdict)
from store import GoogleLedger, GoogleMedia, Misses

BASE = "/v1/misses"
PRIVATE = "/internal/misses"


class MemoryRequest(Request):
    # Werkzeug normally spools multipart files to disk after 500 KB.
    def _get_file_stream(self, *args, **kwargs):
        return BytesIO()


def check_reviewer(audience, owner):
    assertion = request.headers.get("X-Goog-IAP-JWT-Assertion")
    require(assertion and audience and owner, 403)
    try:
        claims = id_token.verify_token(
            assertion, AuthRequest(), audience=audience,
            certs_url="https://www.gstatic.com/iap/verify/public_key")
    except Exception:
        raise Refused(403) from None
    require(claims.get("iss") == "https://cloud.google.com/iap"
            and claims.get("email") == owner and claims.get("sub"), 403)


def network():
    # Direct Cloud Run ingress appends the peer. Verify again if adding a load balancer.
    forwarded = request.headers.get("X-Forwarded-For")
    return forwarded.rsplit(",", 1)[-1].strip() if forwarded else request.remote_addr


def create_app(store, *, role, origin=None, models=("0.6.0",), screening=None, rescore=None,
               reviewer=None, export_key=None, enabled=True, clock=lambda: int(time.time())):
    app = Flask(__name__, static_folder="static" if role == "review" else None)
    app.request_class = MemoryRequest
    app.config.update(MAX_CONTENT_LENGTH=MAX_BYTES + 16384, MAX_FORM_PARTS=2,
                      MAX_FORM_MEMORY_SIZE=131072)
    pilot = enabled and screening is not None and rescore is not None

    @app.errorhandler(Refused)
    @app.errorhandler(HTTPException)
    def rejection(exc):
        code = exc.status if isinstance(exc, Refused) else exc.code
        response = jsonify(error="unavailable" if code >= 500 else "request_declined")
        response.status_code = code
        if code == 429:
            response.headers["Retry-After"] = str(DAY - clock() % DAY)
        return response

    @app.errorhandler(Exception)
    def unavailable(_):
        # A provider exception can contain a submitted filename, token or image.
        app.logger.error("Misses service unavailable")
        return jsonify(error="unavailable"), 503

    @app.before_request
    def authorize():
        require(not request.query_string)
        if role == "review":
            reviewer()
            if request.method == "POST":
                require(request.headers.get("X-Tintype-Review") == "1" and
                        request.headers.get("Origin") == origin, 403)
        elif role == "public":
            require("Origin" not in request.headers or request.headers["Origin"] == origin, 403)
            if request.method == "OPTIONS":
                return "", 204
        # Export runs as a separate IAM-only service, with no anonymous invoker binding.

    @app.after_request
    def privacy(response):
        response.headers.update({
            "Cache-Control": "no-store, private",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; "
                                       "base-uri 'none'; form-action 'none'; object-src 'none'",
        })
        if role == "public" and origin and request.headers.get("Origin") == origin:
            response.headers.update({"Access-Control-Allow-Origin": origin,
                                     "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                                     "Access-Control-Allow-Headers": "Content-Type",
                                     "Access-Control-Expose-Headers": "Retry-After",
                                     "Vary": "Origin"})
        return response

    def body():
        require(request.mimetype == "application/json", 415)
        request.max_content_length = 2048
        return read_json(request.get_data(cache=False))

    def picture(ident, status):
        item, raw = store.read(ident, status, clock())
        return Response(raw, mimetype="image/jpeg" if item["ext"] == "jpg" else "image/png")

    if role == "public":
        @app.get(BASE + "/config")
        def config():
            open_queue = pilot and (store.db.get("limits/queue") or {}).get("pending", 0) < PENDING_LIMIT
            return jsonify(feedback_enabled=enabled, images_enabled=open_queue,
                           consent_version=CONSENT, max_bytes=MAX_BYTES, max_pixels=MAX_PIXELS)

        @app.post(BASE)
        def submit():
            require(enabled, 503)
            now = clock()
            image = request.mimetype == "multipart/form-data"
            if image:
                # Phase 1 rejects before multipart parsing or any scoring/storage.
                require(pilot, 503)
                require(list(request.form) == ["report"] and list(request.files) == ["image"])
                fields = read_json(request.form["report"])
                digest = check_token(fields.get("token"))
            else:
                fields, digest = body(), None
            report = validate(fields, image, models)
            ident = report["id"]
            key = network_key(store.key, now, network())
            fresh = store.reserve(now, key, report, digest)
            if fresh and image:
                try:
                    data, metadata = sanitize(request.files["image"].read(MAX_BYTES + 1))
                    keep = screening.screen(data)
                    if keep:
                        score = rescore(report["model"], data, metadata["ext"])
                        require(type(score) in (int, float) and 0 <= score <= 1, 503)
                        keep = verdict(report["platform"], score) == report["verdict"]
                    if keep:
                        store.media.put("pending", ident, data)
                        keep = store.admit(clock(), report, metadata, score)
                    if not keep:
                        store.erase(ident, clock(), reason="failed")
                except Exception:
                    # A withdrawal may race a late upload. Never leave an unreferenced object.
                    store.erase(ident, clock(), reason="failed")
                    if store.db.get("items/" + ident) is None:
                        store.media.remove("pending", ident)
                    raise
            # Intentionally do not reveal screening outcomes or duplicate status.
            return jsonify(id=ident, received=True), 202

        @app.post(BASE + "/<ident>/delete")
        def delete(ident):
            payload = body()
            require(payload.keys() == {"token"})
            store.erase(ident, clock(), digest=check_token(payload["token"]), tombstone=pilot)
            return "", 204

    elif role == "review":
        @app.get("/")
        def review():
            now = clock()
            rows = sorted((row for _, row in store.db.scan("items", ("status", "==", "pending"))
                           if row.get("screened") is True and row["expires"] > now),
                          key=lambda row: row["submitted"])
            fields = ("id", "label", "generator", "platform", "model", "score", "score_replayed",
                      "verdict", "width", "height", "source", "related", "consent_version", "creator")
            return render_template("review.html", count=len(rows),
                                   row={k: rows[0].get(k) for k in fields} if rows else None)

        @app.get("/photo/<ident>")
        def review_image(ident):
            return picture(ident, "pending")

        @app.post("/decision/<ident>")
        def decide(ident):
            action = body()
            require(ID.fullmatch(ident))
            if action.get("action") == "approve":
                require(action.keys() == {"action", "evidence", "checked"} and action["checked"] is True)
                store.approve(ident, clock(), action["evidence"])
            else:
                require(action == {"action": "reject"})
                store.erase(ident, clock(), reason="rejected")
            return "", 204

    elif role == "export":
        require(export_key and len(export_key) == 32, 503)

        @app.get(PRIVATE + "/export")
        @app.get(PRIVATE + "/stats")
        def export():
            now = clock()
            obj = dict(issued_at=now, stats=store.stats())
            if request.path.endswith("/export"):
                obj["rows"] = store.rows(now)
            data = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
            signature = hmac.digest(export_key, data, "sha256").hex()
            return Response(data, mimetype="application/json", headers={"X-Misses-Signature": signature})

        @app.get(PRIVATE + "/image/<ident>")
        def download(ident):
            return picture(ident, "approved")

    else:
        raise ValueError("Unrecognized role")
    return app


def google_store(role):
    project = os.environ["GOOGLE_CLOUD_PROJECT"]
    key = bytes.fromhex(os.environ["NETWORK_SECRET"]) if role == "public" else None
    if key is not None and len(key) != 32:
        raise ValueError("Missing network secret")
    return Misses(GoogleLedger(project), GoogleMedia(project), key)


def google_app():
    role = os.environ["ROLE"]
    app_args = {}
    if role == "public":
        app_args["origin"] = os.environ["SITE_ORIGIN"]
        app_args["enabled"] = os.environ.get("FEEDBACK_ENABLED") == "true"
        if os.environ.get("IMAGES_ENABLED") == "true":
            # This release cannot activate image ingestion, even through an env typo.
            raise RuntimeError("Specialist and restricted responder integration pending")
    if role == "review":
        audience = os.environ["IAP_AUDIENCE"]
        owner = os.environ["REVIEWER_EMAIL"]
        app_args["origin"] = os.environ["REVIEW_ORIGIN"]
        app_args["reviewer"] = lambda: check_reviewer(audience, owner)
    if role == "export":
        app_args["export_key"] = bytes.fromhex(os.environ["EXPORT_SECRET"])
    return create_app(google_store(role), role=role, **app_args)


if __name__ == "__main__":
    require(os.environ["ROLE"] == "sweep")
    google_store("sweep").sweep(int(time.time()))
