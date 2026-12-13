# Operating Tintype Misses

The website and iPhone use one reporting API. Aaron Cohen (Tintype) handles privacy
requests at [support@tzel.ai](mailto:support@tzel.ai). See the [data
contract](../docs/CONTRIBUTIONS.md) and [safety procedure](SAFETY.md).

## Production scope

The public Cloud Run revision accepts small JSON corrections. An independent Cloud Run
service gives the Darkroom controller authenticated, signed counts. Both scale to zero.
The existing GitHub Pages website links directly to the Google endpoint. The Rust demo
remains a separate Google service. Neither the checker nor a saved website preference
grants permission to retain a photo. The iPhone needs no network to score local images.

Google partner approval, the specialist adapter, restricted incident response and pilot
verification remain open. Setting `IMAGES_ENABLED=true` makes this build refuse to start.
There are no production image buckets, photo reviews or training examples from this launch.
A synthetic fixture passing unit tests does not satisfy any of the pilot release gates.

## API

`GET /v1/misses/config` returns `feedback_enabled`, `images_enabled`, `consent_version`,
`max_bytes` and `max_pixels`. Only check when the person opens the form. Keep image
consent unavailable if availability, terms version or eligibility cannot be confirmed.
Never automatically retry an image as feedback without consent.

`POST /v1/misses` accepts up to 2,048 bytes of JSON. A minimal example is

```json
{"id":"59de6c2a8a9f4e9381ee5fee1c0785c4","platform":"web","model":"0.6.0","score":0.095,"verdict":"real","label":"ai","generator":"flux"}
```

Generate a fresh random 128-bit ID encoded in lowercase hex. Reuse it for an identical
retry only. The server returns HTTP 202 with `id` and `received: true`. This acknowledges
the request, never acceptance into training. Report a different label than the prediction.
The supported labels are `real`, `ai` and `edited`. iOS can report an `inconclusive` verdict.
Optional processing fields are `views`, `jpeg_quality`, `second_opinion` and `downsampled`.
See [policy.py](policy.py) for the complete allowlist. Unknown and duplicate fields fail.
Do not add free text, URLs, fingerprints, photos or identifiers to JSON reports.

