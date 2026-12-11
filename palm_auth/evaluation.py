"""Threshold fitting on validation only; no test-driven selection."""
import numpy as np

METHODS = ("lines", "lbp", "fusion")


def metrics(trials, method, threshold):
    valid = [r for r in trials if r.get(method) is not None]
    genuine = [r for r in valid if r["genuine"]]
    impostor = [r for r in valid if not r["genuine"]]
    tp = sum(r[method] >= threshold for r in genuine)
    fp = sum(r[method] >= threshold for r in impostor)
    fn, tn = len(genuine)-tp, len(impostor)-fp
    invalid_g = sum(r.get(method) is None and r["genuine"] for r in trials)
    invalid_i = sum(r.get(method) is None and not r["genuine"] for r in trials)
    return {"threshold":float(threshold), "genuine_trials":len(genuine), "impostor_trials":len(impostor),
            "invalid_genuine":invalid_g, "invalid_impostor":invalid_i,
            "FAR":fp/len(impostor) if impostor else None, "FRR":fn/len(genuine) if genuine else None,
            "accuracy":(tp+tn)/len(valid) if valid else None,
            "balanced_accuracy":0.5*(tp/len(genuine)+tn/len(impostor)) if genuine and impostor else None,
            "failure_to_acquire":(invalid_g+invalid_i)/len(trials) if trials else None,
            "end_to_end_genuine_reject_rate":(fn+invalid_g)/(len(genuine)+invalid_g) if len(genuine)+invalid_g else None,
            "mean_latency_ms":float(np.mean([r["duration_ms"] for r in trials])) if trials else None,
            "confusion_matrix":{"true_accept":tp,"false_reject":fn,"false_accept":fp,"true_reject":tn}}


def calibrate(trials, method):
    valid = [r for r in trials if r.get(method) is not None]
    if not any(r["genuine"] for r in valid) or not any(not r["genuine"] for r in valid):
        raise ValueError("Calibration needs usable genuine and impostor validation trials.")
    values = sorted(set(float(r[method]) for r in valid))
    # Include accepting all and rejecting all, even when a similarity is exactly 1.
    candidates = [0.0] + [(a+b)/2 for a,b in zip(values, values[1:])] + [float(np.nextafter(values[-1], np.inf))]
    rows = [metrics(trials, method, t) for t in candidates]
    best = min(rows, key=lambda r: ((r["FAR"]+r["FRR"])/2, r["FAR"], -r["threshold"]))
    return best, [{"threshold":r["threshold"],"FAR":r["FAR"],"FRR":r["FRR"]} for r in rows]
