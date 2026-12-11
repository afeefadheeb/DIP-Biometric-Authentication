# PalmTrace
## Palm-based biometric authentication

Digital Image Processing | NIBM KIC In-Class Assessment 02

Implementation report and experimental protocol

Updated: 11 November 2026 | Pipeline 1.1

**Project status:** The local application and evaluation workflow are implemented and software-tested. No participant dataset was available during this build. Biometric accuracy, FAR and FRR are therefore not yet measured. This report must be supplemented with consented real-data experiments before final submission.

**Purpose:** Demonstrate how palm localization, digital image processing, complementary numerical descriptors and threshold-based matching form an educational one-to-one authentication prototype.

**Scope:** Enrollment, verification, explainable processing stages, automatic local-key template storage, audit metadata, deletion and reproducible evaluation. It is not a production security system and has no liveness detection.

**Authorship note:** The implementation and documentation were developed with AI assistance. The student should review every module, disclose assistance in the form required by the lecturer and be able to explain the methods during the viva. No empirical results are invented.

<!-- pagebreak -->

## 1. Problem, objectives and architecture

The project replaces an abstract password comparison with a measurable image-processing workflow. A consenting participant enrolls a pseudonymous ID and at least three separate photographs of the same physical palm. A later probe claims that ID and is compared only with its template. The output is Authentication Successful, Authentication Failed or Invalid Image, together with the reason, score and configured threshold.

The objectives are repeatable localization, explicit preprocessing, two complementary feature representations, protected template persistence and a defensible evaluation. A successful software run does not establish that descriptors distinguish people reliably; that requires the independent experiment in Section 5.

### Architecture

Acquisition and consent -> decode and quality checks -> landmark localization -> oriented palm ROI -> preprocessing -> line and LBP descriptors -> template aggregation or comparison -> decision and metadata audit.

The Streamlit interface provides Overview, Enroll a palm, Verify identity, Processing lab, Evaluation and History & privacy pages. The core package separates image processing, feature extraction, storage, application services and evaluation arithmetic. SQLite stores encrypted template payloads and minimal plaintext metadata. The evaluation CLI operates on a private manifest and does not insert experimental templates into the application vault.

### Enrollment and verification

Enrollment validates the ID, consent, declared hand and sample count. It processes every image before writing anything. All samples must pass, and exact decoded-image duplicates are rejected. Each feature vector is averaged across the captures and normalized again before encryption. The collector must supervise that samples are from the same person; the model cannot prove enrollment ownership.

Verification first retrieves the claimed template. Unknown IDs and incompatible/damaged templates produce a failed outcome with no invented score. Invalid acquisition or a wrong physical hand produces Invalid Image. An exact enrollment image is rejected as an un-fresh verification sample. Every completed attempt records a UUID, ID, UTC timestamp, score or null, threshold, outcome, reason and processing duration.

### Reproducibility

Python 3.12 and pinned direct dependencies are supplied. The official MediaPipe hand landmark bundle is downloaded from a versioned URL and checked against a pinned SHA-256. The configuration, pipeline version and model bytes contribute to a fingerprint stored with each template and calibration file. Changed definitions require re-enrollment and recalibration. See README for installation and model setup.

<!-- pagebreak -->

## 2. Acquisition, localization and image quality

The interface accepts JPG/JPEG/PNG or browser webcam capture. Images are decoded with Pillow, validated by actual format, EXIF-corrected and optionally unmirrored. Inputs are limited to 12 MB and 24 megapixels, with at least 160 pixels on each side. Transparent pixels are composited against white. Large images are resized to a maximum side of 1,600 pixels before detection.

MediaPipe Hand Landmarker supplies 21 anatomical points [1]. It is configured for two detectable hands so that multi-hand images can be rejected rather than silently selecting one. Detection/presence confidence limits are 0.6. The pretrained model is used only for localization; identity matching uses the implemented classical descriptors.

### ROI geometry

