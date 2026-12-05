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
