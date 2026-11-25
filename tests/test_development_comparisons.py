from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from development_comparisons import comparison_features, comparison_model, saved_folds
from patient_risk.data import PRIOR, admission_features
from patient_risk.io import read_json
from test_methodology import synthetic_frame


def test_saved_folds_validate_encounter_coverage_and_patient_disjointness(tmp_path):
    frame = pd.DataFrame({"encounter_id": [10, 11, 12, 13], "patient_nbr": [1, 1, 2, 3]})
    assignments = frame.assign(fold=[0, 0, 1, 1])
    path = tmp_path / "fold_assignment.csv"
    assignments.to_csv(path, index=False)
    assert saved_folds(path, frame, 2).tolist() == [0, 0, 1, 1]
    for invalid in (assignments.iloc[:-1], assignments.iloc[::-1], assignments.assign(fold=[0,1,1,1]),
                    assignments.assign(fold=[0,0,2,2]), assignments.assign(fold=[0,0,1,np.nan])):
        invalid.to_csv(path, index=False)
        with pytest.raises(ValueError):
            saved_folds(path, frame, 2)


def test_sum_replaces_all_three_counts_and_stays_numeric_in_both_models():
    data = synthetic_frame(80)
    features = admission_features(data)
    combined = comparison_features(features, "sum")
    assert not set(PRIOR).intersection(combined)
    assert combined.prior_utilization.tolist() == features[PRIOR].sum(axis=1).tolist()
    assert comparison_features(features, "separate").equals(features)
    config = read_json(Path(__file__).resolve().parents[1] / "configs/experiment.json")
    for task, name, weight, labels in [
        ("classification", "decision_tree", "balanced", data.readmitted),
        ("classification", "decision_tree", "unweighted", data.readmitted),
        ("regression", "ridge_1", "not_applicable", data.time_in_hospital),
    ]:
        model = comparison_model(task, config, name, weight, combined).fit(combined, labels)
        encoded = model.named_steps["preprocess"].get_feature_names_out()
        assert "number__prior_utilization" in encoded
        assert not any(col.startswith("category__prior_utilization") for col in encoded)
        if task == "classification":
            assert model.named_steps["model"].class_weight == (None if weight == "unweighted" else weight)
