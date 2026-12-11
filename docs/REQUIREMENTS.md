# Assessment traceability and completion status

| Requirement | Implementation / evidence | Status |
|---|---|---|
| FR01 registration | `AuthService.enroll`, unique ID, 3-10 samples, physical hand, consent version | Implemented; participant collection pending |
| FR02 acquisition | Streamlit JPG/JPEG/PNG upload and webcam, positioning/mirroring guidance | Implemented; physical webcam not exercised in this build |
| FR03 quality | Decoding/size limits, one-hand detector, pose/boundary/ROI checks, soft-quality warnings and severe blur/exposure rejection | Implemented; no-hand integration and fixture quality tests pass |
| FR04 localization | MediaPipe landmarks, anatomical orientation, palm mask and 192×192 ROI | Implemented; real-participant robustness pending |
| FR05 preprocessing | Resize, EXIF/mirror correction, grayscale, Gaussian, CLAHE, percentile normalization | Implemented; visible stage gallery |
| FR06 two features | Line-weighted gradients and spatial uniform LBP; fusion; separate calibration/evaluation | Implemented; empirical ablation pending |
| FR07 templates | Mean-pooled unit vectors; automatic local-key encryption; retention and deletion | Implemented and tested |
| FR08 matching | Cosine similarity, fixed-weight fusion, validation-only calibration | Implemented; active default remains exploratory until calibration |
| FR09 interface | Overview, enroll, verify, lab, evaluation, history/privacy | Implemented; all pages pass Streamlit AppTest |
| FR10 errors | Unknown ID, malformed image, duplicate sample, wrong hand, damaged/incompatible template | Implemented and tested |
| D1 application | `app.py`, local launch scripts | Runnable |
| D2 source | Python package, README, requirements, sample config, schema, tests | Provided |
| D3 report | Markdown and generated PDF technical report | Provided with real-data results explicitly pending |
| D4 demonstration | 7-minute recording plan in `DEMO_AND_VIVA.md` | Recording pending participant captures |
| D5 viva | Method explanations and code discussion questions | Preparation provided; student must understand and present |

The implementation is mapped to the supplied assessment brief as project requirements. The brief's classroom instructions do not grant permission to collect participant biometrics, publish data, submit an assessment, or claim unmeasured results.

This checklist is not a claim of full marks or finished empirical evaluation. Real participant experiments, consented before/after report images, a recorded demonstration and student viva preparation remain necessary.
