from __future__ import annotations

import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from .data import (ADMISSION, COUNTS, LABELS, admission_features, assert_disjoint,
                   discharge_features, readmission_mask)
from .evaluation import (class_details, class_metrics, los_groups, patient_bootstrap,
                         regression_metrics)
from .io import read_json, write_json


def preprocessing(features, scale=False):
    numeric = [c for c in features if c == "age" or c in COUNTS]
    categorical = [c for c in features if c not in numeric]
    number_steps = [("impute", SimpleImputer(strategy="median"))]
    if scale:
        number_steps.append(("scale", StandardScaler()))
    return ColumnTransformer([
        ("number", Pipeline(number_steps), numeric),
        ("category", Pipeline([
            ("impute", SimpleImputer(strategy="constant", fill_value="Missing")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False, dtype=np.float32)),
        ]), categorical),
    ], remainder="drop")


def candidates(task, config, features):
    seed, jobs = config["seed"], config["n_jobs"]
    c = config[task]
    if task == "classification":
        estimators = {
            "dummy": DummyClassifier(strategy="prior"),
            "decision_tree": DecisionTreeClassifier(max_depth=c["tree_depth"],
                min_samples_leaf=c["tree_leaf"], class_weight="balanced", random_state=seed),
        }
        for weight in (None, "balanced"):
            name = "random_forest" + ("_balanced" if weight else "")
            estimators[name] = RandomForestClassifier(n_estimators=c["forest_trees"],
                max_depth=c["forest_depth"], min_samples_leaf=c["forest_leaf"],
                class_weight=weight, max_features="sqrt", n_jobs=jobs, random_state=seed)
    else:
        estimators = {"dummy": DummyRegressor(strategy="median")}
        for alpha in c["ridge_alphas"]:
            estimators[f"ridge_{alpha:g}"] = Ridge(alpha=alpha, solver="lsqr")
        estimators["random_forest"] = RandomForestRegressor(n_estimators=c["forest_trees"],
            max_depth=c["forest_depth"], min_samples_leaf=c["forest_leaf"],
            max_features=1.0, n_jobs=jobs, random_state=seed)
    return {name: Pipeline([("preprocess", preprocessing(features, name.startswith("ridge"))),
                             ("model", estimator)]) for name, estimator in estimators.items()}


def task_data(df, task):
    frame = df.loc[readmission_mask(df)].copy() if task == "classification" else df.copy()
    frame = frame.reset_index(drop=True)
    if task == "classification":
        return frame, discharge_features(frame), frame.readmitted.to_numpy()
    features = admission_features(frame)
    if list(features) != ADMISSION:
        raise ValueError("LOS feature allowlist changed")
    return frame, features, frame.time_in_hospital.to_numpy()


