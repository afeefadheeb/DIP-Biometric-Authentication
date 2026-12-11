
import csv
import json
from pathlib import Path
from time import perf_counter

from palm_auth.config import load_config
from palm_auth.pipeline_masked import Pipeline, InvalidImage
from palm_auth.features import aggregate, compare
from palm_auth.evaluation import METHODS, metrics

ROOT = Path(__file__).resolve().parents[1]
TRAIN = ROOT / "palmImages" / "TRAIN"
EVAL = ROOT / "palmImages" / "EVALUATION"
OUT = ROOT / "output" / "pilot_evaluation_masked"
THRESHOLD = 0.85

ENROLLMENT = {
    "P001_L": ("Left", ["palmL.jpeg", "palmL1.jpeg", "palmL2.jpeg", "palmL3.jpeg"]),
    "P001_R": ("Right", ["palmR.jpeg", "palmR2.jpeg", "palmR3.jpeg"]),
    "P002_L": ("Left", ["AftheerPalmL.jpeg", "AftheerPalmL1.jpeg", "AftheerPalmL2.jpeg"]),
    "P002_R": ("Right", ["AftheerPalmR2.jpeg", "AftheerPalmR3.jpeg", "AftheerPalmR4.jpeg"]),
    "P003_L": ("Left", ["AkmalPalmL.jpeg", "AkmalPalmL1.jpeg", "AkmalPalmL2.jpeg", "AkmalPalmL3.jpeg"]),
    "P004_R": ("Right", ["rifkyR2.jpeg", "rifkyR3.jpeg", "rifkyR4.jpeg"]),
    "P005_L": ("Left", ["RikazPalmL.jpeg", "RikazPalmL1.jpeg", "RikazPalmL2.jpeg"]),
    "P005_R": ("Right", ["RikazPalmR1.jpeg", "RikazPalmR2.jpeg", "RikazPalmR3.jpeg"]),
    "P006_L": ("Left", ["SaifPalmL1.jpeg", "SaifPalmL2.jpeg", "SaifPalmL3.jpeg"]),
    "P006_R": ("Right", ["SaifPalmR.jpeg", "SaifPalmR1.jpeg", "SaifPalmR3.jpeg"]),
}

EVALUATION = {
    "P001_L": ["adheebL.jpeg", "palmL.jpeg"],
    "P001_R": ["adheebR.jpeg", "palmR1.jpeg"],
    "P002_L": ["aftheerL.jpeg", "AftheerPalmL3.jpeg"],
    "P002_R": ["aftheerRight.jpeg", "AftheerPalmR.jpeg"],
    "P003_L": ["akmalL.jpeg", "AkmalPalmL4.jpeg"],
    "P004_R": ["rifkyR.jpeg", "rifkyR1.jpeg"],
    "P005_L": ["RikazL.jpeg", "RikazPalmL3.jpeg"],
    "P005_R": ["rikazR.jpeg", "RikazPalmR.jpeg"],
    "P006_L": ["saifL.jpeg", "SaifPalmL.jpeg"],
    "P006_R": ["saifR.jpeg", "SaifPalmR4.jpeg"],
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pipeline = Pipeline(load_config())
    templates = {}
    trials = []
    failures = []

    try:
        print("Building enrolment templates...")
        for identity, (hand, filenames) in ENROLLMENT.items():
            samples = []
            for filename in filenames:
                try:
                    samples.append(
                        pipeline.process((TRAIN / filename).read_bytes(), hand, False).features
                    )
                except InvalidImage as exc:
                    print(f"Rejected enrolment {filename}: {exc}")

            if len(samples) < 3:
                raise RuntimeError(f"{identity}: fewer than 3 valid enrolment images.")

            templates[identity] = {
                "hand": hand,
                "features": aggregate(samples),
            }
            print(f"{identity}: {len(samples)} enrolment images")

        print("\nProcessing 20 evaluation images...")
        for actual_id, filenames in EVALUATION.items():
            hand = templates[actual_id]["hand"]

            for filename in filenames:
                start = perf_counter()
                try:
                    sample = pipeline.process(
                        (EVAL / filename).read_bytes(), hand, False
                    )
                    sample_features = sample.features
                    error = ""
                    print(f"PASS: {filename}")
                except (InvalidImage, OSError) as exc:
                    sample_features = None
                    error = str(exc)
                    failures.append({"image": filename, "reason": error})
                    print(f"FAIL: {filename}: {error}")

                elapsed = round((perf_counter() - start) * 1000, 2)

                for claimed_id, enrolled in templates.items():
                    record = {
                        "actual_id": actual_id,
                        "claimed_id": claimed_id,
                        "genuine": actual_id == claimed_id,
                        "image": filename,
                        "reason": error,
                        "duration_ms": elapsed,
                    }
                    for method in METHODS:
                        record[method] = None

                    if sample_features is not None:
                        record.update(
                            compare(
                                sample_features,
                                enrolled["features"],
                                pipeline.config.line_weight,
                            )
                        )
                    trials.append(record)

        results = {
            "evaluation_type": "Two-image preliminary baseline; threshold not independently calibrated",
            "participants": 6,
            "hand_templates": len(templates),
            "fresh_evaluation_images": 20,
            "comparisons": len(trials),
            "failed_images": failures,
            "threshold": THRESHOLD,
            "methods": {
                method: metrics(trials, method, THRESHOLD)
                for method in METHODS
            },
            "limitations": [
                "Two evaluation captures per enrolled hand.",
                "Threshold 0.85 is exploratory, not validation-calibrated.",
                "This is a development baseline, not an independent final test.",
            ],
        }

        with (OUT / "trials.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(trials[0]))
            writer.writeheader()
            writer.writerows(trials)

        with (OUT / "results.json").open("w", encoding="utf-8") as f:
            json.dump(results, f, indent=2, allow_nan=False)

        print("\n========== TWO-IMAGE BASELINE ==========")
        print(f"Images: 20")
        print(f"Comparisons: {len(trials)}")
        print(f"Acquisition failures: {len(failures)}")
        print(f"Threshold: {THRESHOLD}")

        for method, result in results["methods"].items():
            print(f"\n{method.upper()}")
            for key in (
                "genuine_trials", "impostor_trials", "FAR", "FRR",
                "accuracy", "balanced_accuracy", "failure_to_acquire",
            ):
                print(f"{key}: {result[key]}")

        print(f"\nSaved to: {OUT}")

    finally:
        pipeline.detector.close()


if __name__ == "__main__":
    main()
