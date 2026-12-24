# ViF-Bench read: metric definition, fixed before the download

Written 2026-11-24, after the candidate was fixed in
[RESULT-V5.md](RESULT-V5.md) and before any ViF-Bench file was
downloaded. PROTOCOL.md said the Table 1 definition would be checked
against the paper first.

## What the paper says

arXiv 2512.15693 (v1 and v2 read through a fetch tool; the table was
readable, the metric text only in summary). It reports "accuracy,
recall, and F1-score" and does not state, in the text that could be
read, which class is positive, what each generator column is computed
on, or how the Mean column is formed. From the table itself:

- The Mean column is the arithmetic mean of the generator columns
  (checked for AIGVDet, DeMamba and Skyra-RL accuracy).
- Rows such as NSG-VD (accuracy about 50, recall about 99, F1 66.5)
  and Video-LLaMA (recall 2.45, accuracy 50.9, F1 4.8) fit only if
  generated is the positive class and each column has about as many
  authentic as generated clips.
- Table 1 has 19 generator columns; reference means: Skyra-RL accuracy
  91.02, recall 88.35, F1 90.27; DeMamba 64.29, 96.66, 73.00.

So the definition below is inferred, and that is a stated limit of
the comparison.

## Definition used for the read

Generated is the positive class. For each generator g in the release:

- recall_g = share of g's clips flagged;
- the authentic side is the authentic clips paired with g if the
  release pairs them (same name or an annotation that says so);
  otherwise all authentic clips. flag_g = share of those flagged;
- accuracy_g = (recall_g + 1 − flag_g) / 2, which is plain accuracy
  when the two sides are the same size;
- F1_g from precision_g = recall_g / (recall_g + flag_g) at equal
  class sizes.

Mean = arithmetic mean over the generators in the release. If the
release has fewer or other generators than the paper's 19 columns,
that is reported and the mean is over what is there. Also reported:
AUROC and AP per generator and pooled, the raw counts, and results
without Kinetics-400 authentic clips if the release identifies them.

Systems: shipped v0.3.0 (`tintype batch --json --device cpu`, default
decision) and the candidate exactly as fixed in RESULT-V5.md. One
read. Readings as fixed in PROTOCOL.md.
