# Demonstration and viva preparation

## A 7-minute demonstration plan

| Time | Demonstrate | Explain |
|---|---|---|
| 0:00-0:40 | Overview and purpose | Educational one-to-one authentication; no liveness or production claim. |
| 0:40-1:50 | Enroll a consenting participant using 3 fresh captures | Unique pseudonymous ID, correct hand, consent, all-or-nothing quality checks, encrypted template. |
| 1:50-3:10 | Expand processing stages | Landmark crop, orientation correction, grayscale, denoising, CLAHE and normalization. Show two real before/after examples. |
| 3:10-4:00 | Genuine verification with a new capture | Claimed identity, line/LBP/fusion scores, frozen threshold and logged duration. |
| 4:00-4:45 | Another participant's palm against the first ID | Show actual impostor outcome. If falsely accepted, explain it honestly; never substitute a forced threshold to manufacture rejection. |
| 4:45-5:20 | Invalid image and unknown ID | A blank/nonhand picture, severely blurred or wrong-hand sample; show clear status/reason. |
| 5:20-6:25 | Evaluation dashboard | Validation-only threshold fitting, independent test results, FAR/FRR, trial counts and confusion matrix; compare both methods. |
| 6:25-7:00 | Audit, deletion and limitations | No raw images in DB; withdrawal; spoofing risk; short dataset; clear session images/results. |

Record the screen with your preferred recording tool after collecting data. Keep private files out of the recording and obtain permission for any palm imagery. A recording has not been produced automatically because participant samples/results are pending. The target length is 5-10 minutes.

## Viva questions and defensible answers

**What is one-to-one verification?** A person supplies an ID and one image. Only that ID's template is compared. This differs from one-to-many identification, where the system searches every identity. The evaluation generates impostor trials by deliberately claiming other identities, without changing the application workflow.

**Why landmarks?** They provide anatomical reference points for repeatable ROI placement, instead of using a fixed image-center crop. The pretrained model only locates the hand; classical processing and descriptors perform identity matching. The landmark model cannot establish a live palm or its owner.

**How is the ROI aligned?** The wrist and the index/little-finger bases determine the palm axis and width. A rectangle centered 58% from wrist to base midpoint spans 72% of measured width and 64% of measured length. Its corners map to 192×192 pixels. Estimated wrist edges complete the palm mask. This is planar normalization, not full 3D correction.

**Why two descriptors?** Line-weighted gradients summarize coarse crease orientations; LBP summarizes local intensity patterns. Their different sensitivities allow an ablation. Complementarity is a hypothesis to evaluate, not proof that fusion improves performance.

**How does LBP work?** Compare eight neighbours with a center pixel to form an 8-bit code. Codes with at most two circular transitions are uniform; 58 codes get separate bins and all nonuniform codes share a 59th bin. Histograms across 64 spatial cells are square-root transformed and normalized. This implementation retains orientation and is not rotation-invariant LBP.

**Why normalize?** Unit vectors make the dot product a cosine similarity. Square-root histograms reduce the dominance of large counts. CLAHE and percentile normalization reduce some illumination variation, but cannot recover absent detail.

**How is a template created?** Each method is extracted per enrollment sample, then mean-pooled and normalized. The app stores two encrypted vectors and exact-image hashes. It does not keep raw palm photos.

**Why not call similarity confidence?** Cosine similarity is a descriptor comparison, not a calibrated probability of identity. A score of 0.9 does not mean a 90% chance that the person is genuine.

**How is the threshold selected?** On validation probes only: sweep decision boundaries, minimize (FAR+FRR)/2, prefer smaller FAR on ties, then a higher threshold. Freeze before extracting final test features. The initial 0.944 threshold comes from a small leave-one-out development check and is explicitly exploratory.

**What do the metrics mean?** FAR = impostors accepted / valid impostor trials; FRR = genuine rejected / valid genuine trials. Accuracy = correct decisions / valid trials. Invalid acquisition is recorded separately, with failure-to-acquire and an end-to-end genuine reject rate to avoid hiding quality failures. Zero denominators are not measurable.

**How did you prevent leakage?** Separate captures in a manifest, minimum split counts, exact decoded-content deduplication, no test score in calibration, frozen weights and pipeline fingerprint. Manual review is still required for re-encoded or resized near-duplicates.

**What does encryption protect?** Fernet encrypts templates using a locally stored key. No password is requested. Metadata remains plaintext. Anyone with access to the app or the database and key can access records; OS account protection is essential. Consent and deletion remain essential.

**Can it distinguish palm side or spoofing?** Not reliably. Open-hand geometry is checked, but dorsal hands, photographs and displays remain risks. Operator supervision is required and liveness is unimplemented.

**What have the tests proved?** Software behavior: decoding, alignment invariance, descriptor dimensions, encryption, workflow rejection paths, audit handling and metric arithmetic. They do not prove biometric accuracy. Explain actual observed participant results only after running the experiment.

## Before submission

Read and understand every module. Add real results and failure analysis to the technical report, confirm lecturer requirements for AI disclosure, record the demo with permission, and rehearse explaining the source rather than memorizing claims.
