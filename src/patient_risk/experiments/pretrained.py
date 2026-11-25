"""Resource-bounded, resumable pretrained/boosting comparison on development only.

The original patient split, feature timing and five folds are immutable. Pilot
subsets are explicitly ineligible for promotion. Optional model dependencies
are imported only in workers, so the original demo environment stays usable.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import sys
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from patient_risk.data import (COUNTS, LABELS, assert_disjoint, discharge_features,
                               readmission_mask)
from patient_risk.evaluation import class_metrics, regression_metrics
from patient_risk.experiments.los import development_data
from patient_risk.io import digest, read_json, write_json
from patient_risk.models import preprocessing


def configure_runtime(root, threads):
    for key, value in {
        "HF_HOME": root / "artifacts/huggingface", "HF_HUB_DISABLE_TELEMETRY": "1",
        "HF_HUB_DISABLE_SYMLINKS_WARNING": "1", "TABPFN_MODEL_CACHE_DIR": root / "artifacts/tabpfn",
        "OMP_NUM_THREADS": threads, "MKL_NUM_THREADS": threads,
        "TOKENIZERS_PARALLELISM": "false", "MPLCONFIGDIR": root / ".delivery-cache/matplotlib",
        "SKB_DATA_DIRECTORY": root / "artifacts/skrub",
    }.items():
        os.environ[key] = str(value)


def task_data(root, base_id, task):
    base = root / "reports/runs" / base_id
    frame, features, folds = development_data(root, base)
    if task == "los":
        return frame, features, frame.time_in_hospital.to_numpy(), folds
    if task != "readmission":
        raise ValueError("Unknown task")
    frame = frame.loc[readmission_mask(frame)].reset_index(drop=True)
    assignments = pd.read_csv(base / "classification/fold_assignment.csv")
    if not np.array_equal(frame.encounter_id, assignments.encounter_id) or not np.array_equal(frame.patient_nbr, assignments.patient_nbr):
        raise ValueError("Classification order differs from frozen patient folds")
    folds = assignments.fold.to_numpy()
    if not assignments.groupby("patient_nbr").fold.nunique().eq(1).all():
        raise ValueError("Patient crosses classification folds")
    return frame, discharge_features(frame), frame.readmitted.to_numpy(), folds


def patient_subset(frame, indices, limit, seed):
    """Deterministic, outcome-blind patient sampling with a bounded row context.

    Selection reads patient IDs only, never y. A final patient's rows may be
    truncated at the row cap; no rows from any validation patient enter context.
    """
    indices = np.asarray(indices, dtype=int)
    if limit is None or len(indices) <= limit:
        return indices.copy()
    if limit < 1:
        raise ValueError("Row limit must be positive")
    patients = frame.iloc[indices].patient_nbr.to_numpy()
    ordered = np.random.default_rng(seed).permutation(np.unique(patients))
    groups = {}
    for index, patient in zip(indices, patients):
        groups.setdefault(patient, []).append(index)
    selected = []
    for patient in ordered:
        selected.extend(groups[patient])
        if len(selected) >= limit:
            break
    return np.sort(np.asarray(selected[:limit], dtype=int))


def aligned_reference(path, indices):
    with np.load(path, allow_pickle=False) as saved:
        original = saved["indices"]
        if len(np.unique(original)) != len(original):
            raise ValueError("Reference has duplicate indices")
        positions = pd.Index(original).get_indexer(indices)
        if (positions < 0).any():
            raise ValueError("Reference does not cover validation rows")
        result = {key: saved[key][positions] for key in saved.files if key != "indices"}
    return result


def reference_predictions(root, base_id, extension, task, fold, indices):
    base = root / "reports/runs" / base_id
    if task == "los":
        references = {"dummy": aligned_reference(base / f"regression/cv_dummy_{fold}.npz", indices)}
        if extension:
            reference = root / f"artifacts/los_extensions/{extension}/hgb_absolute_15_{fold}.npz"
            if reference.is_file():
                references["current_hgb"] = aligned_reference(reference, indices)
        return references
    return {"dummy": aligned_reference(base / f"classification/cv_dummy_{fold}.npz", indices),
            "current_rf": aligned_reference(base / f"classification/cv_random_forest_balanced_{fold}.npz", indices)}


def numeric_frame(features):
    result = features.copy()
    for column in result:
        if column == "age" or column in COUNTS:
            result[column] = pd.to_numeric(result[column], errors="raise").astype(float)
        else:
            result[column] = result[column].astype(object).where(result[column].notna(), np.nan)
    return result


def create_model(candidate, task, features, config, root):
    kind = candidate["kind"]
    if kind == "catboost":
        from catboost import CatBoostClassifier, CatBoostRegressor
        options = {key: candidate[key] for key in ["iterations", "depth", "learning_rate", "l2_leaf_reg"]}
        task_type = str(config.get("catboost_task_type", "CPU")).upper()
        if task_type not in {"CPU", "GPU"}:
            raise ValueError("catboost_task_type must be CPU or GPU")
        options.update(random_seed=config["seed"], thread_count=config["threads"],
                       verbose=False, allow_writing_files=False, task_type=task_type)
        if task_type == "GPU":
            options["devices"] = str(config.get("catboost_devices", "0"))
        if task == "los":
            estimator = CatBoostRegressor(loss_function="MAE", **options)
        else:
            estimator = CatBoostClassifier(loss_function="MultiClass",
                auto_class_weights="Balanced" if candidate.get("balanced") else None, **options)
        return Pipeline([("preprocess", preprocessing(features)), ("model", estimator)])
    if kind == "tabicl":
        import torch
        from tabicl import TabICLClassifier, TabICLRegressor
        torch.set_num_threads(config["threads"])
        checkpoint_config = read_json(root / "configs/pretrained_checkpoints.json")["tabicl"]
        checkpoint_info = next(item for item in checkpoint_config["files"]
                               if ("regressor" if task == "los" else "classifier") in item["name"])
        checkpoint = root / "artifacts/pretrained/checkpoints/tabicl" / checkpoint_info["name"]
        if not checkpoint.is_file() or digest(checkpoint) != checkpoint_info["sha256"]:
            raise ValueError("Run scripts/download_pretrained.py; verified TabICL checkpoint required")
        options = dict(n_estimators=candidate.get("n_estimators", 1), device=config["device"],
            batch_size=1, kv_cache=candidate.get("kv_cache", "repr"), n_jobs=config["threads"], use_amp=False, use_fa3=False,
            random_state=config["seed"], norm_methods=candidate.get("norm_methods", ["none"]),
            model_path=str(checkpoint), allow_auto_download=False,
            disk_offload_dir=str(root / "artifacts/pretrained/offload"))
        estimator = (TabICLRegressor if task == "los" else TabICLClassifier)(**options)
        if candidate.get("string_encoding") == "topics":
            from skrub import GapEncoder, TableVectorizer
            encoder = TableVectorizer(low_cardinality="passthrough", high_cardinality=GapEncoder(
                n_components=candidate.get("text_components", 10), random_state=config["seed"]), n_jobs=1)
            return Pipeline([("string_features", encoder), ("model", estimator)])
        return estimator
    if kind == "tabpfn":
        # An explicit, already obtained checkpoint avoids any browser/login flow.
        family = candidate["checkpoint_family"] + ("_regressor" if task == "los" else "_classifier")
        checkpoint_info = read_json(root / "configs/pretrained_checkpoints.json")[family]["files"][0]
        checkpoint = root / "artifacts/pretrained/checkpoints" / family / checkpoint_info["name"]
        if not checkpoint.is_file() or digest(checkpoint) != checkpoint_info["sha256"]:
            raise ValueError(f"Run scripts/download_pretrained.py --model {family}")
        import torch
        from tabpfn import TabPFNClassifier, TabPFNRegressor
        torch.set_num_threads(config["threads"])
        options = dict(model_path=str(checkpoint), device=config["device"],
                       n_estimators=candidate.get("n_estimators", 1), random_state=config["seed"],
                       n_preprocessing_jobs=1)
        return (TabPFNRegressor if task == "los" else TabPFNClassifier)(**options)
    raise ValueError(f"Unknown model kind: {kind}")


def predict_model(model, task, features, kind, decision_weights=None):
    if task == "los":
        if kind == "tabicl":
            values = np.asarray(model.predict(features, output_type="median"))
            if values.ndim == 2 and values.shape[0] == 1:
                values = values[0]
            values = values.reshape(-1)
        elif kind == "tabpfn":
            values = np.asarray(model.predict(features, output_type="median")).reshape(-1)
        else:
            values = np.asarray(model.predict(features)).reshape(-1)
        values = np.clip(values, 1, 14)
        if len(values) != len(features) or not np.isfinite(values).all():
            raise ValueError("Invalid regression predictions")
        return {"prediction": values}
    scores = np.asarray(model.predict_proba(features))
    classes = list(model.classes_)
    if set(classes) != set(LABELS) or scores.shape != (len(features), 3):
        raise ValueError("Invalid classifier classes or score shape")
    scores = scores[:, [classes.index(label) for label in LABELS]]
    if not np.isfinite(scores).all() or (scores < 0).any() or not np.allclose(scores.sum(axis=1), 1):
        raise ValueError("Invalid classifier scores")
    if decision_weights is not None:
        weights = np.asarray(decision_weights, dtype=float)
        if weights.shape != (3,) or not np.isfinite(weights).all() or (weights <= 0).any():
            raise ValueError("Invalid class-prior decision weights")
        scores = scores * weights
        scores /= scores.sum(axis=1, keepdims=True)
    return {"prediction": np.asarray(LABELS)[scores.argmax(axis=1)].astype(str),
            "early": scores[:, 0], "probabilities": scores}


def score(task, y, prediction):
    return (regression_metrics(y, prediction["prediction"]) if task == "los" else
            class_metrics(y, prediction["prediction"], prediction["early"]))


def eligible_for_selection(config, complete_folds):
    return (config.get("validation_limit") is None and set(config["folds"]) == set(range(5))
            and set(complete_folds) == set(range(5)))


def checkpoint_read(path, indices):
    metadata = path.with_suffix(".json")
    if not path.is_file() or not metadata.is_file():
        return None
    proof = read_json(metadata)
    if digest(path) != proof["sha256"]:
        raise ValueError("Prediction checkpoint checksum differs")
    with np.load(path, allow_pickle=False) as saved:
        if not np.array_equal(saved["indices"], indices):
            raise ValueError("Prediction checkpoint rows differ")
        return {key: saved[key] for key in saved.files if key != "indices"}


def checkpoint_write(path, indices, prediction):
    temporary = path.with_suffix(".tmp.npz")
    np.savez_compressed(temporary, indices=indices, **prediction)
    temporary.replace(path)
    write_json(path.with_suffix(".json"), {"sha256": digest(path), "rows": len(indices)})


def experiment_identity(root, base_id, config):
    kinds = {candidate["kind"] for candidate in config["candidates"]}
    packages = {"numpy", "pandas", "scikit-learn", "catboost"}
    if "tabicl" in kinds:
        packages.update({"torch", "tabicl", "skrub"})
    if "tabpfn" in kinds:
        packages.update({"torch", "tabpfn"})
    identity = {"base_run": base_id, "config": config, "code_sha256": digest(Path(__file__)),
        "checkpoints_sha256": digest(root / "configs/pretrained_checkpoints.json"),
        "base_manifest_sha256": digest(root / f"reports/runs/{base_id}/manifest.json"),
        "folds_sha256": {task: digest(root / f"reports/runs/{base_id}/{task}/fold_assignment.csv")
                         for task in ["classification", "regression"]},
        "versions": {name: importlib.metadata.version(name) for name in sorted(packages)},
        "scope": "Development only. Original test already viewed; no new test evaluation."}
    return hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:12], identity


def update_report(output, rows, config):
    from patient_risk.reporting import markdown_table
    results = pd.DataFrame(rows)
    results.to_csv(output / "cv_results.csv", index=False)
    summaries = []
    for task, metric in [("los", "mae"), ("readmission", "macro_f1")]:
        table = results[results.task == task]
        for name, group in table.groupby("model", sort=True):
            row = {"task": task, "model": name, "folds_complete": int(group.fold.nunique()),
                "validation_rows": int(group.n_validation.sum()),
                "selection_eligible": eligible_for_selection(config, group.fold.tolist()),
                "seconds": float(group.seconds.sum())}
            for column in (["mae", "rmse"] if task == "los" else ["macro_f1", "early_ap"]):
                row[column+"_mean"] = float(group[column].mean())
                row[column+"_std"] = float(group[column].std()) if len(group) > 1 else None
            summaries.append(row)
    summary = pd.DataFrame(summaries)
    summary.to_csv(output / "cv_summary.csv", index=False)
    eligible = summary[summary.selection_eligible]
    selections = {}
    for task, metric in [("los", "mae_mean"), ("readmission", "macro_f1_mean")]:
        table = eligible[eligible.task == task]
        if table.empty:
            continue
        table = table.sort_values([metric, "model"], ascending=[task=="los", True])
        selections[task] = table.iloc[0].model
    expected_pairs = {(task, candidate["name"]) for task in ["los", "readmission"] for candidate in config["candidates"]
                      if task in candidate.get("tasks", ["los", "readmission"])}
    completed_pairs = {(row["task"], row["model"]) for row in summaries if row["selection_eligible"]}
    all_complete = expected_pairs.issubset(completed_pairs)
    new_winner = any(name in {candidate["name"] for candidate in config["candidates"]} for name in selections.values())
    write_json(output / "selection.json", {"selected": selections,
        "promotion_allowed": all_complete and new_winner, "scope": "development grouped CV; no new independent test",
        "note": "Pilot subsets and partial folds are never eligible for promotion."})
    title = "Pilot pretrained" if config.get("validation_limit") else "So sánh mô hình trên đầy đủ development validation"
    report = f"""# {title}

