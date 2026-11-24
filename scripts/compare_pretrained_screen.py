"""Compare pretrained screening/blends to deployed CatBoost on identical OOF rows."""
import argparse
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from patient_risk.data import LABELS
from patient_risk.experiments.pretrained import (aligned_reference, checkpoint_read,
    configure_runtime, patient_subset, score, task_data)
from patient_risk.io import read_json, write_json


def blend(task, baseline, candidate, weight):
    if not 0 <= weight <= 1:
        raise ValueError("Blend weight must be 0..1")
    if task == "los":
        return {"prediction": (1-weight)*baseline["prediction"]+weight*candidate["prediction"]}
    probabilities = (1-weight)*baseline["probabilities"]+weight*candidate["probabilities"]
    return {"prediction": np.array(LABELS)[probabilities.argmax(axis=1)], "early": probabilities[:, 0]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--reference", default="452996191a04")
    args = parser.parse_args()
    if not all(re.fullmatch(r"[a-f0-9]{12}", value) for value in [args.experiment, args.reference]):
        raise ValueError("Invalid experiment ID")
    configure_runtime(ROOT, 2)
    from patient_risk.reporting import markdown_table
    output = ROOT / "reports/extensions/pretrained" / args.experiment
    manifest = read_json(output / "manifest.json")
    reference_output = ROOT / "reports/extensions/pretrained" / args.reference
    reference_manifest = read_json(reference_output / "manifest.json")
    promotion = read_json(reference_output / "promotion.json")
    if read_json(output / "status.json")["state"] != "complete":
        raise ValueError("Only completed screening may be compared")
    if manifest["base_run"] != reference_manifest["base_run"] or manifest["folds_sha256"] != reference_manifest["folds_sha256"]:
        raise ValueError("Experiments use different data/folds")
    config, rows = manifest["config"], []
    for task in ["los", "readmission"]:
        frame, _, y, folds = task_data(ROOT, manifest["base_run"], task)
        reference_name = promotion["tasks"][task]["model"]
        for fold in config["folds"]:
            indices = patient_subset(frame, np.flatnonzero(folds == fold), config["validation_limit"], config["seed"]+fold)
            baseline_path = ROOT / f"artifacts/pretrained/{args.reference}/{task}_{reference_name}_fold{fold}/oof.npz"
            baseline = aligned_reference(baseline_path, indices)
            for candidate in config["candidates"]:
                if task not in candidate.get("tasks", ["los", "readmission"]):
                    continue
                folder = ROOT / f"artifacts/pretrained/{args.experiment}/{task}_{candidate['name']}_fold{fold}"
                prediction = checkpoint_read(folder / "oof.npz", indices)
                if prediction is None:
                    raise ValueError("Missing verified screening predictions")
                for weight in [0., .1, .25, .5, .75, 1.]:
                    rows.append({"task": task, "candidate": candidate["name"], "pretrained_weight": weight,
                        "fold": fold, "rows": len(indices), **score(task, y[indices], blend(task, baseline, prediction, weight))})
    detail = pd.DataFrame(rows)
    detail.to_csv(output / "screen_against_deployed.csv", index=False)
    summary = []
    for (task, candidate, weight), group in detail.groupby(["task", "candidate", "pretrained_weight"]):
        row = {"task": task, "candidate": candidate, "pretrained_weight": weight, "folds": group.fold.nunique(), "rows": int(group.rows.sum())}
        for metric in (["mae", "rmse"] if task == "los" else ["macro_f1", "early_ap"]):
            row[metric+"_mean"] = group[metric].mean()
            row[metric+"_std"] = group[metric].std()
        summary.append(row)
    table = pd.DataFrame(summary)
    table.to_csv(output / "screen_against_deployed_summary.csv", index=False)
    write_json(output / "screen_scope.json", {"reference_experiment": args.reference,
        "same_oof_rows": True, "promotion_allowed": False, "scope": "Post-hoc screening on validation subsets, including explored blend weights; not independent validation"})
    (output / "SCREEN_COMPARISON.md").write_text("# Đối chiếu trên cùng hồ sơ OOF\n\n"+
        f"Mốc đối chiếu là CatBoost của lượt `{args.reference}`, dùng dự báo ngoài fold đã lưu, không dùng model refit toàn development.\n\n"+
        markdown_table(table)+"\n\nTrọng số 0 là CatBoost; 1 là pretrained; các giá trị giữa là phối hợp đầu ra. Đây là thăm dò sau khi xem screening trên tập con validation. Không so trực tiếp điểm trên tập con với điểm full 80 nghìn lượt, không dùng bảng này để tự động triển khai. Cần xác minh cấu hình được chọn trên đầy đủ validation.\n", encoding="utf-8")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
