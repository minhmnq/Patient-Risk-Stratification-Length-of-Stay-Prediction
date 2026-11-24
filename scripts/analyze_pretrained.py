"""Verify complete OOF coverage, apply fixed promotion gates, optionally refit."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re
import sys

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from patient_risk.data import LABELS
from patient_risk.evaluation import los_groups, patient_bootstrap
from patient_risk.experiments.bootstrap import classification_patient_bootstrap
from patient_risk.experiments.pretrained import (checkpoint_read, configure_runtime,
    create_model, numeric_frame, patient_subset, reference_predictions, score, task_data)
from patient_risk.io import digest, read_json, write_json
configure_runtime(ROOT, 2)
from patient_risk.reporting import markdown_table


def promotion_gate(task, candidate, baseline, rules):
    metric = "mae" if task == "los" else "macro_f1"
    if len(candidate) != 5 or set(candidate.fold) != set(range(5)) or set(baseline.fold) != set(range(5)):
        return {"approved": False, "reason": "incomplete_folds"}
    left = candidate.set_index("fold").sort_index()
    right = baseline.set_index("fold").sort_index()
    if not left.n_validation.equals(right.n_validation):
        return {"approved": False, "reason": "different_validation_rows"}
    difference = left[metric].mean()-right[metric].mean()
    wins = int((left[metric] < right[metric]).sum() if task == "los" else (left[metric] > right[metric]).sum())
    gain = -difference/right[metric].mean() if task == "los" else difference
    minimum = rules["los_minimum_relative_mae_gain"] if task == "los" else rules["readmission_minimum_macro_f1_gain"]
    ap_difference = float(left.early_ap.mean()-right.early_ap.mean()) if task == "readmission" else None
    ap_ok = task == "los" or ap_difference >= rules["readmission_minimum_early_ap_difference"]
    return {"approved": bool(gain >= minimum and wins >= rules["minimum_winning_folds"] and ap_ok),
            "gain": float(gain), "minimum_gain": minimum, "winning_folds": wins,
            "candidate_cv_mean": float(left[metric].mean()), "current_cv_mean": float(right[metric].mean()),
            "early_ap_difference": ap_difference,
            "metric": metric, "gain_units": "relative MAE reduction" if task == "los" else "absolute Macro-F1 increase"}


def collect_oof(folder, frame, folds):
    predictions = None
    coverage = np.zeros(len(frame), dtype=int)
    for fold in range(5):
        indices = np.flatnonzero(folds == fold)
        part = checkpoint_read(folder(fold) / "oof.npz", indices)
        if part is None:
            raise ValueError("Missing full-validation checkpoint")
        if predictions is None:
            predictions = {key: np.empty((len(frame), *value.shape[1:]), dtype=value.dtype) for key, value in part.items()}
        for key in predictions:
            predictions[key][indices] = part[key]
        coverage[indices] += 1
    if not np.all(coverage == 1):
        raise ValueError("OOF coverage is not exactly once")
    return predictions


def analyze(experiment_id, refit=False, bootstrap_repeats=300):
    if not re.fullmatch(r"[a-f0-9]{12}", experiment_id):
        raise ValueError("Invalid experiment ID")
    output = ROOT / "reports/extensions/pretrained" / experiment_id
    artifacts = ROOT / "artifacts/pretrained" / experiment_id
    manifest = read_json(output / "manifest.json")
    config, base_id = manifest["config"], manifest["base_run"]
    configure_runtime(ROOT, config["threads"])
    if read_json(output / "status.json")["state"] != "complete":
        raise ValueError("Benchmark is not complete")
    if config.get("validation_limit") is not None or set(config["folds"]) != set(range(5)):
        raise ValueError("Pilot results cannot be promoted")
    rules_path = ROOT / "configs/pretrained_promotion.json"
    rules = read_json(rules_path)
    results = pd.read_csv(output / "cv_results.csv")
    promotion = {"experiment_id": experiment_id, "rules_sha256": digest(rules_path),
                 "scope": "Development grouped CV after selection; no new independent test", "tasks": {}}
    candidates = {row["name"]: row for row in config["candidates"]}
    for task in ["los", "readmission"]:
        current = "current_hgb" if task == "los" else "current_rf"
        rows = results[results.task == task]
        metric = "mae" if task == "los" else "macro_f1"
        means = rows[rows.model.isin(candidates)].groupby("model")[metric].mean().sort_values(ascending=task=="los")
        if means.empty:
            raise ValueError("No candidate results")
        name = str(means.index[0])
        decision = promotion_gate(task, rows[rows.model == name], rows[rows.model == current], rules)
        decision.update(model=name, pretrained=candidates[name]["kind"] in {"tabicl", "tabpfn"}, deployed=False)
        frame, features, y, folds = task_data(ROOT, base_id, task)
        features = numeric_frame(features)
        prediction = collect_oof(lambda fold: artifacts / f"{task}_{name}_fold{fold}", frame, folds)
        baseline = {}
        for fold in range(5):
            indices = np.flatnonzero(folds == fold)
            part = reference_predictions(ROOT, base_id, config["reference_los_extension"], task, fold, indices)[current]
            for key, value in part.items():
                if key not in baseline:
                    baseline[key] = np.empty((len(frame), *value.shape[1:]), dtype=value.dtype)
                baseline[key][indices] = value
        decision["pooled_oof"] = score(task, y, prediction)
        decision["current_pooled_oof"] = score(task, y, baseline)
        if task == "readmission":
            interval = classification_patient_bootstrap(y, prediction["prediction"], frame.patient_nbr,
                baseline["prediction"], prediction["early"], baseline["early"], bootstrap_repeats, config["seed"])
        else:
            interval = patient_bootstrap(y, prediction["prediction"], frame.patient_nbr,
                baseline["prediction"], "regression", bootstrap_repeats, config["seed"])
        interval["difference_from_current"] = interval.pop("difference_from_dummy")
        interval["scope"] = "Exploratory OOF after model selection; ignores selection uncertainty and dependence between fold training sets"
        write_json(output / f"{task}_oof_intervals.json", interval)
        if task == "los":
            pd.DataFrame(los_groups(y, prediction["prediction"])).to_csv(output / "los_groups.csv", index=False)
        if decision["approved"] and refit:
            context = patient_subset(frame, np.arange(len(frame)), candidates[name].get("context_rows"), config["seed"]+100)
            with threadpool_limits(limits=config["threads"]):
                model = create_model(candidates[name], task, features, config, ROOT)
                model.fit(features.iloc[context], y[context])
            if task == "readmission" and candidates[name].get("decision_prior_power", 0):
                from patient_risk.serving.adjusted import PriorAdjustedClassifier
                power = candidates[name]["decision_prior_power"]
                weights = {label: float((y == label).mean()**(-power)) for label in LABELS}
                model = PriorAdjustedClassifier(model, weights)
            destination = artifacts / f"{task}_selected_model.joblib"
            joblib.dump(model, destination)
            decision.update(model_file=destination.relative_to(ROOT).as_posix(), model_sha256=digest(destination),
                            features=list(features), context_rows=len(context), fitted_on="development only",
                            versions=manifest["versions"], candidate=candidates[name])
            print(f"Refitted {task}/{name}, {len(context)} development rows", flush=True)
        promotion["tasks"][task] = decision
        write_json(output / "promotion.json", promotion)
        print(task, decision, flush=True)
    table = [{"task": task, **{key: value for key, value in decision.items() if key in
        ["model", "approved", "candidate_cv_mean", "current_cv_mean", "gain", "winning_folds"]}}
        for task, decision in promotion["tasks"].items()]
    (output / "PROMOTION.md").write_text("# Đối chiếu trước khi thay mô hình\n\n"+markdown_table(pd.DataFrame(table))+
        "\n\nNgưỡng được ghi trước lượt full trong configs/pretrained_promotion.json. Đây là kết quả development sau lựa chọn; chưa có kiểm chứng test độc lập mới. Bootstrap OOF chỉ thăm dò và không bao gồm bất định chọn mô hình. `approved` chỉ là qua điều kiện kỹ thuật, không phải đã triển khai hoặc đã xác nhận lâm sàng.\n", encoding="utf-8")
    return promotion


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", required=True)
    parser.add_argument("--refit", action="store_true")
    parser.add_argument("--bootstrap-repeats", type=int, default=300)
    args = parser.parse_args()
    analyze(args.experiment, args.refit, args.bootstrap_repeats)
