"""Verify optimized CI computation against the already saved full OOF result."""
import argparse
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from analyze_pretrained import collect_oof
from patient_risk.experiments.bootstrap import classification_patient_bootstrap
from patient_risk.experiments.pretrained import reference_predictions, task_data
from patient_risk.io import read_json, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", required=True)
    args = parser.parse_args()
    output = ROOT / "reports/extensions/pretrained" / args.experiment
    manifest = read_json(output / "manifest.json")
    selected = read_json(output / "promotion.json")["tasks"]["readmission"]["model"]
    expected = read_json(output / "readmission_oof_intervals.json")
    frame, _, y, folds = task_data(ROOT, manifest["base_run"], "readmission")
    prediction = collect_oof(lambda fold: ROOT / f"artifacts/pretrained/{args.experiment}/readmission_{selected}_fold{fold}", frame, folds)
    baseline = {}
    for fold in range(5):
        indices = np.flatnonzero(folds == fold)
        part = reference_predictions(ROOT, manifest["base_run"], manifest["config"]["reference_los_extension"], "readmission", fold, indices)["current_rf"]
        for key, values in part.items():
            if key not in baseline:
                baseline[key] = np.empty(len(frame), dtype=values.dtype)
            baseline[key][indices] = values
    started = time.monotonic()
    actual = classification_patient_bootstrap(y, prediction["prediction"], frame.patient_nbr,
        baseline["prediction"], prediction["early"], baseline["early"], expected["repeats_used"], manifest["config"]["seed"])
    elapsed = time.monotonic()-started
    actual["difference_from_current"] = actual.pop("difference_from_dummy")
    maximum_error = 0.
    assert actual["repeats_used"] == expected["repeats_used"]
    for field in ["metrics", "difference_from_current"]:
        for metric, bounds in expected[field].items():
            error = float(np.max(np.abs(np.asarray(actual[field][metric])-bounds)))
            maximum_error = max(maximum_error, error)
            assert error < 1e-12, (field, metric, error)
    result = {"rows": len(y), "repeats": actual["repeats_used"], "seconds": elapsed,
              "maximum_absolute_interval_difference": maximum_error, "verified": True}
    write_json(output / "fast_bootstrap_verification.json", result)
    print(result)


if __name__ == "__main__":
    main()
