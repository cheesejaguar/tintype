# Operating Tintype Misses

The website and the iPhone app send a small JSON report when someone disagrees
with a result. This program counts those reports. It keeps daily totals and
discards the reports. Aaron Cohen (Tintype) handles privacy requests at
[support@tzel.ai](mailto:support@tzel.ai). See the
[data contract](../docs/CONTRIBUTIONS.md) and the [safety procedure](SAFETY.md).

It is a crate of its own, outside the detector's, so installing Tintype brings
in none of it. One container runs as two Cloud Run services:

| `ROLE` | Who may call | What it does |
| --- | --- | --- |
| `public` | Anyone; from a browser, only the website | Counts corrections and comparisons |
| `export` | The owner's Google identity | Returns signed totals for Darkroom |

**Photos are closed.** There is no code here to accept, screen, review or store
one. An upload gets 503 without being read, and the program refuses to start if
`IMAGES_ENABLED` is anything but `false`. Opening a photo pilot needs the steps
in [SAFETY.md](SAFETY.md) and a new program.

## API

`GET /v1/misses/config` returns `feedback_enabled`, `prelabel_enabled`,
`comparison_enabled`, `images_enabled`, `consent_version`, `max_bytes` and
`max_pixels`. Clients ask only when the person opens the form.

`POST /v1/misses` takes a correction, up to 2,048 bytes of JSON:

```json
{"id":"59de6c2a8a9f4e9381ee5fee1c0785c4","platform":"web","model":"0.6.0","score":0.095,"verdict":"real","label":"ai","generator":"flux"}
```

- `id` is 128 fresh random bits in lowercase hex. Reuse it only to retry the
  same report.
- `label` is `real`, `ai` or `edited`, and differs from `verdict`. On iOS a score
  from 0.4 to 0.6 is `inconclusive`. `generator` goes only with the label `ai`.
- `views`, `jpeg_quality`, `second_opinion` and `downsampled` are optional. On
  iOS, `declared_before_scan` may be `true` if the person named the source first.
- Unknown and repeated fields are refused. [src/policy.rs](src/policy.rs) is the
  full list.

`POST /v1/misses/comparisons` takes exactly five strings from iOS: two copies of
one picture got opposite answers.

```json
{"id":"bbc67325b5fe4491a58c46e8f2900edf","platform":"ios","model":"0.6.0","transform":"resize","direction":"ai_to_real"}
```

Both answer 202 with `id` and `received: true`, the same for a retry. That
acknowledges the request, nothing more. Other answers: 400, 413 and 415 for a bad
request, 409 for an ID already used by another kind of report, 429 with
`Retry-After` over quota, and 503 when unavailable.

`POST /v1/misses/{id}/delete` with `{"token":"…"}` withdraws a photo, and works
while reports are paused. There are no photos, so it answers 204, as it does for
unknown IDs and wrong keys. If the database still lists a photo under that key, it
answers 503 instead, so that nobody is told a photo is gone when it is not.

`GET /internal/misses/stats` on the export service returns `issued_at` and
`stats`. `X-Misses-Signature` is the lowercase HMAC-SHA256 of the exact response
bytes. Counts describe claims. They are not an accuracy estimate.

## What is stored

Firestore, in the database `tintype-misses`:

| Document | Holds | Kept |
| --- | --- | --- |
| `days/{date}` | Totals by error type, model, generator and comparison | Always |
| `usage/{date}` | The day's number of reports, up to 2,000 | Two days |
| `networks/{key}` | One network's number of reports, up to 30 a day | Two days |
| `tickets/{key}` | That a report ID was used | Two days |

