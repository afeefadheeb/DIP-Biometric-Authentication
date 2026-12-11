from pathlib import Path
from palm_auth.config import load_config
from palm_auth.pipeline import Pipeline

EVAL = Path("palmImages/EVALUATION")

images = [
    ("adheebL.jpeg", "Left"),
    ("palmL.jpeg", "Left"),
    ("adheebR.jpeg", "Right"),
    ("palmR1.jpeg", "Right"),

    ("aftheerL.jpeg", "Left"),
    ("AftheerPalmL3.jpeg", "Left"),
    ("AftheerPalmL4.jpeg", "Left"),
    ("aftheerRight.jpeg", "Right"),
    ("AftheerPalmR.jpeg", "Right"),
    ("AftheerPalmR1.jpeg", "Right"),

    ("akmalL.jpeg", "Left"),
    ("AkmalPalmL4.jpeg", "Left"),

    ("rifkyR.jpeg", "Right"),
    ("rifkyR1.jpeg", "Right"),
    ("rifkyR5.jpeg", "Right"),

    ("RikazL.jpeg", "Left"),
    ("RikazPalmL3.jpeg", "Left"),
    ("rikazR.jpeg", "Right"),
    ("RikazPalmR.jpeg", "Right"),

    ("saifL.jpeg", "Left"),
    ("SaifPalmL.jpeg", "Left"),
    ("saifR.jpeg", "Right"),
    ("SaifPalmR4.jpeg", "Right"),
]

pipeline = Pipeline(load_config())

try:
    for filename, expected_hand in images:
        try:
            result = pipeline.process(
                (EVAL / filename).read_bytes(),
                expected_hand,
                False
            )
            print(
                f"PASS: {filename} | {result.hand} | "
                f"Quality: {result.quality}"
            )
        except Exception as exc:
            print(f"FAIL: {filename} | {exc}")
finally:
    pipeline.detector.close()