# Jura Trace 1.3.0 and Tintype v0.6.0 on the Apple M6

December 19, 2026 Pacific. Each pass covered the same 2,000 photos and followed a separate 100-photo warm-up. Times below are milliseconds per input. The last column counts completed answers in each pass.

| Detector | Round 1 | Round 2 | Round 3 | Median | Photos/s | Answered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Tintype v0.6.0 | 1.684 | 1.681 | 1.667 | 1.681 | 594.87 | 2,000 / 2,000 |
| Jura Trace 1.3.0 | 413.420 | 422.029 | 421.472 | 421.472 | 2.37 | 1,999 / 2,000 |

Tintype was faster in all three rounds. Even its slowest pass finished ahead of the other detector’s fastest pass. Use the paired Tintype control in this table to compare the two detectors. Its median was 0.8% above the original 1.667 ms. That is within the 10% drift threshold. The leaderboard keeps the original Tintype result.

## Why a new series

The [earlier attempt](../consistency/RESULT.md) stopped when the archived responses did not match. It contributed no timings here. The [registered retry](PROTOCOL.md) distinguishes a decision change from a previously missing answer. All 1,996 complete decisions matched at every position in all three rounds. Of the four unanswered inputs in the archive, 3 received a negative answer and 1 remained unanswered in every round. No previously missing input produced a positive flag. Each of the 100 warm-up decisions also matched its archived value in every run. The [open accuracy result](../../../jura-trace/RESULT.md) remains unchanged.

All three measured response sequences, including missing answers, were identical. The 2,000-input denominator includes any incomplete responses and repeated content. Start-up, model loading, image decoding and shutdown count. Jura used its signed application in deep mode with two parallel services and at most 250 requests per service start. Both the client and the services ran locally with outbound connections restricted to the same Mac. The control ran in the released batch mode with its bundled second opinion. Timing includes all client and service launches. A client-only memory figure would omit the services, so the Jura peak memory cell stays blank.

## Checks

The [early start](AFTER-BACKUP.md) followed a successful overnight backup and reattachment of the drive. The whole drive was reserved for the run. An earlier start request stopped at the clock check before collecting any times. The successful run began at load 2.19, 0% GPU activity, 0.03 MB/s of network traffic and 0.36 MB/s of disk traffic.

The paused job `mp1-open-52` stayed frozen and could retain memory. The other two jobs recorded in the [previous comparison](../../simlbr/RESULT.md) had already ended. The runner waited for GPU activity to fall on six checks. All six measured passes started at 0% GPU activity. The load limit of 3 applies at startup. Load before individual passes ranged from 2.62 to 5.48.

The comparison reserved all six CPU slots and the GPU. A review of scheduler events found no overlap with a backup, active local jobs, MacBook work or bulk transfers. Tintype ran first in rounds 1 and 3. Jura ran first in round 2.

The [six public passes](matched.tsv) include the load and GPU activity before each measurement. The ordered response checks, coverage counts, times and comparison were independently reconstructed from the archived decisions, private answer vectors and job records. The original controller verified the open roster, all 2,100 file digests, app signature and pinned builds before the run. No individual answers or photo paths are published.

The measured runner had SHA-256 `df55140b47732160f1cedcbbd42fbc35271351d2b2a7e1337531052c4b40093e`. The archived backup check had SHA-256 `d74d0cd34db4675b2b97f49c6ed249bf781f841fe55807c3eb9945516842bcd2`. In the public copy, the backup directory comes from `TT_BACKUP_ROOT` to keep the local path private. The runner pins this copy of the check. The mount test supplies a fictitious directory. The measurement logic is unchanged.

The [standard exporter](../../review.py) produced the public table. It records the count of competing processes reported by the quiet check. Each pass began after that count reached zero. All timing, load, coverage and memory fields match the original records.
