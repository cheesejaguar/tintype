# Tintype Misses

Aaron Cohen (Tintype) operates the reporting service. Use [support@tzel.ai](mailto:support@tzel.ai)
for privacy questions. Never include a photo, receipt key or source link in an issue or email.

## Release status

Phase 1 accepts **feedback without photos**. No images from these reports enter a dataset.
An interest form for Google's Child Safety Toolkit has been submitted. Access, integration
and incident response still need verification. The service has no code to accept a photo and
refuses to start if image collection is requested. A client-side setting cannot open intake.

The checker still processes the selected file for its ordinary web check. On iPhone,
scoring remains local. Neither client contacts Misses until the person opens the reporting
form. Opening it checks availability. Sending a correction is a separate choice.

- [Website privacy](../site/privacy.html) and [terms](../site/terms.html)
- [iPhone privacy](../site/iphone/privacy.html)
- [Source, deployment, API and testing](../misses/README.md)
- [Incident procedure and activation checklist](../misses/SAFETY.md)

## What reaches storage

The report contains the detector version, score and displayed finding, correction, platform,
optional generator and processing details. A JPEG quality estimate is useful because the
detector uses the JPEG quantization table. Corrections without photos add to daily totals by
error type, model and generator. The service discards the original report after counting it.
These counts describe claims about errors, with no independent confirmation or denominator.

An iPhone correction can also say that the person named the source before seeing the result.
A separate iPhone report says that two copies of one picture got opposite answers. It holds
the platform, detector version, kind of copy, direction of the change and a random ID, with
no score, label or picture. Both add to counts of their own, under the same limits.

The service stores a keyed digest of each random request ID for retry handling. A different
keyed digest for the network prefix changes every UTC day. These temporary records have a
two-day TTL. Expired keys have no role in later days' quotas. Physical deletion by
[Firestore TTL](https://docs.cloud.google.com/firestore/native/docs/ttl) is asynchronous.
No email, filename, link, cookie, client ID or raw address belongs in the data store.

The old demo opt-in cookie-free preference grants no permission here. The checker’s
`--contributions` option now supports deletion and expiry of historical crops only.
The old manifest builder fails closed. Keep historical deletion access separate and never
import those crops as reviewed misses.

## Future US image pilot

The only eligible image reports are decisive binary disagreements from creators in the US
who confirm they are 18 or older, have permission and agree to private training and testing.
A new explicit choice is needed for each submission. The client must be able to retain a
deletion key before sending an image. A photo can identify people even after metadata removal.
The image contribution option is unavailable for the iPhone extension, samples, links,
partial-edit reports and inconclusive results.

1. Decode the still image in memory and reject malformed, oversized, multi-frame or
   transparent inputs. Preserve full spatial resolution. Strip metadata and additional
   payloads. Apply a perfect JPEG coefficient transform where possible. Use a native-size
   RGB PNG when lossless JPEG rotation would trim edges or the input is another format.
   Fail if the resulting file exceeds the supported screening size.
2. Apply both Google screening stages to the sanitized image. Reject uncertain and unsafe
   results from normal processing. Route cases needing a specialist outside the review
   queue as described in the safety procedure.
3. Replay the sanitized file independently on the private standard Tintype detector pinned
   to the reported release. Record both scores. Drop disagreements that no longer reproduce.
   An iPhone replay is a cross-runtime check and can differ from the device.
4. Compare the canonical file SHA-256 and 64-bit difference hash. Seven hash bands find
   candidates with at most six differing bits. Reject duplicate bytes and ambiguous joins
   across existing groups or labels. Warn on related images and keep them together.
5. Only the authenticated owner reviews screened submissions. A score, appearance or
   contributor assertion alone cannot authenticate the label. Require independent evidence
   of capture, generation or source and permission. Reject uncertain cases. The review
   form records the evidence category without uploading documents or personal details.
6. Rejecting or withdrawing a submission revokes access before storage deletion. Retry
   interrupted deletions in the sweeper. Pending items expire after 30 days. Approval
   retains the item for up to 730 days **from receipt**, including review time. Required
   legal preservation is isolated. Removing a photo excludes it from future use and
   cannot undo completed training.

## Release to Darkroom

Only the authenticated export can provide candidates for the two private datasets. It
returns approved, unexpired records, source groups, digests, generator, binary label,
expiry and split. Each group is assigned by the first 32 bits of its identifier modulo
five. A zero remainder reserves it for regression. This targets 80/20 across groups and
will vary for small samples. The media stays private and cannot be redistributed.

- `misses-train-v1` is available for an explicitly declared, reviewed experiment.
- `misses-regression-v1` is for repeatable evaluation only. Exclude it from fitting,
  calibration, threshold choice and distillation. Use a registered protocol before any
  reported measurement. A correction sample cannot establish population accuracy.

Generate an authorized overlap index separately from protected evaluation sources.
Never open a blind source to build one without an approved protocol. For permitted inputs,
use the same sanitizing step as ingestion, so that canonical bytes and fingerprints match.
That step is not in the current service, which takes no photos. The difference hash
compares left > right at each position in a 9 × 8 grayscale Lanczos resize, most
significant bit first. Reject overlap as a group.
Without an approved exclusion index keep the media sync disabled.

Use the controller’s `dr misses stats` for counts. Follow the local Darkroom
`docs/MISSES.md` for the private storage, sync, pruning, comparison and launch checks.
Never copy a bucket into a training corpus. The controller must verify a current signed
export and every input digest before training. Its LAN dashboard receives aggregate data
only. No changes to the Spark corpus or existing training arms are implicit.
