# Dataset collection and experimental protocol

## Before collecting

Obtain lecturer approval for the protocol and any AI assistance. Recruit at least ten consenting adults. Explain the consent statement, let participants decline without penalty, and use pseudonymous IDs. Keep any contact/withdrawal mapping separately from this repository. Never collect names or identity documents in the application.

Choose one physical hand per participant. For a useful impostor experiment, use the same hand side across participants (for example, all right palms). Mixed-side comparisons are invalid acquisitions rather than texture-based impostor decisions and must not inflate a recognition claim.

## Capture each person

1. Use a camera with sufficient focus/detail; start around 1280×720 or better. Show one open palm facing the camera, include fingertips and wrist, and keep the palm flat.
2. Capture three distinct enrollment photos. Lower and reposition the hand between captures. Do not create samples by copying, re-encoding, cropping or augmenting one photograph.
3. Capture one or preferably two independent validation images with modest pose/light changes. Keep changes mild enough to preserve sharpness.
4. Capture two new final-test images, preferably in a later session. Keep them sealed from algorithm/threshold decisions.
5. Inspect anatomical hand side and saved-image mirroring. Log the true capture setting; a mirrored preview alone is insufficient evidence.
6. A participant may withdraw at any time. Remove their app enrollment, all dataset files, private exports, report images and backups you control.

Use 3/2/2 captures for 70 total images from ten participants. With every probe compared against all ten templates, validation has 20 genuine and 180 impostor comparisons; final testing also has 20 genuine and 180 impostor comparisons before quality exclusions. The 3/1/2 minimum gives 10 genuine and 90 impostor validation comparisons. Report actual counts after exclusions and all invalid acquisitions.

## Storage layout

```text
private/
  dataset.csv
  dataset/
    P001/
      enroll_01.jpg
      enroll_02.jpg
      enroll_03.jpg
      validation_01.jpg
      validation_02.jpg
      test_01.jpg
      test_02.jpg
```

The manifest paths should be `dataset/P001/enroll_01.jpg`, etc. Copy the example manifest and extend it for every participant. `yes` means consent was actually obtained; do not copy the flag for a nonconsenting person. The CSV is an enrollment assertion, not an electronic consent signature.

## Freeze and evaluate

Finalize preprocessing and quality parameters before opening final test images. Run the evaluation CLI. The minimum-balanced-error criterion is fixed in the code; do not hand-pick a threshold after seeing test performance. The 50/50 fusion weight is fixed in advance. Thresholds for the individual methods are fitted separately on the same validation split for a fair ablation.

Exact decoded duplicates are checked across all splits. This is not a near-duplicate detector: manually verify capture independence, including across different resolutions/compression settings. Participant overlap across enrollment/test is intentional for closed-set one-to-one verification. Sample overlap is forbidden.

## Report results honestly

Report valid genuine and impostor counts, invalid genuine/impostor counts, FAR, FRR, accuracy, balanced accuracy, failure-to-acquire rate and end-to-end genuine reject rate. Zero denominators are `null`/not measurable. Include all three confusion matrices and both feature methods. Ordinary accuracy is affected by the impostor-heavy test balance.

The CLI measures image read, decode, detection, preprocessing, feature extraction and matching per attempt. It excludes model initialization, UI/browser overhead and database audit insertion. The app similarly excludes UI/audit write. State this boundary; do not label it total wall-clock user interaction latency.

Document at least two successful preprocessing examples and observed failures. Examples should have explicit permission for report use. Keep raw palm imagery and numerical templates out of public repositories. Only include aggregate evaluation charts in a public version, and review whether small-cohort results could identify a participant.

## Completion checklist

- Consent obtained and withdrawal route explained.
- At least 10 participants; same hand consistently recorded.
- 3 enrollment / 1-2 validation / 2 test images per participant.
- Independent captures, no augmented copies across splits.
- Settings and threshold frozen before final testing.
- Both feature approaches and fusion compared.
- Counts, invalids, confusion matrices, rates and timing scope reported.
- Two consented before/after image examples and failure analysis added.
- Demo recorded; lecturer AI policy followed.