Let W be the wrist, I the index-finger base and P the little-finger base. Let M = (I + P)/2, L = norm(M - W) and S = norm(P - I). The palm's upward axis is (M - W)/L. Its orthogonal horizontal axis points from the index side toward the little-finger side, giving a consistent anatomical orientation even if the image is rotated.

The crop center is W + 0.58(M - W). Its width is 0.72S and its height is 0.64L. Four source corners are mapped to a 192 x 192 output with OpenCV's perspective transform [2]. This corrects in-plane rotation/scale and establishes a planar crop; it does not recover out-of-plane surface geometry. A landmark-derived hull includes estimated wrist edges at +/-0.34S because a single wrist point would incorrectly create a triangular palm mask. This mask is a geometric approximation, not a pixel-accurate skin segmentation.

### Quality gates

All landmarks and crop corners must stay inside the image. The crop's native width and height must each be at least 75 pixels; palm length/span must lie between 0.65 and 2.1. At least three extended fingers are required. At least 93% of the transformed crop must lie inside the estimated palm hull. On the raw grayscale ROI, variance below 25, mean intensity outside 35-225, or clipping above 35% now produces an advisory warning. Hard quality rejection is reserved for variance below 1, intensity standard deviation below 2, mean intensity below 8 or above 247, or clipping above 95%. This avoids treating ordinary phone-photo softness as an unusable image.

The geometric cross-product of wrist-to-index and wrist-to-little-finger vectors estimates hand side for an unmirrored palm-facing image. The declared physical hand must match. This check depends on correct mirroring and palm presentation. It cannot reliably distinguish the back of a hand or a photographed hand. The operator must supervise capture.

These defaults are engineering starting values, not empirically validated universal quality limits. Exposure, camera sharpness, skin appearance, pose and model errors may affect rejection rates. Changes must be decided using development/validation samples, then frozen before final testing.

<!-- pagebreak -->

## 3. Preprocessing and complementary features

Both enrollment and verification call the same Pipeline.process function. The aligned ROI is converted to grayscale, Gaussian-denoised with a 3 x 3 kernel and sigma 0.7, enhanced with CLAHE using clip limit 2.0 and an 8 x 8 tile grid [3], then stretched between the first and 99th intensity percentiles to 0-255. A percentile range below 12 produces a warning; below 2 it is rejected. Quality is measured before enhancement so that contrast amplification cannot disguise missing source detail.

The processing gallery displays ten stages: input; landmarks/ROI; palm hull mask; aligned palm; grayscale; denoised image; CLAHE; normalized image; enhanced lines; and the LBP code map. These support explanations of how each transformation changes the data.

### Method A: palm-line-weighted gradient descriptor

Six directional, 13-pixel morphological black-hat kernels emphasize dark creases against lighter surroundings. Their maximum response provides a line-strength image. Sobel gradients of the normalized image supply magnitude and orientation. Gradient magnitude is weighted by line strength plus a small 0.05 floor. Unsigned orientations are pooled into nine bins in each of 64 spatial cells, producing 576 values. Each cell histogram is normalized, clipped at 0.2 and renormalized, followed by global unit normalization.

This representation preserves coarse spatial crease orientation while tolerating some intensity variation. It can still confuse people with similar line arrangements and is sensitive to ROI displacement, saturation and weak creases. The black-hat map is an enhancement, not a guaranteed anatomical principal-line segmentation.

### Method B: spatial uniform local binary patterns

Eight adjacent pixels are compared with the center to produce an 8-bit code. Patterns with at most two circular bit transitions are assigned 58 separate bins; all nonuniform codes share a 59th bin. Histograms are computed over an 8 x 8 spatial grid, square-root transformed and globally unit-normalized, giving 64 x 59 = 3,776 values [4]. The implementation is a square-neighbour, orientation-preserving uniform LBP variant, not circular-interpolated or rotation-invariant LBP.

