"""Run with: python -m scripts.evaluate --manifest private/dataset.csv"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from palm_auth.config import ROOT, load_config
from palm_auth.pipeline import Pipeline, InvalidImage, decode
from palm_auth.features import aggregate, compare
from palm_auth.evaluation import METHODS, calibrate, metrics
from palm_auth.storage import now, validate_id


def read_manifest(path):
    path = Path(path).resolve()
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or not {"user_id","hand","split","path","consent","mirrored"}.issubset(rows[0]):
        raise ValueError("Manifest requires user_id,hand,split,path,consent,mirrored columns.")
    seen = set()
    for row in rows:
        validate_id(row["user_id"])
        if row["split"] not in {"enroll","validation","test"} or row["hand"] not in {"Left","Right"}:
            raise ValueError("Invalid split or hand in manifest.")
        if row["consent"].lower() != "yes" or row["mirrored"].lower() not in {"true","false"}:
            raise ValueError("Each row needs explicit consent=yes and mirrored=true/false.")
        row["mirrored"] = row["mirrored"].lower() == "true"
        row["file"] = (path.parent / row["path"]).resolve()
        if not row["file"].is_file():
            raise ValueError(f"Missing sample: {row['path']}")
        data = row["file"].read_bytes()
        # Exact decoded-image duplicates are rejected across all splits/identities.
        # Invalid files are still counted as failed acquisitions in validation/test.
        try:
            rgb = decode(data, row["mirrored"])
            digest = hashlib.sha256(str(rgb.shape).encode()+rgb.tobytes()).hexdigest()
        except InvalidImage:
            digest = hashlib.sha256(data).hexdigest()
        if digest in seen:
            raise ValueError("Duplicate sample content detected. Enrollment, validation and test must be independent captures.")
        seen.add(digest)
    people = sorted({r["user_id"] for r in rows})
    if len(people) < 2:
        raise ValueError("At least two participants are needed for impostor trials; use ten for the assessment.")
    for person in people:
        records = [r for r in rows if r["user_id"] == person]
        if len({r["hand"] for r in records}) != 1:
            raise ValueError(f"Keep the same physical hand for {person}.")
        for split, minimum in [("enroll",3),("validation",1),("test",2)]:
            if sum(r["split"] == split for r in records) < minimum:
                raise ValueError(f"{person}: need at least {minimum} {split} samples.")
    return rows


def score_split(rows, split, templates, pipeline):
    trials = []
    for row in rows:
        if row["split"] != split:
            continue
        for claimed, enrolled in templates.items():
            start = perf_counter()
            record = {"split":split,"actual_id":row["user_id"],"claimed_id":claimed,
                      "genuine":claimed == row["user_id"], **dict.fromkeys(METHODS), "reason":""}
            try:
                sample = pipeline.process(row["file"].read_bytes(), enrolled["hand"], row["mirrored"])
                record.update(compare(sample.features, enrolled["features"], pipeline.config.line_weight))
            except InvalidImage as exc:
                record["reason"] = str(exc)
            record["duration_ms"] = round((perf_counter()-start)*1000,2)
            trials.append(record)
    return trials


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix+".tmp")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def run(manifest, output):
    rows = read_manifest(manifest)
    pipeline = Pipeline(load_config())
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    templates = {}
    try:
        for person in sorted({r["user_id"] for r in rows}):
            records = [r for r in rows if r["user_id"] == person and r["split"] == "enroll"]
            samples = [pipeline.process(r["file"].read_bytes(), r["hand"], r["mirrored"]) for r in records]
            templates[person] = {"hand":records[0]["hand"], "features":aggregate([s.features for s in samples])}
        validation = score_split(rows, "validation", templates, pipeline)
        selected, curves = {}, {}
        for method in METHODS:
            selected[method], curves[method] = calibrate(validation, method)
        calibration = {"pipeline":pipeline.fingerprint, "created_at":now(), "source":"validation-only",
                       "manifest_sha256":hashlib.sha256(Path(manifest).read_bytes()).hexdigest(),
                       "selection":"Minimum balanced error; tie-break lower FAR then higher threshold",
                       "methods":selected, "validation_curves":curves}
        # Persist the selected thresholds BEFORE opening test samples for feature extraction.
        save_json(output / "calibration.json", calibration)
        testing = score_split(rows, "test", templates, pipeline)
        summary = {"created_at":now(), "pipeline":pipeline.fingerprint, "participants":len(templates),
                   "validation":selected,
                   "test":{m:metrics(testing,m,selected[m]["threshold"]) for m in METHODS},
                   "latency_scope":"Read, decode, detect, preprocess, extract, match per attempt; excludes UI and audit write",
                   "invalid_policy":"Biometric FAR/FRR exclude invalid acquisitions; FTA and end-to-end genuine rejection reported separately."}
        save_json(output / "results.json", summary)
        with (output / "trials.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(validation[0]))
            writer.writeheader()
            writer.writerows(validation+testing)
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(1,2,figsize=(11,4))
        for method, curve in curves.items():
            axes[0].plot([r["FAR"] for r in curve],[1-r["FRR"] for r in curve],label=method)
        axes[0].set(xlabel="False accept rate",ylabel="True accept rate",title="Validation ROC / threshold sweep",xlim=(0,1),ylim=(0,1.02))
        axes[0].legend()
        for genuine, label in [(True,"Genuine"),(False,"Impostor")]:
            values = [r["fusion"] for r in testing if r["genuine"]==genuine and r["fusion"] is not None]
            axes[1].hist(values,bins=np.linspace(0,1,21),alpha=.6,label=label)
        axes[1].axvline(selected["fusion"]["threshold"],color="black",linestyle="--",label="Frozen threshold")
        axes[1].set(xlabel="Fusion similarity",ylabel="Trials",title="Independent test score distribution")
        axes[1].legend()
        fig.tight_layout()
        fig.savefig(output / "evaluation.png",dpi=160)
        plt.close(fig)
        print(f"Evaluation complete: {output.resolve()}")
        print("Review results, then copy calibration.json to private/calibration.json to activate it in the app.")
    finally:
        pipeline.detector.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "evaluation")
    args = parser.parse_args()
    try:
        run(args.manifest, args.output)
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"Evaluation stopped: {exc}\n")
