# Assessment 02 — Palm-Based Biometric Authentication

## Goal
Build an educational prototype for palm enrollment and one-to-one verification. The user enrolls at least three images of the same physical palm; a fresh image is processed and compared with the enrolled template.

## Suggested workflow
1. Register a unique/pseudonymous user ID and hand side.
2. Validate images and provide capture guidance.
3. Detect/localize the palm, extract a consistent ROI, and align it.
4. Apply preprocessing and show intermediate images.
5. Implement and compare at least two feature methods (e.g., crease/edge features and LBP texture).
6. Create and store a numerical template; use the same pipeline for enrollment and verification.
7. Calibrate the matching threshold on validation data, not final test images.
8. Return Authentication Successful, Authentication Failed, or Invalid Image.
9. Log minimal audit metadata and evaluate FAR, FRR, accuracy, latency and a confusion matrix.

## Recommended classroom dataset from the brief
10 consenting participants × 5 images each. Use 3 images per person for enrollment and 2 separate images per person for genuine verification testing. Use other participants' samples for impostor attempts. Treat this as a small proof of concept, not production-grade security.

## Run (after implementation)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Privacy and limitations
Obtain informed consent, permit withdrawal/deletion, use pseudonymous IDs, protect templates, and do not publish raw biometric samples or templates. A displayed or printed palm image may spoof a simple image-based prototype. Do not deploy for high-stakes access control.

## Before submission
- [ ] Enrollment uses at least three images of the same palm.
- [ ] Image quality checks and ROI/alignment are implemented.
- [ ] Two feature extraction methods are compared.
- [ ] Matching score, threshold and decision convention are shown.
- [ ] Genuine/impostor counts, FAR, FRR, accuracy, latency and confusion matrix are reported.
- [ ] Demo video, report, source repository and viva preparation are complete.
