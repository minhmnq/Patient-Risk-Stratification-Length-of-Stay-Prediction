from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from patient_risk.serving.predict import model_location, predict_batch, validate_input
from test_methodology import synthetic_frame


def test_admission_inference_ignores_ids_targets_and_later_features():
    frame = synthetic_frame(3)
    before = validate_input(frame, "los")
    frame["readmitted"] = "invalid_target"
    frame["patient_nbr"] = "OTHER_PERSON"
    frame["time_in_hospital"] = 999
    frame["diag_1"] = "not-a-code"
    pd.testing.assert_frame_equal(before, validate_input(frame, "los"))


def test_missing_column_and_invalid_age_rejected():
    frame = synthetic_frame(3)
    with pytest.raises(ValueError, match="Missing required"):
        validate_input(frame.drop(columns="age"), "los")
    frame["age"] = "[50-100)"
    with pytest.raises(ValueError, match="age must"):
        validate_input(frame, "los")


@pytest.mark.parametrize("value", [-1, 1.5, np.inf, np.nan])
def test_invalid_prior_counts_rejected(value):
    frame = synthetic_frame(3)
    frame["number_inpatient"] = value
    with pytest.raises(ValueError, match="finite integers"):
        validate_input(frame, "los")


def test_test_none_and_nominal_code_normalization():
    frame = synthetic_frame(3)
    frame["change"] = "No"
    frame["diabetesMed"] = "Yes"
    frame["admission_type_id"] = 1.0
    actual = validate_input(frame, "readmission")
    assert actual.A1Cresult.eq("None").all()
    assert actual.admission_type_id.eq("1").all()
    frame["A1Cresult"] = np.nan
    with pytest.raises(ValueError, match="A1Cresult"):
        validate_input(frame, "readmission")


def test_readmission_rejects_out_of_cohort_encounters():
    frame = synthetic_frame(3)
    frame["change"] = "No"
    frame["diabetesMed"] = "Yes"
    frame["discharge_disposition_id"] = "11"
    with pytest.raises(ValueError, match="outside the readmission"):
        validate_input(frame, "readmission")


def test_inference_rejects_bad_run_id(tmp_path):
    with pytest.raises(ValueError, match="Invalid initial"):
        model_location(tmp_path, "../../elsewhere", "los")


def test_batch_inference_matches_model_preserves_ids_and_rejects_overwrite(tmp_path, monkeypatch):
    from sklearn.dummy import DummyRegressor
    from sklearn.pipeline import Pipeline
    from patient_risk.models import preprocessing
    from patient_risk.io import digest
    from patient_risk.serving import predict as module
    frame = synthetic_frame(3)
    features = validate_input(frame, "los")
    fitted = Pipeline([("preprocess", preprocessing(features)), ("model", DummyRegressor(strategy="median"))]).fit(features, [1, 3, 7])
    model = tmp_path / "model.joblib"
    joblib.dump(fitted, model)
    monkeypatch.setattr(module, "model_location", lambda *args: (model, {"model_sha256": digest(model)}))
    frame["encounter_id"] = ["0001", "0002", "0003"]
    source = tmp_path / "input.csv"
    frame.to_csv(source, index=False)
    destination = tmp_path / "output.csv"
    actual = predict_batch(tmp_path, "abc", "los", source, destination)
    assert actual.encounter_id.tolist() == ["0001", "0002", "0003"]
    assert np.allclose(actual.predicted_days, fitted.predict(features))
    assert destination.with_suffix(".csv.json").exists()
    with pytest.raises(ValueError, match="differ from input"):
        predict_batch(tmp_path, "abc", "los", source, source)


def test_duplicate_csv_header_rejected_before_model_loading(tmp_path):
    source = tmp_path / "duplicate.csv"
    source.write_text("age,age\n[50-60),[60-70)\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unique column names"):
        predict_batch(tmp_path, "abc", "los", source, tmp_path / "out.csv")


def test_original_model_checksum_is_verified(tmp_path):
    import importlib.metadata
    from patient_risk.io import digest, write_json
    base_id = "123456789abc"
    base = tmp_path / "reports" / "runs" / base_id
    folder = base / "regression"
    folder.mkdir(parents=True)
    write_json(base / "manifest.json", {"versions": {name: importlib.metadata.version(name)
               for name in ["numpy", "pandas", "scipy", "scikit-learn", "joblib"]}, "code_sha256": {}})
    selection = folder / "selection.json"
    write_json(selection, {"model": "dummy"})
    write_json(base / "frozen_development.json", {"regression\\selection.json": digest(selection)})
    model = folder / "model_dummy.joblib"
    model.write_bytes(b"test-local-model-bytes")
    delivery = tmp_path / "reports" / "delivery" / base_id
    write_json(delivery / "delivery_manifest.json", {"source_artifact_sha256": {
        "regression/model_dummy.joblib": digest(model)}})
    assert model_location(tmp_path, base_id, "los")[0] == model
    model.write_bytes(b"tampered-model")
    with pytest.raises(ValueError, match="checksum mismatch"):
        model_location(tmp_path, base_id, "los")


@pytest.mark.parametrize("archived", [False, True])
def test_los_extension_can_predict_from_equivalent_rebuild_and_rejects_changes(tmp_path, archived):
    import importlib.metadata
    from patient_risk.io import digest, write_json
    base_id, extension_id = "123456789abc", "abc123456789"
    reports = tmp_path / "reports"
    base = reports / "runs" / base_id / "manifest.json"
    delivery = reports / "delivery" / base_id
    versions = {name: importlib.metadata.version(name)
                for name in ("numpy", "pandas", "scipy", "scikit-learn", "joblib")}
    original = {"run_id": base_id, "versions": versions, "config": {"seed": 42}, "code_sha256": {},
                "python": "3.13.5", "source_sha256": "original-data", "created_utc": "first"}
    published = delivery / "manifest.json"
    write_json(published, original)
    original_hash = digest(published)
    current = {**original, "created_utc": "rebuilt", "git_revision": "new-revision"}
    write_json(base, current)
    if archived:
        (delivery / "provenance").mkdir()
        published.rename(delivery / "provenance" / f"{original_hash}.json")
        write_json(published, current)
    folder = reports / "extensions" / "los" / extension_id
    write_json(folder / "manifest.json", {"extension_id": extension_id, "base_run": base_id,
               "base_manifest_sha256": original_hash})
    write_json(folder / "status.json", {"state": "complete"})
    model = tmp_path / "artifacts" / "los_extensions" / extension_id / "selected_model.joblib"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"historical-model")
    write_json(folder / "selection.json", {"model": "hgb", "model_sha256": digest(model)})
    assert model_location(tmp_path, base_id, "los", extension_id)[0] == model
    model.write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum mismatch"):
        model_location(tmp_path, base_id, "los", extension_id)
    write_json(base, {**current, "source_sha256": "different-data"})
    with pytest.raises(ValueError, match="identity"):
        model_location(tmp_path, base_id, "los", extension_id)