A network key is a keyed hash of the date and the sender's /24 or /64. A ticket
key is a keyed hash of the report ID. Both use `NETWORK_SECRET`. One transaction
writes all four documents, so a report counts once however often it arrives. A
[TTL policy](https://docs.cloud.google.com/firestore/native/docs/ttl) deletes the
last three some time after they expire.

The service trusts only the last address in `X-Forwarded-For`, the one Cloud Run
adds. Check that again before putting a load balancer in front.

The log gets fixed sentences: what failed and an HTTP status. It never gets a
body, token, address, ID or a provider's error text.

**Why REST.** Google publishes no Firestore crate for Rust. The maintained
community one, `firestore`, speaks gRPC and brings about 200 crates. The five REST
calls used here need an HTTP client that Tintype already uses, so they are written
out in [src/firestore.rs](src/firestore.rs), with tokens from the metadata server.

## Test

```sh
cargo +stable test
```

The tests run the program against an in-memory Firestore that detects conflicts
and fails on cue. Nothing leaves the machine.

`contract/` compares this program with the Python release it replaces.
`MISSES_PYTHON` must hold the release that has `/comparisons`; commit `969afe5f`
is the one before it. Use a fresh Python 3.12 environment with its
`requirements.txt` and `pytest`. Delete the folder and `examples/contract.rs` once
the Python release is gone.

```sh
cargo +stable build --release --example contract
MISSES_PYTHON=/path/to/python/misses DARKROOM_CHECKOUT=/path/to/darkroom \
  CONTRACT_LOG=/tmp/contract.log python -m pytest contract
```

### Differences from the Python release

- The export service has no `/internal/misses/export` or `/image/{id}`. Darkroom
  asks for them only with its private photo volume on.
- Deleting a photo the database still lists answers 503, as described above.
- `IMAGES_ENABLED` set to `TRUE`, `1` or the like stops the program too. Python
  checked only for `true`.
- A body over 2,048 bytes sent in chunks gets 413. Python read the first 2,048
  bytes and ignored the rest.
- JSON must be UTF-8 without a byte order mark. Python also read UTF-16 and UTF-32.
- Paths must be exact. Python also took percent-encoded spellings, redirected
  doubled slashes, and answered `OPTIONS` on the export service.
- An IPv6 address with a zone, such as `fe80::1%eth0`, gets 503. Cloud Run sends
  none.

No client relies on any of these.

## Deploy a new installation

You need gcloud, a Google project with Cloud Run, Cloud Build, Artifact Registry,
Firestore, Secret Manager, IAM and Logging on, and an Artifact Registry repository
`tintype` in `us-central1`. Set `PROJECT` and a unique `TAG`. From `misses/`:

```sh
gcloud meta list-files-for-upload   # Dockerfile, Cargo.toml, Cargo.lock and src/
bash setup-feedback.sh "$PROJECT"
bash deploy.sh "$PROJECT" "$TAG"
bash deploy-export.sh "$PROJECT" "$DIGEST"   # the sha256:… that deploy.sh printed
```

Setup creates the database, its TTL policies, a service account limited to that
database, the network secret and a log exclusion that keeps callers' addresses out
of request logs. Check any other log sinks and inherited IAM grants. Both services
start closed to anonymous callers. Test first, then open the public one only:

```sh
gcloud run services add-iam-policy-binding tintype-misses --project="$PROJECT" \
  --region=us-central1 --member=allUsers --role=roles/run.invoker
```

Give the controller identity permission to invoke `tintype-misses-export` and to
read `tintype-misses-export-hmac`, and nothing else. An anonymous call to the
export service must get 401 or 403. In Darkroom set `[misses] enabled = true` and
`private_volume = false`, then run `bin/dr misses stats`.

| Setting | Role | Value |
| --- | --- | --- |
| `ROLE` | both | `public` or `export` |
| `GOOGLE_CLOUD_PROJECT` | both | The project ID |
| `SITE_ORIGIN` | public | The website's origin, exact |
| `NETWORK_SECRET` | public | 64 hex digits, from Secret Manager |
| `FEEDBACK_ENABLED` | public | `true` to accept reports |
| `IMAGES_ENABLED` | public | `false` |
| `EXPORT_SECRET` | export | 64 hex digits, from Secret Manager |

Changing `NETWORK_SECRET` starts the quotas again and forgets which reports were
counted. Do it when nobody is retrying.

## Replace the running release

Do not run `deploy.sh` on a live installation: it closes the service to the public.
Releases share the database, so two can run side by side and a report retried
across them still counts once. This holds for the Python release too.

1. **Rehearse** in a separate, empty Google project with the steps above. Send one
   made-up correction twice and one comparison. The export must show one of each.
   This is the only step that proves writes against the real Firestore.
2. **Note the way back.** Save the revision now serving each service:

   ```sh
   for s in tintype-misses tintype-misses-export; do
     gcloud run services describe $s --project="$PROJECT" --region=us-central1 \
       --format='value(metadata.name,status.traffic)'
   done
   ```

   Also save the answer to `GET /v1/misses/config`. It must hold the seven fields
   listed under [API](#api), `images_enabled: false` and the consent version
   `2026-12-12`. Stop if anything differs or the service runs with
   `IMAGES_ENABLED=true`. The running release then does more than this one, such
   as take photos, and this one cannot replace it.
3. **Stage** the new release beside the old one, with no traffic:
   `bash stage.sh "$PROJECT" "$TAG"`. It prints a `next` address for each service.
4. **Check** the `next` addresses. None of these write anything:
   - `/v1/misses/config` matches the saved copy, byte for byte.
   - A correction with a wrong field gets 400, and a multipart one gets 503.
   - Deleting a random ID with a random key gets 204. That reads Firestore, so it
     proves the new release's identity and access. A 503 means stop.
   - With an identity token, `/internal/misses/stats` at the `next` address of the
     export service has the same `stats` as the old one.
5. **Switch the export**, then run `bin/dr misses stats`:

   ```sh
   gcloud run services update-traffic tintype-misses-export --project="$PROJECT" \
     --region=us-central1 --to-tags=next=100
   ```

6. **Switch the public service** with the same command for `tintype-misses`. The
   old release finishes the requests it already has.
7. **Watch** 5xx rates and the log for `Misses service unavailable`. Totals must
   never go down.
8. **Finish** after a few quiet days: `update-traffic --remove-tags=next` on both.
   Keep the old revision until then.

**To go back** at any point, send traffic to the saved revision. Nothing needs
undoing in the database, and reports counted by either release stay counted:

```sh
gcloud run services update-traffic tintype-misses --project="$PROJECT" \
  --region=us-central1 --to-revisions="$OLD_REVISION=100"
```

Before a detector release, add its version to `MODELS` in
[src/policy.rs](src/policy.rs) and deploy that before its clients ship.

## Monitor and stop

Watch request rates, 429 and 5xx answers, TTL backlog, the age of the export,
secret access and billing. Review service IAM after every change. An export that
answers without authentication is an incident: remove its invokers at once.

To pause reports and keep withdrawal working:

```sh
gcloud run services update tintype-misses --project="$PROJECT" --region=us-central1 \
  --update-env-vars=FEEDBACK_ENABLED=false
gcloud run services update-traffic tintype-misses --project="$PROJECT" \
  --region=us-central1 --to-latest
```

Check that `/v1/misses/config` says `feedback_enabled: false` and that no tagged
address still accepts reports.

## Cost

Both services scale to zero. The target is under $15 a month. The quotas limit
accepted reports, not requests, so set a billing alert.
[Cloud Run](https://cloud.google.com/run/pricing), builds, the registry, logs,
secrets and egress are metered, and a
[named Firestore database](https://cloud.google.com/firestore/pricing) has no free
quota. A report costs four reads and four writes.
