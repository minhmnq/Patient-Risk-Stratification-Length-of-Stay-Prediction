"""Paired development-fold comparisons required by the course specification."""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone

from patient_risk.data import PRIOR
from patient_risk.evaluation import class_metrics, regression_metrics
from patient_risk.experiments.los import development_data
from patient_risk.io import read_json
from patient_risk.models import candidates, task_data


def saved_folds(path, frame, count):
    saved = pd.read_csv(path)
    keys = ["encounter_id", "patient_nbr"]
    if frame.encounter_id.duplicated().any() or not np.array_equal(frame[keys], saved[keys]):
        raise ValueError("Saved folds do not cover the development encounters in source order")
    if set(saved.fold.unique()) != set(range(count)):
        raise ValueError("Incomplete or invalid validation fold IDs")
    if not saved.groupby("patient_nbr").fold.nunique().eq(1).all():
        raise ValueError("A patient crosses validation folds")
    return saved.fold.to_numpy(dtype=int)


def comparison_features(features, representation):
    if representation == "separate":
        return features
    if representation != "sum":
        raise ValueError(f"Unknown prior-use representation: {representation}")
    total = features[PRIOR].sum(axis=1, min_count=len(PRIOR))
    return features.drop(columns=PRIOR).assign(prior_utilization=total)


def comparison_model(task, config, name, weight, features):
    pipeline = candidates(task, config, features)[name]
    if task == "classification":
        pipeline.set_params(model__class_weight=None if weight == "unweighted" else weight)
    if "prior_utilization" in features:
        # The frozen base preprocessor recognizes the raw schema only. The new
        # count belongs in its numerical imputation/scaling branch.
        for branch, _, columns in pipeline.named_steps["preprocess"].transformers:
            if branch == "number":
                columns.append("prior_utilization")
            else:
                columns.remove("prior_utilization")
    return pipeline


def build_comparisons(root: Path, run: Path, destination: Path):
    development, _, _ = development_data(root, run)
    config = read_json(run / "manifest.json")["config"]
    ridge = next(name for name in read_json(run / "regression/final_models.json") if name.startswith("ridge_"))
    settings = {
        "classification": [("decision_tree", "balanced", "separate"),
                           ("decision_tree", "unweighted", "separate"),
                           ("decision_tree", "balanced", "sum")],
        "regression": [(ridge, "not_applicable", "separate"), (ridge, "not_applicable", "sum")],
    }
    rows = []
    for task, variants in settings.items():
        frame, features, labels = task_data(development, task)
        folds = saved_folds(run / task / "fold_assignment.csv", frame, config["folds"])
        for name, weight, representation in variants:
            x = comparison_features(features, representation)
            pipeline = comparison_model(task, config, name, weight, x)
            for fold in range(config["folds"]):
                validation = folds == fold
                training = ~validation
                fitted = clone(pipeline).fit(x.loc[training], labels[training])
                prediction = fitted.predict(x.loc[validation])
                if task == "classification":
                    early = fitted.predict_proba(x.loc[validation])[:, list(fitted.classes_).index("<30")]
                    metrics = class_metrics(labels[validation], prediction, early)
                else:
                    metrics = regression_metrics(labels[validation], prediction)
                rows.append({"task": task, "model": name, "class_weight": weight, "prior_features": representation,
                             "fold": fold, "n_train": int(training.sum()), "n_validation": int(validation.sum()),
                             "train_patients": frame.loc[training, "patient_nbr"].nunique(),
                             "validation_patients": frame.loc[validation, "patient_nbr"].nunique(),
                             "patient_overlap": 0, **metrics})

    results = pd.DataFrame(rows)
    grouped = results.groupby(["task", "model", "class_weight", "prior_features"], sort=False)
    summary = grouped[["macro_f1", "early_ap", "mae", "rmse"]].agg(["mean", "std"])
    summary.columns = ["_".join(pair) for pair in summary.columns]
    summary.insert(0, "folds", grouped.fold.nunique())
    destination.mkdir(parents=True, exist_ok=True)
    results.to_csv(destination / "development_comparison_folds.csv", index=False)
    summary = summary.reset_index()
    summary.to_csv(destination / "development_comparisons.csv", index=False)
    return summary
