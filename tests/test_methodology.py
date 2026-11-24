from __future__ import annotations

import io
from itertools import combinations

import numpy as np
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier

from patient_risk.association import item_counts, score_rule, transactions
from patient_risk.clustering import Gower, kmedoids
from patient_risk.data import (ADMISSION, COUNTS, DRUGS, LABELS, REQUIRED, admission_features,
    assert_disjoint, diagnosis_group, discharge_features, load_data, read_id_mapping,
    readmission_mask, split_patients)
from patient_risk.evaluation import class_metrics, patient_bootstrap, regression_metrics
from patient_risk.models import candidates


@pytest.mark.parametrize("code,expected", [
    ("250.01", "Diabetes"), ("250.83", "Diabetes"), ("249", "Other"),
    ("390", "Circulatory"), ("459", "Circulatory"), ("785", "Circulatory"),
    ("460", "Respiratory"), ("786", "Respiratory"), ("787", "Digestive"),
    ("788", "Genitourinary"), ("800", "Injury"), ("999", "Injury"),
    ("710", "Musculoskeletal"), ("239", "Neoplasms"),
    ("V45", "Other"), ("E999", "Other"), ("?", "Missing"), (np.nan, "Missing"),
])
def test_icd_boundaries(code, expected):
    assert diagnosis_group(code) == expected


def synthetic_frame(n=120):
    frame = pd.DataFrame("No", index=range(n), columns=sorted(REQUIRED))
    frame["encounter_id"] = np.arange(n)
    frame["patient_nbr"] = np.arange(n) // 2
    for column in COUNTS:
        frame[column] = np.arange(n) % 3
    frame["time_in_hospital"] = 1 + np.arange(n) % 14
    frame["age"] = np.where(np.arange(n) % 2, "[50-60)", "[60-70)")
    frame["race"] = "Caucasian"
    frame["gender"] = "Female"
    for column in ["admission_type_id", "admission_source_id", "discharge_disposition_id"]:
        frame[column] = "1"
    frame["readmitted"] = np.array(LABELS)[np.arange(n) % 3]
    frame["A1Cresult"] = "None"
    frame["max_glu_serum"] = "None"
    for column in ["diag_1", "diag_2", "diag_3"]:
        frame[column] = "250.01"
    return frame


def test_csv_preserves_test_none_and_diagnosis(tmp_path):
    source = synthetic_frame()
    source.loc[0, "race"] = "?"
    path = tmp_path / "source.csv"
    source.to_csv(path, index=False)
    actual = load_data(path)
    assert actual.A1Cresult.eq("None").all()
    assert actual.diag_1.eq("250.01").all()
    assert pd.isna(actual.loc[0, "race"])
    source.loc[1, "encounter_id"] = source.loc[0, "encounter_id"]
    source.to_csv(path, index=False)
    with pytest.raises(ValueError, match="Duplicate"):
        load_data(path)


def test_patient_split_is_deterministic_and_disjoint():
    frame = synthetic_frame()
    split = split_patients(frame, 42, .2)
    assert split.equals(split_patients(frame, 42, .2))
    assert split.patient_nbr.is_unique
    assert len(split) == frame.patient_nbr.nunique()
    assert_disjoint(split.loc[split.split == "development", "patient_nbr"],
                    split.loc[split.split == "test", "patient_nbr"])
    with pytest.raises(ValueError, match="leakage"):
        assert_disjoint([1, 2], [2, 3])


def test_cohorts_and_feature_allowlist():
    frame = synthetic_frame()
    codes = ["11", "19", "20", "21", "13", "14", "1", "2"]
    frame.loc[:7, "discharge_disposition_id"] = codes
    assert readmission_mask(frame).iloc[:8].tolist() == [False] * 6 + [True, True]
    assert list(admission_features(frame)) == ADMISSION
    assert "time_in_hospital" not in admission_features(frame)
    discharge = discharge_features(frame)
    assert "time_in_hospital" in discharge
    assert not {"encounter_id", "patient_nbr", "readmitted", "weight", "payer_code"} & set(discharge)


def test_multi_section_mapping(tmp_path):
    path = tmp_path / "mapping.csv"
    path.write_text('admission_type_id,description\n1,Emergency\n,\n'
                    'discharge_disposition_id,description\n19,"Expired, home"\n\n'
                    'admission_source_id,description\n17,NULL\n', encoding="utf-8")
    actual = read_id_mapping(path)
    assert actual["admission_source_id"]["17"] == "NULL"
    assert actual["discharge_disposition_id"]["19"] == "Expired, home"