LBP can retain local texture structure under monotonic intensity changes, but image noise, resampling, blur and alignment drift change the codes. Spatial histograms lose precise pixel correspondence. The image border is excluded because its full neighbourhood is unavailable.

### Complementarity and ablation

The two methods emphasize different structures: weighted crease orientation versus local intensity ordering. Equal-weight score fusion is a hypothesis, not an assumed improvement. The evaluation fits separate thresholds for lines, LBP and fusion, then compares each on the same final test attempts. Real-data before/after examples and failure cases remain to be added with participant permission.

<!-- pagebreak -->

## 4. Templates, matching and decision policy

For method m, let f(m,i) be a unit descriptor from enrollment sample i. The stored template is t(m) = normalize(mean_i f(m,i)). A verification descriptor q(m) is compared using s(m) = dot(q(m), t(m)). With nonnegative, unit-normalized descriptors the similarity lies between zero and one, up to numerical rounding; the implementation clips the reported score to that range.

The default fusion is s(fusion) = 0.5 s(lines) + 0.5 s(LBP). The line weight is configurable but must be fixed before final testing. Acceptance occurs when similarity is greater than or equal to the method's threshold. Similarity is not a calibrated probability: 0.9 does not mean a 90% probability of correct identity.

### Calibration

The initial application threshold is 0.944 and is labelled exploratory. It was chosen by leave-one-out matching on the development enrollment photos, because the earlier value of 0.85 accepted all 33 impostor comparisons in a development check. It is not a calibrated operating point. The evaluation builds templates from enrollment captures only and scores validation probes against all claimed identities. Candidate thresholds are midpoints between unique validation scores, plus boundaries that allow acceptance of everything or rejection of everything.

Selection minimizes balanced error, (FAR + FRR)/2. Ties prefer a lower FAR and then a higher threshold. The same rule is applied independently to both descriptors and fusion. Calibration requires at least one usable genuine and one usable impostor trial; otherwise it stops instead of inventing a threshold. If all scores equal one and no separation exists, a threshold just above one can intentionally reject all attempts. This is a valid fail-closed result, not evidence of recognition quality.

The selected thresholds are written to calibration.json before final test feature extraction. The app activates that file only after it is copied into the private folder and its pipeline/model fingerprint matches. The app does not provide a slider for tuning the operating point against visible final test outcomes.

### Template protection and access

The application opens directly without a password. A generated Fernet key is stored locally in private/local-vault.key and encrypts template vectors and image digests in private/palmtrace-local.sqlite3 [5]. The key must accompany the database in backups. Missing keys cause a clear error rather than silently replacing existing records. The original password-encrypted database is retained separately and is never overwritten.

The interface binds to the loopback address. Anyone with access to the local application can use its records, and someone with the database and local key can decrypt templates. OS account permissions are the access boundary; this is not an Internet authentication system. Legacy password-based templates cannot be decrypted without their old password and require re-enrollment in this workspace. The legacy vault inspected during this change contained no participants or attempts.

<!-- pagebreak -->

## 5. Dataset and independent experimental protocol

No participant data was supplied for this implementation. The collection workflow is prepared, but real enrollment/validation/test results cannot yet be reported. The recommended protocol uses at least ten consenting participants with seven separate photographs each: three enrollment, two validation and two final test. The supported minimum is six captures per person (3/1/2), adding a validation capture to the assessment's five-image classroom example.

Use the same physical hand for all samples of a person. Prefer the same side across the cohort so that impostor attempts evaluate descriptor discrimination rather than side rejection. Participants must present a full, flat, open palm with wrist and fingertips visible. Use modest lighting, pose and distance variation, and collect final test captures in a separate session where feasible.

### Consent and collection controls

Use pseudonymous IDs. Explain the educational purpose, what is stored, who can access it, the deletion date and withdrawal procedure. Refusal has no penalty. Record institutional consent privately; the application's checkbox records an operator assertion of consent version rather than a participant signature. Obtain separate permission for report or demo imagery.

