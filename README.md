# PalmTrace — Palm Biometric Authentication

A local, explainable Python application for the NIBM KIC Digital Image Processing In-Class Assessment 02. It implements enrollment, one-to-one verification, preprocessing previews, two classical feature methods, encrypted templates, audit history, deletion, and independent threshold calibration/testing.

**Status:** software implementation provided; participant data collection and real biometric evaluation are pending. No accuracy, FAR, FRR, or successful identity-recognition claims are made without a dataset. This is an educational prototype, not an access-control product.

## Install and run

Needs **Python 3.10, 3.11 or 3.12 (64-bit)** and internet access for the first setup. Python 3.13 and newer will not work with the pinned libraries.

```bash
git clone https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
cd YOUR-REPOSITORY
```

**Windows:** double-click **Setup PalmTrace.bat** once, then **Start PalmTrace.bat**. If you downloaded a ZIP, extract it completely first.

**macOS / Linux:**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/setup.py
.venv/bin/python -m streamlit run app.py
```

The app opens at <http://127.0.0.1:8501>. No password is needed. Each computer creates its own encryption key and database under `private/`, so enrollments are not shared between group members.

Do not copy `.venv/` between computers. Run setup on each one. Run tests with `python -m pytest -q` inside the environment.

## Current matching performance

A development check on 10 December 2026 used the group's own photos (small, informal set):

| Threshold | Impostors accepted | Genuine rejected |
|---|---|---|
| 0.85 (old) | 33 of 33 | 0 of 7 |
| 0.944 (current) | 4 of 33 | 2 of 7 |

These descriptors separate people **weakly**. This is not an independent evaluation; collect the dataset below and calibrate before reporting results.

## Use the application

1. **Enroll a palm:** enter a pseudonymous ID such as P001, choose the physical hand, obtain consent and upload 3-10 separate photos (or take three webcam captures). Enrollment is atomic: all images must pass checks. The model does not prove all samples belong to one person; supervise collection.
2. **Verify identity:** enter a claimed ID and provide a fresh capture of the same hand. The result includes similarity, threshold, duration and an outcome. Exact enrollment-image replay is rejected.
3. **Processing lab:** inspect the input, landmarks, estimated palm mask, aligned ROI, grayscale, denoising, CLAHE, normalization, line enhancement and LBP.
4. **Evaluation:** run the collection/calibration workflow below and view comparisons/plots. Until calibrated, the 0.944 threshold is visibly marked exploratory.
5. **History & privacy:** filter/export attempt metadata, delete an enrollment, or inspect the retention policy. Use **Clear images & results** to clear session data after use.

Saved images must show **the palm side**, one hand, wrist and all fingertips, with fingers extended. Use even light and a simple background. The thumb should appear on the viewer's right for an unmirrored right palm. Use the mirror-correction checkbox only when the actual saved photo is mirrored. A camera preview may be mirrored even when its saved image is not.

## Real-data collection and evaluation

See [the dataset protocol](docs/DATASET_PROTOCOL.md) and [consent text](docs/CONSENT.md). Recommended: 10 participants, 7 photos each (3 enrollment, 2 validation, 2 final test). Minimum supported: 6 per participant (3/1/2). This adds independent validation captures to the brief's five-image classroom minimum.

Place participant files under ignored `private/dataset/`, then copy `data.example.csv` to `private/dataset.csv` and adjust paths relative to that manifest. Every row requires `consent=yes` and an explicit `mirrored=true/false`. The example contains filenames only; it is not a dataset.

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate --manifest private/dataset.csv
```

Outputs in ignored `output/evaluation/`:

- `calibration.json`: thresholds for lines, LBP and fixed-weight fusion, fitted on validation only.
- `results.json`: independent test metrics, trial counts, failures to acquire and confusion matrices.
- `trials.csv`: every validation/test comparison, score, reason and latency; contains pseudonymous IDs.
- `evaluation.png`: validation ROC and independent test-score distributions.

The runner verifies split counts, physical-hand consistency and exact decoded-image duplicates. It builds templates only from enrollment rows, saves thresholds before test feature extraction, then scores each probe against every enrolled identity. Test data is decoded during preflight solely to check integrity and duplication; no test feature or score selects a threshold. Invalid enrollment stops the experiment. Invalid validation/test acquisitions remain in the trial record.

Review results and activate the calibrated fusion threshold:

```powershell
Copy-Item output/evaluation/calibration.json private/calibration.json
```

Refresh the app. A matching pipeline/model fingerprint is required. Do not tune on final test outcomes. If you revise parameters after examining test data, collect a new final test set.

## Pipeline and matching