def test_gower_hand_calculation_clipping_and_missing():
    frame = pd.DataFrame({"age": [0., 9., 4.5], "gender": ["F", "M", "F"],
                          "number_inpatient": [0., 10., 5.]})
    metric = Gower().fit(frame)
    d = metric.distance(frame, frame)
    assert np.allclose(d, [[0, 1, 1/3], [1, 0, 2/3], [1/3, 2/3, 0]])
    future = pd.DataFrame({"age": [9.], "gender": ["M"], "number_inpatient": [100.]})
    assert metric.distance(future, frame)[0, 1] == pytest.approx(0)
    missing = pd.DataFrame({"age": [np.nan], "gender": ["F"], "number_inpatient": [0.]})
    assert metric.distance(missing, frame)[0, 1] == pytest.approx(1)
    empty = pd.DataFrame({"age": [np.nan], "gender": [np.nan], "number_inpatient": [np.nan]})
    assert np.isnan(metric.distance(empty, frame)).all()


def test_kmedoids_against_exhaustive_small_problem():
    points = np.array([0., 1., 2., 20., 21., 22.])
    distance = np.abs(points[:, None] - points[None, :])
    medoids, stats = kmedoids(distance, 2, 42)
    optimum = min(distance[:, list(choice)].min(axis=1).mean() for choice in combinations(range(6), 2))
    assert stats["objective"] == pytest.approx(optimum)
    assert set(medoids) == {1, 4}
    assert np.array_equal(medoids, kmedoids(distance, 2, 42)[0])


def test_baskets_deduplicate_and_keep_singletons_in_denominator():
    frame = pd.DataFrame({"diag_1": ["250.01", "414", "V45", "411"],
                          "diag_2": ["250.02", "250", "?", "414"],
                          "diag_3": ["?", "V45", np.nan, "250"]})
    baskets, empty = transactions(frame, "group")
    assert empty == 1
    assert len(baskets[0]) == 1
    assert baskets[2] == {"Circulatory", "Diabetes"}
    counts = item_counts(baskets)
    rule = score_rule(frozenset(["Circulatory"]), frozenset(["Diabetes"]), counts, len(baskets))
    assert rule["support"] == pytest.approx(2/3)
    assert rule["confidence"] == pytest.approx(1)
    assert rule["lift"] == pytest.approx(1)
    detailed, _ = transactions(frame, "icd3")
    assert detailed[2] == {"411", "414", "250"}


def test_baseline_ap_and_regression_clipping():
    y = np.array(["NO", "NO", ">30", "<30"])
    model = DummyClassifier(strategy="prior").fit(np.zeros((4, 1)), y)
    probability = model.predict_proba(np.zeros((4, 1)))[:, list(model.classes_).index("<30")]
    scores = class_metrics(y, model.predict(np.zeros((4, 1))), probability)
    assert scores["early_ap"] == pytest.approx(.25)
    assert regression_metrics([1, 14], [-20, 200])["mae"] == 0


def test_preprocessing_is_fitted_only_on_training_and_unknown_levels_work():
    train = synthetic_frame()
    x = discharge_features(train)
    config = {"seed": 42, "n_jobs": 1, "classification": {
        "tree_depth": 2, "tree_leaf": 2, "forest_trees": 2, "forest_depth": 2, "forest_leaf": 2}}
    model = candidates("classification", config, x)["decision_tree"].fit(x, train.readmitted)
    future = x.iloc[:2].copy()
    future["medical_specialty"] = "unseen_specialty"
    assert len(model.predict(future)) == 2
    encoder = model.named_steps["preprocess"].named_transformers_["category"].named_steps["onehot"]
    assert not any("unseen_specialty" in values for values in encoder.categories_)


def test_patient_bootstrap_is_paired_for_identical_predictions():
    y = np.array([1, 3, 5, 7, 9, 11])
    prediction = np.array([2, 4, 6, 8, 10, 12])
    result = patient_bootstrap(y, prediction, [1, 1, 2, 2, 3, 3], prediction,
                              "regression", 30, 42)
    assert result["difference_from_dummy"]["mae"] == [0., 0.]