Không tính lại chỉ số test. Dùng đúng fold bệnh nhân và biến theo thời điểm của run gốc.
Ngữ cảnh pretrained được lấy mẫu theo bệnh nhân, không dùng nhãn để chọn mẫu. Số lượt ngữ cảnh được ghi ở từng dòng; đây là cấu hình giới hạn tài nguyên, không phải pretrained dùng toàn bộ dữ liệu học.

## Kết quả hiện có

{markdown_table(summary)}

## Phạm vi và diễn giải

Validation limit: `{config.get('validation_limit')}` mỗi fold. Folds được yêu cầu: `{config['folds']}`.
Pilot và lượt chưa đủ năm fold không được chọn để thay mô hình đang phục vụ.
LOS dùng trung vị dự báo của TabICL/TabPFN hoặc objective MAE của CatBoost. LOS chỉ có tám biến nhập viện.
Tái nhập viện báo cáo Macro-F1 và Average Precision lớp `<30`; điểm mô hình chưa phải xác suất lâm sàng đã hiệu chỉnh.
Baseline và mô hình hiện tại được đối chiếu trên chính những dòng validation đó, dùng dự báo đã lưu của run gốc.
Các checkpoint và dữ liệu ngữ cảnh nằm ngoài Git; báo cáo chỉ chứa số liệu tổng hợp.
"""
    (output / "REPORT.md").write_text(report, encoding="utf-8")


def run(root, base_id, config):
    if not re.fullmatch(r"[a-f0-9]{12}", base_id):
        raise ValueError("Invalid base run ID")
    configure_runtime(root, config["threads"])
    experiment_id, identity = experiment_identity(root, base_id, config)
    output = root / f"reports/extensions/pretrained/{experiment_id}"
    artifacts = root / f"artifacts/pretrained/{experiment_id}"
    output.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)
    write_json(output / "manifest.json", {"experiment_id": experiment_id, **identity})
    write_json(output / "status.json", {"state": "running", "test_evaluated": False})
    print(f"Pretrained experiment {experiment_id}: {config['folds']}, validation_limit={config.get('validation_limit')}", flush=True)
    rows = []
    try:
        for task in ["los", "readmission"]:
            frame, features, y, fold_ids = task_data(root, base_id, task)
            features = numeric_frame(features)
            for fold in config["folds"]:
                training = np.flatnonzero(fold_ids != fold)
                validation = patient_subset(frame, np.flatnonzero(fold_ids == fold), config.get("validation_limit"), config["seed"]+fold)
                assert_disjoint(frame.iloc[training].patient_nbr, frame.iloc[validation].patient_nbr)
                for name, prediction in reference_predictions(root, base_id, config["reference_los_extension"], task, fold, validation).items():
                    rows.append({"task": task, "model": name, "fold": fold, "n_train": len(training),
                        "n_context": len(training), "n_validation": len(validation), "patient_overlap": 0,
                        "seconds": 0., **score(task, y[validation], prediction)})
                update_report(output, rows, config)
                for candidate in config["candidates"]:
                    if task not in candidate.get("tasks", ["los", "readmission"]):
                        continue
                    name = candidate["name"]
                    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
                        raise ValueError("Invalid candidate name")
                    folder = artifacts / f"{task}_{name}_fold{fold}"
                    folder.mkdir(exist_ok=True)
                    context = patient_subset(frame, training, candidate.get("context_rows"), config["seed"]+fold+100)
                    assert_disjoint(frame.iloc[context].patient_nbr, frame.iloc[validation].patient_nbr)
                    if task == "readmission" and set(y[context]) != set(LABELS):
                        raise ValueError("Outcome-blind context is missing a class; increase context_rows")
                    prior_power = candidate.get("decision_prior_power", 0.) if task == "readmission" else 0.
                    class_priors = np.array([(y[training] == label).mean() for label in LABELS]) if task == "readmission" else None
                    decision_weights = class_priors**(-prior_power) if prior_power else None
                    result_file = folder / "result.json"
                    if result_file.is_file():
                        row = read_json(result_file)
                        saved_prediction = checkpoint_read(folder / "oof.npz", validation)
                        if saved_prediction is None:
                            raise ValueError("Completed fold is missing verified OOF predictions")
                        for metric, value in score(task, y[validation], saved_prediction).items():
                            if not np.isclose(row[metric], value, rtol=0, atol=1e-12):
                                raise ValueError("Completed fold metrics differ from checkpoint")
                    else:
                        print(f"Starting {task}/{name} fold {fold}, context={len(context)}, validation={len(validation)}", flush=True)
                        started = time.monotonic()
                        model = None
                        parts = []
                        for start in range(0, len(validation), config["batch_rows"]):
                            indices = validation[start:start+config["batch_rows"]]
                            checkpoint = folder / f"batch_{start:06d}.npz"
                            prediction = checkpoint_read(checkpoint, indices)
                            if prediction is None:
                                if model is None:
                                    with threadpool_limits(limits=config["threads"]):
                                        model = create_model(candidate, task, features, config, root)
                                        model.fit(features.iloc[context], y[context])
                                with threadpool_limits(limits=config["threads"]):
                                    prediction = predict_model(model, task, features.iloc[indices], candidate["kind"], decision_weights)
                                checkpoint_write(checkpoint, indices, prediction)
                                print(f"{task}/{name} fold {fold}: {start+len(indices)}/{len(validation)}", flush=True)
                            parts.append(prediction)
                        combined = {key: np.concatenate([part[key] for part in parts]) for key in parts[0]}
                        checkpoint_write(folder / "oof.npz", validation, combined)
                        row = {"task": task, "model": name, "fold": fold, "n_train": len(training),
                            "n_context": len(context), "n_validation": len(validation), "patient_overlap": 0,
                            "context_indices_sha256": hashlib.sha256(context.tobytes()).hexdigest(),
                            "decision_prior_power": prior_power,
                            "seconds": time.monotonic()-started, **score(task, y[validation], combined)}
                        write_json(result_file, row)
                        del model, parts, combined
                        gc.collect()
                    rows.append(row)
                    update_report(output, rows, config)
                    print(f"Finished {task}/{name} fold {fold}: {row}", flush=True)
            del frame, features, y
            gc.collect()
        write_json(output / "status.json", {"state": "complete", "test_evaluated": False})
    except Exception as error:
        write_json(output / "status.json", {"state": "failed", "error_type": type(error).__name__,
            "error": str(error), "test_evaluated": False})
        raise
    print(f"Benchmark complete: {output}", flush=True)
    return output


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-run", default="fd45891cfdd2")
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    run(root, args.base_run, read_json(args.config))


if __name__ == "__main__":
    main()
