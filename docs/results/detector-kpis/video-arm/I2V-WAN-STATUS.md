# PROTOCOL-I2V-WAN: run status

One dated line per milestone (PST).

- 2026-12-05 05:02. Generation finished: 1,000 training clips in
  `X:\tintype-i2v\clips-train` and 264 blind clips in `clips-blind`. The
  blind clips have been counted only, not opened.
- 2026-12-05 06:10. Amendment 4 committed (758e7bd4): gate 1 becomes a
  no-regression guard.
- 2026-12-05 06:25. Amendment 5 committed (1ecb9571): Pexels shard
  ranges, codec draws and codec weight.
- 2026-12-05 06:25. Pexels download started: `scripts\i2v_pexels.py`,
  logging to `X:\tintype-i2v\pexels.log`.
- 2026-12-05 06:30. Clip check (`i2v_prep.py check`, `X:\tintype-i2v\check.tsv`):
  all 1,060 clips have 121 frames at 24 fps and 1280×704 (either
  orientation). That is the 1,000 training clips plus the 60 pilot clips
  in `X:\tintype-i2v\clips`.
- 2026-12-05 06:40. Inventory facts:
  - The shipped video weights `A:\tintype-train\runs\tintype-video.safetensors`
    have SHA-256 `77010f7c…4881`, the same as `models/tintype-video.safetensors`.
  - The 17 shipped stores keep frames only, so they get no codec copies.
  - caseus is at 192.168.1.54. Since 05:04, `caseus.local` sometimes
    resolves to 192.168.1.46, another device, which looked like SSH
    "flapping". SSH now goes to the IP, with `HostKeyAlias=caseus.local`
    so the host key is still checked.
- 2026-12-05 06:54. Pexels download done (`X:\tintype-i2v\pexels`).
  - Training: 1,060 clips from shards 9–22.
  - Blind: 300 clips from shards 40–43.
  - No clip was dropped for overlap.
- 2026-12-05 07:14. Training frames done, 4 per clip, with no clip
  short of 4: `wani2v` has 1,060 clips and `pexelsd` 1,060.
- 2026-12-05 07:15. The codec step stopped on its first clip: a long
  side of 1,199 is odd, and libx264 yuv420p refuses it. I fixed it by
  rounding the long side down to an even number, which is amendment 5's
  "even dimensions" (`i2v_prep.py`). Rerun from the start; nothing had
  been written. The draws are in `X:\tintype-i2v\codec\codec-draws.tsv`.
- 2026-12-05 07:30. Codec copies and their frames done: 2,120 clips,
  none short of 4 frames.
- 2026-12-05 07:30. Manifests built (`i2v_manifest.py`):
  - The shipped stores give 266,605 frames, matching PROTOCOL.md.
  - V-S-I2V: 275,085 frames (label 1: 194,882; label 0: 80,203).
  - V-S-I2V-C: 393,805 frames, codec repeat r = 20 for label 1 and
    r = 8 for label 0. Codec share 0.3032 and 0.2972, both inside
    0.30 ± 0.02.
  - SHA-256: `i2v-train.rel.tsv` 690dd8f9…deb6,
    `i2v-train-c.rel.tsv` 145c3313…2e8f, `train_frames.py`
    6968f9d1…7825.
- 2026-12-05 07:31. Training started on the 5090 with
  `scripts\run_i2v_train.cmd`. It trains both arms, then runs gate-1
  scoring for both arms and for the shipped weights. The GPU was idle
  first.
  - V-S-I2V: 4,298 steps at about 650 img/s.
  - Logs: `A:\tintype-train\runs\i2v_vs.log`, `i2v_vsc.log` and
    `i2v_score.log`.
- 2026-12-05 07:58. Training and gate-1 scoring finished:
  - V-S-I2V finished 07:37, and V-S-I2V-C finished 07:44.
  - Scoring of the calibration set, GenVideo and the ComGenVid part ran for both arms and for the shipped weights.
- 2026-12-05 08:05. Gate 1 read once ([RESULT-I2V-WAN.md](RESULT-I2V-WAN.md)):
  - Both arms fail.
  - The run stops, and the blind sets stay unread.
