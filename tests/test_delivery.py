from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from delivery_analysis import aligned_predictions, load_oof, subgroup_metrics, verify_run


def frame():
    return pd.DataFrame({"encounter_id": [10, 11, 12, 13], "patient_nbr": [1, 1, 2, 2],
                         "readmitted": ["<30", "NO", "NO", ">30"]})


def save_oof(folder, reversed_indices=False, split_patient=False):
    data = frame()
    folds = [0, 1, 1, 1] if split_patient else [0, 0, 1, 1]
    data.assign(fold=folds)[["encounter_id", "patient_nbr", "fold"]].to_csv(folder / "fold_assignment.csv", index=False)
    for fold in [0, 1]:
        indices = np.flatnonzero(np.array(folds) == fold)
        if reversed_indices:
            indices = indices[::-1]
        np.savez(folder / f"cv_dummy_{fold}.npz", indices=indices,
                 prediction=data.iloc[indices].readmitted.to_numpy(dtype=str),
                 early=np.where(data.iloc[indices].readmitted == "<30", .8, .1))


def test_oof_uses_saved_row_indices_not_checkpoint_order(tmp_path):
    save_oof(tmp_path, reversed_indices=True)
    actual = load_oof(tmp_path, "dummy", frame(), "classification")
    assert actual.actual.equals(actual.predicted)
    assert actual["p_<30"].tolist() == [.8, .1, .1, .1]


def test_oof_rejects_patient_spanning_validation_folds(tmp_path):
    save_oof(tmp_path, split_patient=True)
    with pytest.raises(ValueError, match="multiple validation"):
        load_oof(tmp_path, "dummy", frame(), "classification")


def test_oof_rejects_corrupt_coverage(tmp_path):
    save_oof(tmp_path)
    np.savez(tmp_path / "cv_dummy_0.npz", indices=[0, 0], prediction=["NO", "NO"], early=[.1, .1])
    with pytest.raises(ValueError, match="indices"):
        load_oof(tmp_path, "dummy", frame(), "classification")


def test_predictions_align_by_both_ids_and_reject_missing_rows(tmp_path):
    data = frame()
    saved = data.rename(columns={"readmitted": "actual"}).assign(predicted="NO")
    path = tmp_path / "prediction.csv.gz"
    saved.iloc[::-1].to_csv(path, index=False, compression="gzip")
    assert aligned_predictions(path, data).encounter_id.tolist() == [10, 11, 12, 13]
    saved.iloc[:-1].to_csv(path, index=False, compression="gzip")
    with pytest.raises(ValueError, match="coverage"):
        aligned_predictions(path, data)


def test_subgroups_count_encounters_patients_and_handle_no_early_events():
    data = frame().assign(age="[60-70)", gender="Female", race="Caucasian",
                          admission_type_id="1", number_inpatient=[0, 0, 1, 1])
    predictions = data[["encounter_id", "patient_nbr"]].assign(
        actual=data.readmitted, predicted="NO", **{"p_<30": .1})
    rows = subgroup_metrics(data, predictions, predictions, "classification", "dummy")
    groups = {r["group"]: r for r in rows if r["feature"] == "prior_inpatient"}
    assert groups["0"]["patients"] == 1
    assert groups["0"]["encounters"] == 2
    assert groups["0"]["early_recall"] == 0
    assert groups["1"]["early_ap"] is None
    assert groups["1"]["early_recall"] is None


def test_run_verification_rejects_path_traversal(tmp_path):
    with pytest.raises(ValueError, match="hexadecimal"):
        verify_run(tmp_path, "../../outside")
