# Image pilot release and incident procedure

The program in this folder has no photo code. The steps below that name Python
files describe the first design of the pilot, whose code is in commit `969afe5f`.
They are kept as requirements for any program that would open it.

**Current decision: closed.** Continue image-free reporting. A pending application,
a working SafeSearch call or a passing test cannot open the pilot. No safety responder
has been designated in this repository. Keep names, escalation contacts, case records,
partner documents and credentials in their restricted systems.

## Approval record required before intake

The operator, qualified child-safety lead, privacy or legal lead and infrastructure
owner must sign a private release record. Record the deployment digest, policy revision,
responsible people and backups, secure paging channel, escalation deadlines, testing
date, next review date, geographical scope, applicable law, training status, and
emergency shutdown and evidence-handling drill results. Verify coverage while the
service accepts images. If coverage lapses or Google declines the application, keep
the image service closed.

1. Obtain written Google partner approval and the current model, region, security,
   data-handling and error contracts. [Google's partner toolkit](https://protectingchildren.google/tools-for-partners/)
   describes Content Safety classification for new material and CSAI Match for video.
   This design assumes no known-image match service. [Vision SafeSearch](https://cloud.google.com/vision/docs/detecting-safe-search)
   supplies general signals. Neither automated classification nor human review can
   guarantee discovery of all unlawful material.
2. Have qualified counsel decide provider status, jurisdiction, reporting obligations,
   required preservation, permitted access, incident records, privacy notices and data
   deletion exceptions. Set up the appropriate secure reporting channels in advance.
   Arrange a separate restricted Google project with its own trusted administrators,
   access reviews, alerting, audited case records and policy-controlled evidence holds.
   Never grant access to the everyday reviewer, Darkroom, developers or coding agents.
3. Have qualified safety staff implement the partner adapter against the actual
   documentation. Map partner responses explicitly. A timeout, missing field, stale
   result, unrecognized outcome or unavailable service must block admission. Do not
   manufacture a clear response or use a general-purpose generative model. Validate
   a durable, restricted handoff and a fail-safe outage path for suspected cases.
   Test what happens when a response is lost or an incident receiver cannot acknowledge.
   Resolve preservation of required original data before release. The current in-memory
   pipeline and test callback alone cannot perform this duty.
4. Approve the US adult creator attestation and territory control with counsel.
   The current form checks the contributor's declaration. It does not prove residence,
   age, creation, permission or ownership. If independent verification is required,
   keep the pilot off until approved controls exist. Require clear terms and consent on
   each file. Exclude children, third-party downloads, screenshots of others' work,
   documents, sensitive information, private or intimate images, explicit or disturbing
   material, and unlawful content. Update Apple's live privacy disclosures before any
   corresponding collection begins.
5. Staff the review queue, agree on independent evidence standards and confirm the
   limits below. Rehearse an erroneous approval, a missed safety issue, a withdrawal
   racing upload or approval, a service outage, an expiring item and a lost deletion
   response. Require a fresh sign-off after a screening or policy change.

## Isolation and deployment checklist

Bootstrap in a separate Google staging project with generated fixtures. Use the pinned
container digest and independent service accounts. Run tests through the network edge.
Use private buckets with uniform bucket-level access, enforced public access prevention,
no versioning, no soft delete, no public links or shared caches. Check actual policies
including [soft delete](https://docs.cloud.google.com/storage/docs/soft-delete) and
inherited grants. Exclude candidate and approved data from unrelated backups, mirroring,
request logs, error payloads, debug traces and crash reports. Keep audit records protected.

| Role | Allowed work |
| --- | --- |
| Public intake | Validate caps, sanitize in memory, invoke screening, hand off incidents, replay cleared images, create pending objects and handle withdrawals. Never read approved objects. |
| Screening responder | Isolated case handling under the safety lead. No connection from the review or training services. |
| Reviewer | IAP-protected dashboard, pending review and promotion. Never serve approved media via reviewer routes. |
| Expiration job | Read expiration state, transact revocations and delete obsolete objects. Needs neither secret nor media read permission. |
| Export | Read ledger and approved objects only. Keep the service IAM-only. Give Darkroom no bucket or database credentials. |

Use `PROJECT-tintype-misses-pending` and `PROJECT-tintype-misses-approved` in
`us-central1`. Scope object grants to each bucket. Restrict creation to write-once
operations. Use 30-day and 730-day object deletion lifecycle rules as backstops.
Ledger expiry is measured from intake, including review, and enforced on reads and
exports. A copied object has a later creation date. Lifecycle alone cannot meet the
retention deadline.

- Run `python app.py` as a Cloud Run Job with `ROLE=sweep` and
  `GOOGLE_CLOUD_PROJECT`. Schedule hourly via Cloud Scheduler with a dedicated job
  invoker. Alert on every missed run or failed cleanup, an overdue item, a lingering
  copy or a counter mismatch. Reconcile orphaned objects against the ledger using an
  authorized metadata-only process. Pause if deletion falls behind. Test interruption
  after each storage operation and during withdrawal. Use a separate process for
  legally preserved evidence.
- Set the reviewer service to `ROLE=review`, `GOOGLE_CLOUD_PROJECT`, the exact HTTPS
  `REVIEW_ORIGIN`, private `REVIEWER_EMAIL` for Aaron and
  `IAP_AUDIENCE=/projects/NUMBER/locations/us-central1/services/tintype-misses-review`.
  Follow [Cloud Run IAP setup](https://docs.cloud.google.com/run/docs/securing/identity-aware-proxy-cloud-run),
  including OAuth configuration for an individual account outside an organization.
  Require IAP, give invocation to its service agent, and grant only the verified owner
  `roles/iap.httpsResourceAccessor` on this service. Enforce MFA. Check
  [signed assertions](https://docs.cloud.google.com/iap/docs/signed-headers-howto),
  issuer, audience, subject and email on every route. Test an anonymous browser, a
  second account, main service URL, tagged revision, a forged header, wrong origin,
  missing custom header and the owner's session. Prevent asset and photo caching.
- Deploy authenticated, pinned Rust detector revisions on Google Cloud Run with
  traffic fixed to each approved model. Use a Google identity token with the correct
  [service audience](https://docs.cloud.google.com/run/docs/authenticating/service-to-service)
  and a separate Secret Manager token for the Rust API. Bind `images.replay` to this
  trusted map. Never accept a user-provided URL. Compare health version, standard
  profile and verdict. Validate color conversion, JPEG orientation, full resolution
  and score differences against the relevant client using benign golden files.
- Run pilot requests at concurrency one initially. Measure worst-case decode, memory,
  provider byte limits, identity renewal and end-to-end time. Set memory and bounded
  timeouts accordingly. Test 100 attempts per UTC day, three per network, concurrent
  queue reservations up to 500 and crashes during screening. Ensure both services see
  the same sanitized bytes before replay or persistence. Reject on either failure.
  The default small feedback-only container is sized for JSON.
- Keep the factory stop in place until the reviewed change binds real providers,
  verifies incident readiness, enforces current consent, applies health checks and
  enables an independent emergency cutoff. Exercise that cutoff before launch.
  Never place a simulated specialist or sample credentials in a release.

## Responding to an incident

1. **Contain.** A flagged upload goes only to the restricted responder. Stop ordinary
   processing before replay, queueing, indexing or training. For an unexpected concern
   during review or after approval, close the viewer, stop intake and access to affected
   review and export routes, and notify the safety lead immediately through the
   designated private channel. Share a case reference only. Do not investigate by
   viewing again, downloading, screenshotting, forwarding, emailing or attaching data
   to a ticket, support request, model prompt or repository. Do not use routine reject
   or delete on potential evidence. Follow the lead's emergency protocol for imminent
   danger.
2. **Escalate and preserve.** The qualified responder acknowledges the incident,
   secures any legally required material in the separate evidence environment and
   records access, chain of custody, timestamps, reporting status and deadlines. The
   responder directs containment of any accidental copies and reconciles legal holds
   with pending withdrawals or scheduled deletion. Stop affected jobs and quarantine
   model artifacts for lineage review. No automated deletion may override a legal hold.
3. **Report.** Obtain a jurisdiction-specific decision promptly. Under
   [18 USC `2258A](https://uscode.house.gov/us/usc/119-134/t18/s2258A/), a covered
   provider with the specified actual knowledge must report qualifying apparent
   violations to NCMEC's CyberTipline as soon as reasonably possible. Subsection (h)
   addresses one year of secure preservation from submission, including applicable
   related material. Counsel must verify current scope, any additional requirements
   and lawful disposition. Do not wait for a routine review meeting or assume Google
   made a required report for Tintype.
4. **Recover.** The safety lead verifies reporting and preservation, revocation across
   exports and working copies, root-cause fixes and safe reactivation with synthetic
   fixtures. Document residual risk, who authorized reopening and when holds must be
   reviewed. Permanently exclude prohibited, suspect or unresolved cases from the
   dataset. The release decision stays closed if any step is incomplete.

## Everyday curation after release

Only the owner may review screened candidates. Reject ordinary unsupported labels.
Require independent evidence of the claimed origin and adequate rights before approval.
Treat uncertain safety as an incident. Treat an appearance, a high score, a plausible
generator name or a contributor assertion alone as insufficient evidence. Keep similar
versions together. Do not approve partial edits for binary training. Recheck protected
benchmark overlaps, live authorization, file digests, expiry and holdout separation on
every launch. Use no real submissions in tests, screenshots, demonstrations or public
releases.