Store evaluation photographs in the ignored private folder. The manifest records user_id, hand, split, relative file path, explicit consent and mirroring. Never generate independent samples by copying, cropping, augmenting or re-encoding a single source image.

### Leakage controls

The runner checks required split counts, hand consistency, file existence and exact decoded-content duplication across the entire manifest. During preflight, test images are decoded only for integrity and duplication checks; their descriptors and scores are not used for threshold selection. Enrollment failure stops the run. Failed validation/test acquisitions remain in the trial record with reasons.

Exact deduplication cannot detect all resized or recompressed near-duplicates, so the student must review capture independence. Overlap of participants across enrollment and verification is intentional for this closed-set verification task; reuse of image captures across splits is not permitted.

### Trial construction

Each validation/test probe is compared against every enrolled ID, using that ID's expected physical hand. A same-ID comparison is genuine; every different-ID comparison is impostor. With ten people and two probes per split, each split has 20 genuine and 180 impostor attempts before quality exclusions. The resulting 1:9 balance must be reported. Invalid acquisition counts must accompany valid-trial metrics.

After final testing, do not revise a threshold or feature parameter and continue calling the old test set independent. Any such revision requires a new final test set. Fixed split files, model hash, configuration fingerprint and output summaries support reproducibility, but do not establish a representative population sample.

<!-- pagebreak -->

## 6. Metrics, software verification and current results

Let TP be accepted genuine attempts, FN rejected genuine attempts, FP accepted impostor attempts and TN rejected impostor attempts. The primary biometric metrics operate on valid scored acquisitions:

- FAR = FP / (FP + TN).
- FRR = FN / (TP + FN).
- Accuracy = (TP + TN) / (TP + FN + FP + TN).
- Balanced accuracy = 0.5 x [TP / (TP + FN) + TN / (TN + FP)].

Any zero denominator produces null / not measurable, not a misleading 0%. The confusion matrix explicitly labels genuine/impostor rows and accepted/rejected columns. The evaluation also reports invalid genuine and impostor counts, failure-to-acquire rate over all attempts, and an end-to-end genuine reject rate that counts invalid genuine acquisitions as unsuccessful authentication.

The CLI times image file reading, decoding, detection, preprocessing, extraction and matching for each attempt. It excludes model startup, browser/UI time and database audit insertion. The application's processing duration similarly excludes UI and audit write. This measurement boundary must accompany any latency figure.

### Software verification evidence

The build's automated suite passed 19 tests on Windows with Python 3.12. The checks cover malformed/unsupported images, mirror correction, stage counts and descriptor dimensions, alignment under in-plane rotation/translation, wrong hand, soft-quality warnings and severe quality rejection, no-hand rejection using the actual downloaded detector, self-matching, consent, atomic enrollment, duplicate images, encrypted storage, wrong passwords, replay rejection, audit/delete behavior, corrupted templates, accept/reject boundaries, zero-denominator metrics, calibration edge cases, dataset leakage, retention, the complete evaluation runner, and all six application pages.

Most image-processing tests use generated textures and fixed landmark fixtures. They test software properties, not the ability to recognize a person. The detector integration check uses a blank image to confirm no-hand rejection. Streamlit AppTest checks every page, password-free startup and session clearing with an isolated test database. Dependencies pass pip check. Two upstream protobuf deprecation warnings concern future Python 3.14 compatibility; Python 3.12 is the tested target.

### Current empirical result status

- Participants in a consent-documented evaluation dataset: 0.
- Independent genuine/impostor evaluation: not performed; development smoke checks only.
- FAR, FRR, accuracy and biometric latency: not measured.
- Real feature-method comparison and operating threshold: pending collection and calibration.
- Consent-approved real palm before/after examples: pending collection.

