# Build verification

## Update verified on 11 November 2026

- Updated suite: **19 tests passed**, 2 upstream protobuf deprecation warnings, 26.21 seconds. Tests cover direct password-free startup, all six pages, clearing session results, persistent local-key storage, preserved legacy data, missing-key errors, advisory quality warnings and extreme-quality rejection.
- All eight supplied `palmL*.jpeg` and `palmR*.jpeg` photos now pass acquisition. Six produce a softness warning rather than an error. The previous hard Laplacian cutoff of 25 rejected those six; the new severe-detail cutoff is 1, with separate flatness and extreme-exposure checks.
- Disposable test enrollment used three left-palm photos and checked the fourth (fusion 0.9522), then repeated for the right palm (0.9636). Both passed the unchanged exploratory threshold of 0.85. These are development checks, not independent biometric accuracy results. Temporary templates were removed with the test directory.
- The original `private/palmtrace.sqlite3` had no enrolled participants or authentication attempts. It is preserved unchanged. The live app now uses `private/palmtrace-local.sqlite3` with a generated `private/local-vault.key`; no password is required.
- The local key is stored beside the database and is not a separate user authentication boundary. Access is governed by the local computer account. Neither key, database nor source palm photos is included in the source bundle.
- Live browser inspection confirmed direct access to the Overview page with the notice “Local classroom mode · no password required.” The historical screenshot from October is excluded from the refreshed source bundle.

The following entries document the older build and its former password/quality behavior.

## Original build

Verified on 28 October 2026 in the Windows project environment using Python 3.12.

## Executed checks

- `python -m compileall -q app.py palm_auth scripts tests`: passed.
- `python -m pytest -q`: **17 passed**, 2 upstream protobuf deprecation warnings, 20.52 seconds in the recorded full run.
- `python -m pip check`: no broken requirements found.
- Official Hand Landmarker setup: downloaded and checked SHA-256 `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1`.
- Live Streamlit `/_stcore/health`: HTTP success, body `ok`.
- Browser review: initial/unlock screen rendered; top spacing corrected and rechecked.
- Streamlit AppTest: all six unlocked pages render without exceptions using an isolated temporary vault; locking returns to the password screen.
- Technical report: nine pages rendered with Poppler and visually reviewed for margins, text flow, clipping and page boundaries.
- Additional local acquisition smoke check on two photos added to `palmImages`: `palmL.jpeg` passed as Left (ROI sharpness 26.15, mean exposure 134.77, 0% clipped pixels); `palmR.jpeg` was correctly handled as an invalid-quality capture because it fell below the configured sharpness limit. No enrollment, template or authentication claim was created from either photo. The photos are excluded from Git and the source archive.

The tests include actual no-hand detection on a blank image. Palm alignment/feature/workflow tests and the full evaluation-runner test use generated textures with a fixed landmark fixture, explicitly not a real biometric dataset. They do not demonstrate real participant recognition performance.

## Not yet verified with participant data

- Broad real palm acquisition across cameras, hand shapes, skin appearances and lighting. The two-photo smoke check is not a representative validation set.
- Physical webcam capture and camera permissions on the user's browser/device.
- Real genuine versus impostor separation, calibrated operating threshold and error rates.
- Real consented before/after examples and the recorded demonstration.

No test records or test passwords are placed in the user's application vault. The two protobuf warnings relate to future Python 3.14 support; use the supplied Python 3.12 environment.
