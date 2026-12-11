import csv
import json
from pathlib import Path
from time import perf_counter

from palm_auth.config import load_config
from palm_auth.pipeline import Pipeline, InvalidImage
from palm_auth.features import aggregate, compare
from palm_auth.evaluation import METHODS, metrics

ROOT = Path(__file__).resolve().parents[1]
TRAIN = ROOT / "palmImages" / "TRAIN"
EVAL = ROOT / "palmImages" / "EVALUATION"
OUT = ROOT / "output" / "pilot_evaluation"
THRESHOLD = 0.85

# Each template represents one specific person's physical hand.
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

# One fresh evaluation image for each enrolled hand.
EVALUATION = {
    "P001_L": "adheebL.jpeg",
    "P001_R": "adheebR.jpeg",
    "P002_L": "aftheerL.jpeg",
    "P002_R": "aftheerRight.jpeg",
    "P003_L": "akmalL.jpeg",
    "P004_R": "rifkyR.jpeg",
    "P005_L": "RikazL.jpeg",
    "P005_R": "rikazR.jpeg",
    "P006_L": "saifL.jpeg",
    "P006_R": "saifR.jpeg",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pipeline = Pipeline(load_config())
    templates = {}
    trials = []

    try:
        print("Building enrolment templates...")
        for identity, (hand, filenames) in ENROLLMENT.items():
            samples = []
            for filename in filenames:
                path = TRAIN / filename
                if not path.is_file():
                    raise FileNotFoundError(f"Missing enrolment image: {path}")
                try:
                    samples.append(
                        pipeline.process(path.read_bytes(), hand, False).features
                    )
                except InvalidImage as exc:
                    print(f"Rejected enrolment {filename}: {exc}")

            if len(samples) < 3:
                raise RuntimeError(
                    f"{identity}: only {len(samples)} valid enrolment images; need 3."
                )

            templates[identity] = {
                "hand": hand,
                "features": aggregate(samples),
            }
            print(f"{identity}: template built from {len(samples)} images")

        print("\nProcessing fresh evaluation images...")
        for actual_id, filename in EVALUATION.items():
            hand = templates[actual_id]["hand"]
            path = EVAL / filename

            if not path.is_file():
                raise FileNotFoundError(f"Missing evaluation image: {path}")

            start = perf_counter()
            try:
                sample = pipeline.process(path.read_bytes(), hand, False)
                sample_features = sample.features
                error = ""
            except InvalidImage as exc:
                sample_features = None
                error = str(exc)
                print(f"Rejected evaluation {filename}: {error}")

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
            "evaluation_type": "Preliminary pilot; not independently calibrated",
            "participants": 6,
            "hand_templates": len(templates),
            "fresh_evaluation_images": len(EVALUATION),
            "threshold": THRESHOLD,
            "methods": {
                method: metrics(trials, method, THRESHOLD)
                for method in METHODS
            },
            "limitations": [
                "One fresh evaluation image per enrolled hand.",
                "Threshold 0.85 is exploratory, not validation-calibrated.",
                "Results are preliminary and are not a formal accuracy claim.",
            ],
        }

        with (OUT / "trials.csv").open(
            "w", newline="", encoding="utf-8"
        ) as handle:
            writer = csv.DictWriter(handle, fieldnames=list(trials[0]))
            writer.writeheader()
            writer.writerows(trials)

        with (OUT / "results.json").open("w", encoding="utf-8") as handle:
            json.dump(results, handle, indent=2, allow_nan=False)

        print("\n========== PILOT EVALUATION RESULTS ==========")
        print(f"Hand templates: {len(templates)}")
        print(f"Evaluation images: {len(EVALUATION)}")
        print(f"Comparisons: {len(trials)}")
        print(f"Exploratory threshold: {THRESHOLD}")

        for method, result in results["methods"].items():
            print(f"\n{method.upper()}")
            for key in (
                "genuine_trials", "impostor_trials", "FAR", "FRR",
                "accuracy", "balanced_accuracy",
                "failure_to_acquire", "end_to_end_genuine_reject_rate",
            ):
                print(f"{key}: {result[key]}")

        print(f"\nSaved results to: {OUT}")
    finally:
        pipeline.detector.close()


if __name__ == "__main__":
    main()