def develop_models(development, config, output: Path, task: str):
    folder = output / task
    folder.mkdir(parents=True, exist_ok=True)
    frame, x, y = task_data(development, task)
    write_json(folder / "features.json", list(x))
    groups = frame.patient_nbr.to_numpy()
    if task == "classification":
        splitter = StratifiedGroupKFold(config["folds"], shuffle=True, random_state=config["seed"])
    else:
        splitter = GroupKFold(config["folds"])
    folds = list(splitter.split(x, y, groups))
    fold_ids = np.full(len(frame), -1)
    for fold, (train, validation) in enumerate(folds):
        assert_disjoint(groups[train], groups[validation])
        if task == "classification" and set(y[train]) != set(LABELS):
            raise ValueError("Training fold missing a class")
        fold_ids[validation] = fold
    pd.DataFrame({"encounter_id": frame.encounter_id, "patient_nbr": groups,
                  "fold": fold_ids}).to_csv(folder / "fold_assignment.csv", index=False)
    rows = []
    models = candidates(task, config, x)
    for name, pipeline in models.items():
        for fold, (train, validation) in enumerate(folds):
            checkpoint = folder / f"cv_{name}_{fold}.json"
            predictions = folder / f"cv_{name}_{fold}.npz"
            if checkpoint.exists() and predictions.exists():
                row = read_json(checkpoint)
            else:
                started = time.monotonic()
                fitted = clone(pipeline).fit(x.iloc[train], y[train])
                prediction = fitted.predict(x.iloc[validation])
                if task == "classification":
                    columns = list(fitted.classes_)
                    early = fitted.predict_proba(x.iloc[validation])[:, columns.index("<30")]
                    metrics = class_metrics(y[validation], prediction, early)
                    np.savez_compressed(predictions, indices=validation, prediction=prediction.astype(str), early=early)
                else:
                    prediction = np.clip(prediction, 1, 14)
                    metrics = regression_metrics(y[validation], prediction)
                    np.savez_compressed(predictions, indices=validation, prediction=prediction)
                row = {"model": name, "fold": fold, "n_train": len(train), "n_validation": len(validation),
                       "train_patients": len(np.unique(groups[train])),
                       "validation_patients": len(np.unique(groups[validation])),
                       "patient_overlap": 0, "seconds": time.monotonic() - started, **metrics}
                write_json(checkpoint, row)
            rows.append(row)
            print(f"{task} {name} fold {fold + 1}/{len(folds)}: {row}", flush=True)
    results = pd.DataFrame(rows)
    results.to_csv(folder / "cv_results.csv", index=False)
    metric_names = ["macro_f1", "early_ap"] if task == "classification" else ["mae", "rmse"]
    summary = results.groupby("model")[metric_names].agg(["mean", "std"])
    summary.columns = ["_".join(c) for c in summary.columns]
    summary = summary.reset_index()
    criterion = "macro_f1_mean" if task == "classification" else "mae_mean"
    summary = summary.sort_values(criterion, ascending=task != "classification", kind="stable")
    summary.to_csv(folder / "cv_summary.csv", index=False)
    selected = str(summary.iloc[0]["model"])
    write_json(folder / "selection.json", {"model": selected, "criterion": criterion,
               "source": "development grouped CV only", "candidate_models": list(models)})
    # Refit the best configuration of each family, selected using CV only.
    family = lambda name: "ridge" if name.startswith("ridge_") else ("random_forest" if name.startswith("random_forest") else name)
    final_names = list(summary.assign(family=summary.model.map(family)).drop_duplicates("family").model)
    write_json(folder / "final_models.json", final_names)
    for name in final_names:
        target = folder / f"model_{name}.joblib"
        if not target.exists():
            print(f"Refitting {task}/{name} on all development encounters", flush=True)
            joblib.dump(clone(models[name]).fit(x, y), target)


def evaluate_models(test, config, output: Path, task):
    folder = output / task
    if (folder / "test_complete.json").exists():
        return
    frame, x, y = task_data(test, task)
    selected = read_json(folder / "selection.json")["model"]
    names = read_json(folder / "final_models.json")
    outputs = {}
    rows = []
    for name in names:
        model = joblib.load(folder / f"model_{name}.joblib")
        prediction = model.predict(x)
        exported = frame[["encounter_id", "patient_nbr"]].copy()
        exported["actual"] = y
        if task == "classification":
            probabilities = model.predict_proba(x)
            early = probabilities[:, list(model.classes_).index("<30")]
            for index, label in enumerate(model.classes_):
                exported[f"p_{label}"] = probabilities[:, index]
            metrics = class_metrics(y, prediction, early)
            write_json(folder / f"test_{name}_details.json", class_details(y, prediction))
            outputs[name] = (prediction, early)
        else:
            prediction = np.clip(prediction, 1, 14)
            metrics = regression_metrics(y, prediction)
            pd.DataFrame(los_groups(y, prediction)).to_csv(folder / f"test_{name}_los_groups.csv", index=False)
            outputs[name] = (prediction, None)
        exported["predicted"] = prediction
        exported.to_csv(folder / f"test_{name}_predictions.csv.gz", index=False, compression="gzip")
        rows.append({"model": name, "selected_by_cv": name == selected, "encounters": len(frame),
                     "patients": frame.patient_nbr.nunique(), **metrics})
    pd.DataFrame(rows).to_csv(folder / "test_metrics.csv", index=False)
    prediction, early = outputs[selected]
    baseline, baseline_score = outputs["dummy"]
    intervals = patient_bootstrap(y, prediction, frame.patient_nbr, baseline, task,
                   config["bootstrap_repeats"], config["seed"], early, baseline_score)
    write_json(folder / "test_confidence_intervals.json", intervals)
    write_json(folder / "test_complete.json", {"selected_model": selected, "n": len(frame),
              "note": "Test is for final evaluation; do not retune using these metrics."})
