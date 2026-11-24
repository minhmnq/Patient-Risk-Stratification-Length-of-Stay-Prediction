from __future__ import annotations

import numpy as np
from sklearn.metrics import (average_precision_score, classification_report, confusion_matrix,
                             f1_score, mean_absolute_error, mean_squared_error)

from .data import LABELS


def class_metrics(y, prediction, early_score, weights=None) -> dict:
    y = np.asarray(y)
    return {
        "macro_f1": float(f1_score(y, prediction, labels=LABELS, average="macro",
                                  zero_division=0, sample_weight=weights)),
        "early_ap": float(average_precision_score(y == "<30", early_score, sample_weight=weights)),
        "early_prevalence": float(np.average(y == "<30", weights=weights)),
    }


def class_details(y, prediction) -> dict:
    return {"labels": LABELS,
            "confusion_matrix": confusion_matrix(y, prediction, labels=LABELS).tolist(),
            "per_class": classification_report(y, prediction, labels=LABELS, output_dict=True,
                                                zero_division=0)}


def regression_metrics(y, prediction, weights=None) -> dict:
    prediction = np.clip(prediction, 1, 14)
    return {"mae": float(mean_absolute_error(y, prediction, sample_weight=weights)),
            "rmse": float(np.sqrt(mean_squared_error(y, prediction, sample_weight=weights)))}


def los_groups(y, prediction) -> list:
    y, prediction = np.asarray(y), np.asarray(prediction)
    rows = []
    for name, low, high in [("1-3", 1, 3), ("4-7", 4, 7), ("8-14", 8, 14)]:
        mask = (y >= low) & (y <= high)
        rows.append({"los_group": name, "n": int(mask.sum()),
                     **(regression_metrics(y[mask], prediction[mask]) if mask.any() else {})})
    return rows


def patient_bootstrap(y, prediction, patients, baseline, task, repeats, seed,
                      early_score=None, baseline_score=None) -> dict:
    """Paired cluster bootstrap: resample patients, retain all their encounters."""
    y, prediction, baseline = map(np.asarray, (y, prediction, baseline))
    unique, inverse = np.unique(patients, return_inverse=True)
    rng = np.random.default_rng(seed)
    samples = []
    differences = []
    for _ in range(repeats):
        multiplicity = np.bincount(rng.integers(len(unique), size=len(unique)), minlength=len(unique))
        weights = multiplicity[inverse]
        if task == "classification":
            if any(weights[y == label].sum() == 0 for label in LABELS):
                continue
            scores = class_metrics(y, prediction, early_score, weights)
            base = class_metrics(y, baseline, baseline_score, weights)
        else:
            scores = regression_metrics(y, prediction, weights)
            base = regression_metrics(y, baseline, weights)
        samples.append(scores)
        differences.append({key: scores[key] - base[key] for key in scores})
    if not samples:
        return {"repeats_used": 0}
    def intervals(rows):
        return {key: np.quantile([r[key] for r in rows], [.025, .975]).tolist() for key in rows[0]}
    return {"method": "paired patient bootstrap; encounter-weighted metrics; percentile 95% CI",
            "repeats_used": len(samples), "metrics": intervals(samples),
            "difference_from_dummy": intervals(differences),
            "difference_sign": "model minus dummy; negative is better for MAE/RMSE"}
