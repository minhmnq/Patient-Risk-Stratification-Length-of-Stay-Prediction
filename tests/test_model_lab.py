import csv
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from patient_risk.io import read_json
from patient_risk.serving.lab import LabModels
from patient_risk.serving.predict import validate_input


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def models():
    if not (ROOT / "artifacts/model_lab/WEIGHTS_INDEX.json").is_file():
        pytest.skip("Local Model Lab weights are optional")
    return LabModels(ROOT)


def example(name):
    with (ROOT / "examples" / name).open(encoding="utf-8-sig", newline="") as stream:
        row = next(csv.DictReader(stream))
    del row["encounter_id"]
    return row


def test_los_rejects_discharge_fields(models):
    row = example("admission.csv")
    with pytest.raises(ValueError, match="thời điểm"):
        models.run("los", [{**row, "time_in_hospital": "5"}])


def test_lab_matches_published_models(models):
    published = read_json(ROOT / models.index["site/metadata"]["path"])["metadata"]["models"]
    assert models.matches_web(published)
    assert not models.matches_web({**published, "readmission": {}})


def test_development_cases():
    path = ROOT / "artifacts/model_lab/cases_fd45891cfdd2.json"
    if not path.is_file():
        pytest.skip("Run build_lab_evaluation.py to prepare OOF examples")
    report = read_json(path)
    for task in ("readmission", "los"):
        data = report[task]
        assert data["web"] in data["models"]
        for indices in data["pools"].values():
            for index in indices:
                case = data["cases"][index]
                assert not {"encounter_id", "patient_nbr"}.intersection(case)
                assert len(case["predictions"]) == len(data["models"])
                if task == "readmission":
                    assert len(case["scores"]) == len(case["predictions"])
                    assert all(0 <= score <= 1 for score in case["scores"])
                else:
                    assert 1 <= case["actual"] <= 14


@pytest.mark.parametrize("task,filename", [("los", "admission.csv"), ("readmission", "discharge.csv")])
def test_lab_comparison_and_tree_shap(models, task, filename):
    row = example(filename)
    changed = {**row, "number_inpatient": "3"}
    predictions = models.run(task, [row, changed])
    assert all(len(pair) == 2 for pair in predictions.values())
    tree = models.run(task, [changed], explain=True)
    assert tree["model"] in predictions
    features = validate_input(pd.DataFrame([changed]), task).columns
    assert set(tree["impacts"]) == set(tree["importance"]) == set(features)
    assert sum(tree["impacts"].values()) + tree["base"] == pytest.approx(tree["raw"])
    if task == "los":
        assert predictions[tree["model"]][1]["value"] == pytest.approx(max(1, min(14, tree["raw"])))


@pytest.mark.parametrize("prior", ["0", "1", "3", "10"])
def test_lab_path_and_forest_scores(models, prior):
    row = {**example("discharge.csv"), "number_inpatient": prior}
    x = validate_input(pd.DataFrame([row]), "readmission")
    fit = models._load("pipeline/classification/decision_tree")
    result = models.run("readmission", [row], view="dt")
    path = result["path"]
    np.testing.assert_array_equal([s["node"] for s in path] + [result["leaf"]],
                                  fit[-1].decision_path(fit[:-1].transform(x)).indices)
    assert all((s["value"] <= s["threshold"]) == s["left"] for s in path)
    np.testing.assert_allclose(result["scores"], fit.predict_proba(x)[0])
    forest = models._load("pipeline/classification/random_forest_balanced")
    result = models.run("readmission", [row], view="rf")
    assert result["labels"] == forest.classes_.tolist()
    assert len(result["scores"]) == len(forest[-1].estimators_) == len(result["winners"])
    np.testing.assert_allclose(result["mean"], forest.predict_proba(x)[0], atol=1e-12, rtol=0)
    np.testing.assert_allclose(np.mean(result["scores"], axis=0), result["mean"], atol=1e-6)


def test_lab_forest_days(models):
    row = example("admission.csv")
    x = validate_input(pd.DataFrame([row]), "los")
    fit = models._load("pipeline/regression/random_forest")
    result = models.run("los", [row], view="rf")
    assert len(result["days"]) == len(fit[-1].estimators_)
    assert np.mean(result["days"]) == pytest.approx(result["mean"], abs=1e-6)
    assert result["mean"] == pytest.approx(fit.predict(x)[0])
    with pytest.raises(ValueError):
        models.run("los", [row], view="dt")
    with pytest.raises(ValueError):
        models.run("los", [{**row, "insulin": "No"}], view="rf")