After collection, run the evaluation CLI to produce results.json, trials.csv, calibration.json and evaluation.png. Add the actual counts, three method comparisons, confusion matrices, timing, at least two before/after examples and failure-case discussion to this report. Do not replace these pending items with software-test success rates.

<!-- pagebreak -->

## 7. Privacy, limitations and remaining deliverables

On 11 November, all eight supplied palm photos passed the revised pipeline; six received softness warnings. In disposable local test storage, three left-palm captures enrolled and the fourth verified at 0.9522; the equivalent right-palm check scored 0.9636. Both exceeded the then exploratory threshold of 0.85, but no impostor comparisons were run at that time. These are development smoke checks, not an independent accuracy study. The photos were not added to the app's persistent participant database, Git or the source archive.

Templates and duplicate-image digests are encrypted. IDs, hand side, enrollment time, consent version and audit metadata remain plaintext locally. Uploads and processing images remain in session memory and are not saved to the database. Clear images & results clears session state; browser caches, operating-system memory and swap still fall outside a strong erasure guarantee.

The default retention period is 30 days, enforced at the next app interaction. Participant deletion removes the template and associated authentication history. The student must separately remove evaluation files, screenshots, exported logs, report copies and backups they control. SQLite secure deletion is enabled, but it cannot guarantee forensic removal from SSDs or external copies. Use OS permissions and disk encryption.

### Limitations

There is no liveness or presentation-attack detection; a photograph or display may pass. Hand landmarks can detect the hand dorsum as well as the palm. Geometric handedness assumes an unmirrored palm-facing view. The estimated wrist edges and planar ROI are approximations. Large out-of-plane rotations, focus errors, low light, glare and inconsistent distance can defeat repeatable sampling. Texture/line histograms are simple descriptors and may produce overlapping genuine/impostor distributions.

The system cannot prove that enrollment photographs belong to one person. Supervised consent and collection remain necessary. Loopback binding and OS permissions provide a classroom local boundary; there is no application login or multi-user authorization. A ten-person experiment would support only narrow proof-of-concept conclusions, with correlated pairwise trials and limited precision of error estimates.

### Remaining student work

Collect the consented dataset, run calibration and independent testing, add actual results and consented before/after imagery, record the 5-10 minute demonstration and prepare for the viva. The accompanying demo/viva guide gives a seven-minute sequence and explanations of key methods. Student identity details and lecturer-specific submission conventions must be added where required. No submission or publication has been performed.

<!-- pagebreak -->

## 8. References and attribution

[1] Google AI Edge. Hand Landmarker guide and Python API. Model used for hand localization only. https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker/python

[2] OpenCV. Geometric Image Transformations: getPerspectiveTransform and warpPerspective. https://docs.opencv.org/4.x/da/d54/group__imgproc__transform.html

[3] OpenCV. Histograms - 2: Histogram Equalization; CLAHE. https://docs.opencv.org/4.x/d5/daf/tutorial_py_histogram_equalization.html

[4] Ojala, T., Pietikainen, M. and Maenpaa, T. (2002). Multiresolution Gray-Scale and Rotation Invariant Texture Classification with Local Binary Patterns. IEEE TPAMI 24(7), 971-987. https://doi.org/10.1109/TPAMI.2002.1017623

[5] Cryptography project. Fernet authenticated symmetric encryption and password key derivation. https://cryptography.io/en/latest/fernet/

[6] Streamlit. File uploader and camera input APIs. https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader and https://docs.streamlit.io/develop/api-reference/widgets/st.camera_input

[7] NIBM KIC. Digital Image Processing, In-Class Assessment 02: Palm-Based Biometric Authentication System. Supplied assessment brief, seven pages. Used to define project scope and deliverable requirements.

Software dependencies: Python, NumPy, OpenCV, MediaPipe, Streamlit, Pillow, cryptography, Matplotlib, pandas (UI dependency) and pytest (tests). Their respective authors retain ownership and licenses. No external participant dataset or borrowed biometric application source was used.
