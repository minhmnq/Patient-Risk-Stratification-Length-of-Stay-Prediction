import numpy as np
import pytest

from patient_risk.data import LABELS
from patient_risk.evaluation import class_metrics, patient_bootstrap
from patient_risk.experiments.bootstrap import classification_patient_bootstrap, classification_scorer


@pytest.mark.parametrize("seed", [2, 17, 42])
def test_prepared_metrics_match_sklearn_with_tied_scores_and_zero_weights(seed):
    rng = np.random.default_rng(seed)
    y = rng.choice(LABELS, 501)
    prediction = rng.choice(LABELS, len(y))
    scores = np.round(rng.random(len(y)), 1)
    weights = rng.integers(0, 5, len(y))
    actual = classification_scorer(y, prediction, scores)(weights)
    expected = class_metrics(y, prediction, scores, weights)
    for key in expected:
        assert actual[key] == pytest.approx(expected[key], abs=1e-14)


def test_constant_scores_have_ap_equal_to_weighted_prevalence():
    y = np.array(["<30", ">30", "NO", "NO"])
    result = classification_scorer(y, y, np.ones(4))([2, 1, 3, 0])
    assert result["early_ap"] == pytest.approx(2/6)
    assert result["macro_f1"] == 1


def test_fast_patient_bootstrap_reproduces_original_seeded_intervals():
    rng = np.random.default_rng(42)
    y = rng.choice(LABELS, 120)
    prediction, baseline = rng.choice(LABELS, 120), np.repeat("NO", 120)
    early, base = np.round(rng.random(120), 1), np.repeat(.11, 120)
    patients = np.repeat(np.arange(40), 3)
    expected = patient_bootstrap(y, prediction, patients, baseline, "classification", 35, 73,
                                 early_score=early, baseline_score=base)
    actual = classification_patient_bootstrap(y, prediction, patients, baseline, early, base, 35, 73)
    assert actual["repeats_used"] == expected["repeats_used"]
    for field in ["metrics", "difference_from_dummy"]:
        for metric in expected[field]:
            assert actual[field][metric] == pytest.approx(expected[field][metric], abs=1e-14)


def test_prepared_metrics_reject_invalid_inputs():
    with pytest.raises(ValueError, match="Unknown"):
        classification_scorer(["bad"], ["NO"], [.2])
    scorer = classification_scorer(["NO"], ["NO"], [.2])
    with pytest.raises(ValueError, match="Weights"):
        scorer([-1])
