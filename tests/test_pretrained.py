from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from patient_risk.experiments.pretrained import (aligned_reference, checkpoint_read,
    checkpoint_write, create_model, eligible_for_selection, numeric_frame, patient_subset,
    predict_model, update_report)
from patient_risk.io import read_json


def test_context_sampling_is_deterministic_and_never_uses_validation_patients():
    frame = pd.DataFrame({"patient_nbr": np.repeat(np.arange(50), 3)})
    train, validation = np.arange(120), np.arange(120, 150)
    first = patient_subset(frame, train, 17, 42)
    assert len(first) == 17
    assert np.array_equal(first, patient_subset(frame, train, 17, 42))
    assert not set(frame.iloc[first].patient_nbr) & set(frame.iloc[validation].patient_nbr)
    # Changing outcomes must not influence the context selection.
    changed = frame.assign(readmitted="NO", time_in_hospital=999)
    assert np.array_equal(first, patient_subset(changed, train, 17, 42))


def test_catboost_candidate_can_select_gpu_without_changing_cpu_default():
    catboost = pytest.importorskip("catboost")
    features = pd.DataFrame({"age": [5.0, 6.0], "number_inpatient": [0.0, 1.0],
                             "gender": ["Female", "Male"]})
    candidate = {"kind": "catboost", "iterations": 8, "depth": 3,
                 "learning_rate": 0.05, "l2_leaf_reg": 3.0}
    cpu = create_model(candidate, "los", features,
                       {"seed": 42, "threads": 1}, Path.cwd())
    gpu = create_model(candidate, "los", features,
                       {"seed": 42, "threads": 1, "catboost_task_type": "GPU",
                        "catboost_devices": "0"}, Path.cwd())
    assert cpu.named_steps["model"].get_params()["task_type"] == "CPU"
    assert gpu.named_steps["model"].get_params()["task_type"] == "GPU"
    assert gpu.named_steps["model"].get_params()["devices"] == "0"


def test_reference_predictions_align_by_indices_and_reject_missing_rows(tmp_path):
    path = tmp_path / "reference.npz"
    np.savez(path, indices=[7, 3, 9], prediction=[70, 30, 90], early=[.7, .3, .9])
    result = aligned_reference(path, np.array([9, 7]))
    assert result["prediction"].tolist() == [90, 70]
    assert result["early"].tolist() == [.9, .7]
    with pytest.raises(ValueError, match="cover"):
        aligned_reference(path, np.array([5]))


def test_requested_los_reference_must_exist_even_when_dummy_is_available(tmp_path):
    from patient_risk.experiments.pretrained import reference_predictions
    base = tmp_path / "reports/runs/study/regression"
    base.mkdir(parents=True)
    indices = np.array([0, 1])
    np.savez(base / "cv_dummy_0.npz", indices=indices, prediction=[4., 4.])
    assert set(reference_predictions(tmp_path, "study", None, "los", 0, indices)) == {"dummy"}
    with pytest.raises(FileNotFoundError):
        reference_predictions(tmp_path, "study", "required", "los", 0, indices)


def test_pilot_or_partial_folds_cannot_be_promoted():
    full = {"folds": [0, 1, 2, 3, 4], "validation_limit": None}
    assert eligible_for_selection(full, range(5))
    assert not eligible_for_selection(full, [0, 1, 2, 3])
    assert not eligible_for_selection({**full, "validation_limit": 512}, range(5))
    assert not eligible_for_selection({**full, "folds": [0]}, [0])


def test_checkpoint_validates_contents_and_validation_row_order(tmp_path):
    path = tmp_path / "batch.npz"
    indices = np.array([5, 10, 17])
    checkpoint_write(path, indices, {"prediction": np.array([2., 3., 4.])})
    assert checkpoint_read(path, indices)["prediction"].tolist() == [2, 3, 4]
    with pytest.raises(ValueError, match="rows differ"):
        checkpoint_read(path, indices[::-1])
    with path.open("ab") as stream:
        stream.write(b"corruption")
    with pytest.raises(ValueError, match="checksum"):
        checkpoint_read(path, indices)


def test_pretrained_input_preserves_missing_categories_and_numeric_columns():
    frame = pd.DataFrame({"age": [6.], "number_inpatient": [2], "race": [None], "admission_type_id": ["1"]})
    result = numeric_frame(frame)
    assert result.age.dtype == float
    assert result.number_inpatient.dtype == float
    assert pd.isna(result.race.iloc[0])
    assert result.admission_type_id.iloc[0] == "1"


def test_classifier_scores_are_reordered_by_labels_before_scoring():
    class FakeClassifier:
        classes_ = np.array(["NO", "<30", ">30"])
        def predict_proba(self, frame):
            return np.array([[.1, .7, .2]])
    result = predict_model(FakeClassifier(), "readmission", pd.DataFrame({"a": [1]}), "tabicl")
    assert result["prediction"].tolist() == ["<30"]
    assert result["early"].tolist() == [.7]
    assert np.allclose(result["probabilities"], [[.7, .2, .1]])


def test_class_prior_adjustment_uses_explicit_positive_weights_in_label_order():
    class FakeClassifier:
        classes_ = np.array(["NO", "<30", ">30"])
        def predict_proba(self, frame):
            return np.array([[.6, .1, .3]])
    frame = pd.DataFrame({"a": [1]})
    result = predict_model(FakeClassifier(), "readmission", frame, "tabicl", np.array([10., 1., 1.]))
    assert result["prediction"].tolist() == ["<30"]
    assert np.allclose(result["probabilities"], [[1/1.9, .3/1.9, .6/1.9]])
    with pytest.raises(ValueError, match="weights"):
        predict_model(FakeClassifier(), "readmission", frame, "tabicl", [0, 1, 1])


def test_los_uses_conditional_median_and_clips_source_support():
    class FakeRegressor:
        def predict(self, frame, *, output_type):
            assert output_type == "median"
            return np.array([[0., 17.]])
    result = predict_model(FakeRegressor(), "los", pd.DataFrame({"a": [1, 2]}), "tabicl")
    assert result["prediction"].tolist() == [1., 14.]


def test_incremental_report_handles_only_one_task_and_never_promotes_partial_results(tmp_path):
    config = {"validation_limit": None, "folds": list(range(5)), "candidates": [{"name": "candidate"}]}
    rows = [{"task": "los", "model": "candidate", "fold": 0, "n_validation": 10,
             "seconds": 1., "mae": 2., "rmse": 3.}]
    update_report(tmp_path, rows, config)
    assert read_json(tmp_path / "selection.json")["promotion_allowed"] is False
    assert (tmp_path / "REPORT.md").is_file()