Clients handle HTTP 400/413/415 as input problems, 409 as a conflicting or unfinished
request, 429 with `Retry-After` as a quota failure and 503 as unavailable. The system counts
up to 30 image-free reports per network and 2,000 total per UTC day. It keeps aggregated
days, models, error categories and generators. Scores and individual answers are discarded.
Two-day TTL records contain attempt counters and retry data. The network key is a daily
HMAC of an IPv4 /24 or IPv6 /64. The service accepts direct Cloud Run ingress and reads the
last forwarded address. Revalidate trusted proxy handling before changing ingress. Verify
that all three TTL policies are active. [TTL deletion](https://docs.cloud.google.com/firestore/native/docs/ttl)
runs asynchronously.

Future image clients send multipart `report` and `image` parts with a new 256-bit random
hex token, `consent_version` and true `creator`, `permission` and `us_adult` attestations.
Save the token and ID locally before transmission. Only a digest of the token belongs on
the server. Send `{"token":"…"}` to `POST /v1/misses/{id}/delete` to withdraw. A 204 also
covers unknown IDs and incorrect keys to prevent lookup. Retry transport failures with
the saved key. The deletion path remains available with intake paused. An anonymous
count cannot be singled out for deletion.

## Test and deploy feedback only

Use Python 3.12, libjpeg-turbo's `jpegtran` on PATH, Node with Playwright for browser
checks, gcloud and a dedicated Google project or isolated named database. From `misses/`

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pytest
DARKROOM_CHECKOUT=/path/to/darkroom .venv/bin/python -m pytest -q
PATH="$PWD/.venv/bin:$PATH" node tests/review.cjs
node ../scripts/test-site-misses.cjs
gcloud meta list-files-for-upload
```

Set the example checkout path to the directory containing Darkroom's `bin/dr`.
Omit the variable to skip the cross-repository contract test. The suite generates
harmless fixtures in memory. The browser tests intercept network
requests. Verify the upload allowlist includes only Dockerfile, pinned dependencies,
four Python modules and review assets. Never use user data in development, test logs
or build contexts.

For a new deployment, provision Artifact Registry repository `tintype` in `us-central1`.
Enable Cloud Run, Cloud Build, Artifact Registry, Firestore, Secret Manager, IAM and
Logging. Check the authenticated account and set `PROJECT` to the reviewed project and
`TAG` to a unique release label. The scripts use the explicit project argument.

```sh
bash setup-feedback.sh "$PROJECT"
bash deploy.sh "$PROJECT" "$TAG"
```

Setup creates the named Firestore Native database, TTL policies, restricted service
account, network secret and a narrow request log exclusion. Inspect additional log sinks
and inherited IAM grants. Keep audit logging on. Never log bodies, tokens, user paths,
headers, IPs, original filenames or moderation responses. Check the Firestore database
condition on IAM bindings. Exclude backups, point-in-time recovery and data replication
to unrelated projects. Secrets are pinned to versions. Coordinate key rotation, receipt
retries and Darkroom key changes before changing a secret reference.

The first deployment is IAM-only. Test config, a synthetic correction and its retry
in staging, inspect only aggregate deltas, and confirm a dummy multipart request returns
503. Deploy the separate reader with the printed `sha256:…` image digest. Only the public
intake service may allow anonymous invocation, once the smoke tests pass.

```sh
bash deploy-export.sh "$PROJECT" "$DIGEST"
gcloud run services add-iam-policy-binding tintype-misses --project="$PROJECT" \
  --region=us-central1 --member=allUsers --role=roles/run.invoker
```

For an already public deployment, use Cloud Run revision traffic controls to stage a
candidate without changing service IAM. The bootstrap command requests private IAM.
Verify a tagged revision, migrate traffic and retain the last good digest for rollback.
On detector releases, add the validated model version to `create_app` first. Keep support
for installed clients. Test threshold boundaries, processing fields and version-specific
replay using both released runtimes before changing either client.

Grant the controller identity only invocation of `tintype-misses-export` and access to
`tintype-misses-export-hmac`. Anonymous access must return 401 or 403. The reader service
account has database-scoped read access. The HTTP boundary applies the approval filter.
Do not grant any database permissions or raw bucket access to Darkroom. Firestore server
IAM grants apply at the database level. Keep restricted evidence completely outside it.

- `GET /internal/misses/stats` returns `issued_at` and aggregate `stats`.
- `GET /internal/misses/export` also returns approved, unexpired binary `rows`.
- `GET /internal/misses/image/{id}` checks eligibility again and verifies SHA-256.

Verify `X-Misses-Signature` as lowercase HMAC-SHA256 of the exact response bytes with
the hex-decoded export secret. Enforce freshness, TLS and IAM. In the Darkroom checkout
follow `docs/MISSES.md`, set `[misses] enabled = true` and `private_volume = false`,
and run `bin/dr misses stats`. A ready dashboard with no rows is a valid initial state.
Counts describe reports, never an accuracy or prevalence estimate.

## Monitoring and shutdown

Monitor request rates, 429/5xx, Firestore contention, TTL backlog, Cloud Run instance
hours, export freshness, secret access and billing. Review service IAM after every change.
A private export that responds without proper authentication is an incident. Disable
its invocation immediately. Pause public intake while keeping withdrawal available with

```sh
gcloud run services update tintype-misses --project="$PROJECT" --region=us-central1 \
  --update-env-vars=FEEDBACK_ENABLED=false,IMAGES_ENABLED=false
```

Confirm both flags are false and all traffic serves the safe revision. Remove any older
tagged URLs that could still accept reports. For an incident during the pilot also stop
affected experiments, isolate outputs and follow [SAFETY.md](SAFETY.md).

## Cost envelope

Target less than $15 incremental monthly at the starting volume. Use project billing
alerts and review spend weekly. Quotas limit accepted traffic and screening attempts.
They cannot cap costs for all requests. [Cloud Run](https://cloud.google.com/run/pricing),
builds, registry, logging, secrets, database operations and egress are metered.
[Named Firestore databases](https://cloud.google.com/firestore/pricing) have no free quota.

Feedback-only operation incurs no per-report image storage or screening fees. At the
future limit of 3,100 images in a 31-day month, [SafeSearch](https://cloud.google.com/vision/pricing)
would cost about $3.15 if the first 1,000 units are available or $4.65 at $1.50 per
thousand across the entire batch. At 5 MiB per approved image, keeping all 73,000 possible
images at steady state would use about 356 GiB. At roughly $0.02/GiB-month for regional
[Standard storage](https://cloud.google.com/storage/pricing) that is about $7.13 per month
before operations, egress and replay. Larger files, replay compute, private downloads,
partner terms and incident handling can exceed the target. Reduce intake ahead of budget
pressure. Never drop screening or evidence protections to meet the target.
