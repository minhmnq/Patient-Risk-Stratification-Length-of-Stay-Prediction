"""Exact weighted classification metrics with score sorting reused in bootstrap."""
from __future__ import annotations

import numpy as np

from patient_risk.data import LABELS


def classification_scorer(y, prediction, early_score):
    """Prepare fixed predictions once; AP ties and zero weights match sklearn."""
    y, prediction, early_score = map(np.asarray, (y, prediction, early_score))
    if y.ndim != 1 or prediction.shape != y.shape or early_score.shape != y.shape:
        raise ValueError("Classification arrays must be aligned vectors")
    if not np.isfinite(early_score).all():
        raise ValueError("Scores must be finite")
    mapping = {name: index for index, name in enumerate(LABELS)}
    try:
        actual = np.fromiter((mapping[value] for value in y), dtype=np.int8, count=len(y))
        predicted = np.fromiter((mapping[value] for value in prediction), dtype=np.int8, count=len(y))
    except KeyError as error:
        raise ValueError("Unknown classification label") from error
    pairs = actual*3+predicted
    order = np.argsort(early_score, kind="mergesort")[::-1]
    scores = early_score[order]
    endpoints = np.flatnonzero(np.r_[np.diff(scores) != 0, True])
    early = actual == mapping["<30"]
    sorted_early = early[order]

    def evaluate(weights):
        weights = np.asarray(weights, dtype=float)
        if weights.shape != y.shape or not np.isfinite(weights).all() or (weights < 0).any() or weights.sum() <= 0:
            raise ValueError("Weights must be aligned, finite, nonnegative and have positive total")
        confusion = np.bincount(pairs, weights=weights, minlength=9).reshape(3, 3)
        denominator = confusion.sum(axis=0)+confusion.sum(axis=1)
        f1 = np.divide(2*np.diag(confusion), denominator, out=np.zeros(3), where=denominator > 0)
        ordered_weights = weights[order]
        true_positives = np.cumsum(ordered_weights*sorted_early)[endpoints]
        predicted_positives = np.cumsum(ordered_weights)[endpoints]
        precision = np.divide(true_positives, predicted_positives, out=np.zeros_like(true_positives), where=predicted_positives > 0)
        positives = true_positives[-1]
        ap = float(np.sum(np.diff(np.r_[0., true_positives])*precision)/positives) if positives else 0.
        return {"macro_f1": float(f1.mean()), "early_ap": ap,
                "early_prevalence": float(weights[early].sum()/weights.sum())}

    return evaluate


def classification_patient_bootstrap(y, prediction, patients, baseline, early_score, baseline_score, repeats, seed):
    y, patients = np.asarray(y), np.asarray(patients)
    if patients.shape != y.shape:
        raise ValueError("Patient IDs do not align with outcomes")
    evaluate = classification_scorer(y, prediction, early_score)
    evaluate_baseline = classification_scorer(y, baseline, baseline_score)
    unique, inverse = np.unique(patients, return_inverse=True)
    rng = np.random.default_rng(seed)
    samples, differences = [], []
    labels = [y == label for label in LABELS]
    for _ in range(repeats):
        multiplicity = np.bincount(rng.integers(len(unique), size=len(unique)), minlength=len(unique))
        weights = multiplicity[inverse]
        if any(weights[mask].sum() == 0 for mask in labels):
            continue
        result, reference = evaluate(weights), evaluate_baseline(weights)
        samples.append(result)
        differences.append({key: result[key]-reference[key] for key in result})
    if not samples:
        return {"repeats_used": 0}
    def intervals(rows):
        return {key: np.quantile([row[key] for row in rows], [.025, .975]).tolist() for key in rows[0]}
    return {"method": "paired patient bootstrap; encounter-weighted metrics; percentile 95% CI",
        "repeats_used": len(samples), "metrics": intervals(samples),
        "difference_from_dummy": intervals(differences),
        "difference_sign": "model minus reference; positive is better for Macro-F1/AP"}
