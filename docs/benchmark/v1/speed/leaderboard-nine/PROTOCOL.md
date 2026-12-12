# Protocol: Mac speed of the nine published detectors without a speed row

Registered 2026-12-12, before any of these nine detectors is timed on the Mac. The user asked for these rows on 2026-12-12:
"Also, ensure we fill out the Speed benchmarks too." It follows [more-detectors](../more-detectors/PROTOCOL.md), and
everything not stated here is as there.

## Detectors

Tintype v0.6.0 as released (binary 7871ad82…, the shipped default), and nine published detectors with the code, weights,
preprocessing and cutoffs of the [open protocol](../../leaderboard-open/PROTOCOL.md): Detectra v3, Smaug, SPAI, FatFormer,
RINE, UniversalFakeDetect, the CLIP-based detector, DMImageDetection and RAIW Source Classify. SimLBR isn't included: its
backbone is awaiting access.

- **Device.** Each runs on the Apple GPU if its published code does, or can once CUDA calls go to the Apple GPU. Otherwise
  it runs on the CPU. The device is stated beside every row, and any operation that falls back to the CPU is named.
- **Settings.** The adapter's batch size, precision and loader threads are fixed in an addendum, with the code's hash,
  before the timed run. They are chosen for each detector's benefit from untimed checks on other images.
- **As released, not ported.** Tintype runs its own engine. These nine run through PyTorch or ONNX Runtime. A native port
  could be faster, as Tintype's ports of GPTTrace, Community Forensics and SwinV2 are.

## Adapter check, before the timed run

Each Mac adapter scores 48 open-split files, 24 generated and 24 real, chosen by a fixed seed from the files outside the
speed sample and its warm-up. The scores are compared with the same detector's saved scores from the 5090 PC. The report
gives the largest difference and the changed verdicts. These files already have their one registered score, so the check
changes no accuracy row. An adapter with an unexplained changed verdict isn't timed.

## Timed run

- **Files:** the same 2,000 open-split photos and 100-file warm-up as more-detectors, on a RAM disk.
- **Order:** three rounds, rotated. Each timed pass follows a warm-up pass of the same detector.
- **Time:** wall-clock seconds from process start to exit, divided by 2,000. It includes start-up, loading and decoding.
- **Idle Mac:** no training, backup, copying or other GPU work. The quiet check of more-detectors runs before every pass,
  and the load and GPU use are recorded with it.
- **Reported:** every pass, the median of three, the number of files scored, and peak memory.
- **One run,** reported as it is. If it stops on an error, the finished passes are reported, and the failed detector alone
  starts again from its first round, with the stop disclosed.
- **Ranking against Tintype** uses more-detectors' rule: "faster" only if every round beats every round.

The run needs the machine to itself, so it starts only when the coordinating session has cleared it with the user.

## On the page

The nine medians join the Apple M6 table. Tintype's row there stays the one of more-detectors, and this run's own Tintype
time is in its report. If the two Tintype medians differ by more than 10%, the page's note says so.
