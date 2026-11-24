"""Post-hoc pilot exploration of class-prior decision adjustment, never promotion."""
import argparse
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from patient_risk.data import LABELS
from patient_risk.experiments.pretrained import checkpoint_read, score, task_data, patient_subset
from patient_risk.experiments.pretrained import configure_runtime
from patient_risk.io import read_json
from patient_risk.reporting import markdown_table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", required=True)
    args = parser.parse_args()
    configure_runtime(ROOT, 2)
    output = ROOT / "reports/extensions/pretrained" / args.experiment
    manifest = read_json(output / "manifest.json")
    config = manifest["config"]
    if config.get("validation_limit") is None:
        raise ValueError("This exploration is restricted to explicitly labeled pilots")
    frame, _, y, folds = task_data(ROOT, manifest["base_run"], "readmission")
    rows = []
    for fold in config["folds"]:
        train = np.flatnonzero(folds != fold)
        validation = patient_subset(frame, np.flatnonzero(folds == fold), config["validation_limit"], config["seed"]+fold)
        priors = np.array([(y[train] == label).mean() for label in LABELS])
        for candidate in config["candidates"]:
            path = ROOT / f"artifacts/pretrained/{args.experiment}/readmission_{candidate['name']}_fold{fold}/oof.npz"
            prediction = checkpoint_read(path, validation)
            if prediction is None:
                continue
            raw_scores = prediction["probabilities"] * priors**candidate.get("decision_prior_power", 0.)
            raw_scores /= raw_scores.sum(axis=1, keepdims=True)
            for power in [0., .25, .5, .75, 1.]:
                scores = raw_scores / priors**power
                scores /= scores.sum(axis=1, keepdims=True)
                adjusted = {"prediction": np.array(LABELS)[scores.argmax(axis=1)], "early": scores[:, 0]}
                rows.append({"model": candidate["name"], "fold": fold, "prior_power": power,
                    "rows": len(validation), **score("readmission", y[validation], adjusted)})
    table = pd.DataFrame(rows)
    table.to_csv(output / "pilot_prior_screen.csv", index=False)
    (output / "PILOT_PRIORS.md").write_text("# Điều chỉnh quyết định theo prior lớp\n\n"+
        markdown_table(table)+"\n\nThăm dò sau khi xem pilot, không phải kết quả độc lập hoặc điều kiện triển khai. Prior chỉ tính từ phần học của fold; nhãn validation không dùng tính trọng số. Các điểm sau điều chỉnh không phải xác suất đã hiệu chỉnh. Cần xác minh cấu hình trên đầy đủ fold trước khi thay model.\n", encoding="utf-8")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