`JPEG/PNG → safe decode + EXIF/mirror correction → one-hand landmarks → oriented 192×192 palm ROI → quality gate → grayscale → Gaussian denoise → CLAHE → percentile normalization → line descriptor + LBP → cosine scores → weighted fusion → threshold`

MediaPipe localizes the hand; it does **not** perform identity recognition. The image-processing and recognition code is in `palm_auth/`:

| Module | Responsibility |
|---|---|
| `pipeline.py` | Safe decoding, landmarks, alignment, quality and stage images |
| `features.py` | 576-dimensional line descriptor, 3,776-dimensional LBP and matching |
| `storage.py` | Automatic local-key encryption, SQLite, consent, deletion and retention |
| `service.py` | Atomic enrollment and auditable one-to-one verification |
| `evaluation.py` | Validation-only threshold selection and explicit-denominator metrics |
| `config.py` | Validated parameters and reproducible pipeline fingerprint |

Copy `config.example.json` to `config.json` for overrides. Configuration changes invalidate old templates/calibration conservatively; re-enroll/recalibrate. The pipeline version must be incremented when changing preprocessing or descriptor definitions. Model bytes are also fingerprinted.

The fusion score is `w × cosine(lines) + (1 − w) × cosine(LBP)`, with `w=0.5`. Accept at `score >= threshold`. This score is **not a probability**. The threshold minimizes mean FAR/FRR on validation, preferring lower FAR on ties. It can deliberately reject every sample when validation does not separate identities.

## Privacy and limitations

- Templates plus image digests are Fernet-encrypted with a key saved in `private/local-vault.key`. Anyone with that key and database can read templates. Pseudonymous IDs, hand, consent version, timestamps and audit metadata are plaintext.
- The app binds to `127.0.0.1` and opens without login. Use OS access controls and disk encryption. It does not provide Internet deployment authentication, rate limiting or multi-operator isolation.
- Uploads/intermediate images are session-memory only. Do not commit raw samples, templates, passwords, trial exports or secrets. `.gitignore` excludes private data.
- Retention is 30 days, enforced at the next app interaction. Delete immediately on withdrawal and separately delete any exported data/backups. Secure deletion is not a guarantee of forensic SSD erasure.
- Landmark detection cannot reliably distinguish palm versus hand dorsum, real hand versus photograph, or identify the owner of enrollment samples. The operator must supervise acquisition. No liveness detection is implemented.
- Orientation/crop estimation and illumination variation can fail. A small classroom dataset cannot establish general population reliability. The unit tests use generated texture fixtures and do not measure biometric accuracy.

## Submission materials

- [Technical report](docs/TECHNICAL_REPORT.md) and `output/pdf/PalmTrace_Technical_Report.pdf`
- [Collection protocol](docs/DATASET_PROTOCOL.md), [consent](docs/CONSENT.md), [demo and viva guide](docs/DEMO_AND_VIVA.md)
- [Requirement traceability](docs/REQUIREMENTS.md), SQL schema, sample config, pinned direct dependencies and automated tests

The student must add actual participant results, capture at least two real before/after examples with permission, and record the 5-10 minute demo. Follow lecturer rules for AI assistance and disclose it appropriately. Do not represent generated assistance as unaided original work.

The report can be rebuilt after adding results:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-report.txt
.\.venv\Scripts\python.exe scripts/build_report.py
.\.venv\Scripts\python.exe scripts/package.py
```

`output/PalmTrace_Source_and_Docs.zip` is an allowlisted source/document bundle; it excludes datasets, vaults, secrets, test caches and the virtual environment; it includes the Google MediaPipe Hand Landmarker model (Apache 2.0). Run setup after extracting on another computer.

## Troubleshooting

| Symptom | Action |
|---|---|
| Model missing/checksum error | Run `python scripts/setup.py`; remove only the damaged model if instructed by the error. |
| No palm / palm too far away | Include all fingertips and wrist; increase hand size in the frame; improve lighting. |
| Wrong hand | Confirm physical side and saved-image mirror setting. Do not change the registered side to bypass rejection. |
| Softer detail or uneven exposure | These are advisory warnings; you can proceed. For extreme quality errors, focus on the palm and avoid glare/backlight. |
| Different pipeline | Re-enroll and recalibrate using the same config/model. |
| Old password forgotten | No password is needed in the current app. The legacy database is preserved separately; re-enroll if it held any participants. |
| Setup cannot find Python | Install 64-bit Python 3.12 from python.org and run setup again. |
| DLL load failed (Windows) | Install the Microsoft Visual C++ Redistributable (x64), then restart. |
| Port 8501 busy | Use the already running app or run Streamlit with `--server.port 8502`. |

References and attribution are in the technical report. Core methods were implemented for this project with AI assistance; external libraries and the MediaPipe landmark model are credited there.
