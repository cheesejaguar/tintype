# Addendum 1: adapters after the function check

Recorded 2026-12-12 at about 05:35 PST. At this point `bsf` has finished its run on the open split, and `detectra`, `raiw`
and `smaug` are running. Nobody has looked at any score of an open-split file. The changes below apply to adapters that had
not started, except the memory limits, which change no score. No detector, weight, transform, cutoff, rule or measure
changes.

- **Weight hashes recorded for files without a published one:** SPAI `spai.pth` 24159f27…, FatFormer 3b904401…,
  DMImageDetection `weights.zip` 253c524c…. Every weight with a published hash matches it.
- **`dmimage` on large photos.** The network never downsamples at its input, so a photo above about 4 megapixels needs
  more memory than the RTX 5090 has. Windows then uses the PC's memory instead of reporting an error. 478 open files are
  that large.
  - Images above 1.5 megapixels are now computed in tiles of 1,024 px that overlap by 64 px on each side and start on
    multiples of the network's stride, 8. One output cell sees 113 px, so every cell kept is the one the whole image gives.
    The score is the mean over all cells, as upstream.
  - On 12 check images that fit in memory, whole-image and 256 px-tile scores differ by at most 0.0013 in the logit. The
    GPU's default convolution precision explains a difference of that size.
  - This replaces the protocol's CPU retry for this detector.
- **`clip`'s fusion.** The repository's second network, Corvi2023, has exactly the weights of DMImageDetection's
  `Grag2021_latent`: all 320 tensors are equal. The default fusion, 1 − (1 − p)(1 − q), is therefore computed at the read
  from the `clip` and `dmimage` scores. It stays a description only.
- **Safe loading.** SPAI's checkpoint holds its configuration object. It is read as a plain dictionary under
  `weights_only=True`, so no code in the file runs. `fatformer` needed no allow-listed class beyond `argparse.Namespace`.
- **Compatibility fixes that change no arithmetic:** a stand-in for `pkg_resources`, and `scipy.ndimage.filters` under its
  old name.
- **Memory limits.** GPU adapters may use 88% of the card and then fail instead of spilling over. `detectra` and `raiw`
  stop at 4 GB, or when the PC has less than 20 GB free, and resume later.

**Function check** (100 training-store images, 50 real and 50 generated): every adapter gives finite scores in the right
direction. For the seven checked on both CPU and GPU, no decision changes, and scores differ by at most 0.017. `rine` gives
0.6% and 100% on its publisher's real and generated demo images. These images come from a store that some of these
detectors may have trained on, so their accuracy there means nothing.
