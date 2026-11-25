from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from cohort_audit import cohort_tables


def test_after_filter_keeps_unique_people_labels_and_column_denominators():
    data = pd.DataFrame({
        "patient_nbr": [21, 21, 22, 23, 24],
        "discharge_disposition_id": ["1", "11", "13", "1", "1"],
        "readmitted": ["<30", "NO", "NO", ">30", "NO"],
        "diag_1": ["250.4", "V10", "780", "E111", "414"],
        "diag_2": [None, None, None, None, "414"], "diag_3": [None] * 5,
        "race": [None, None, "Other", None, "Other"],
        "A1Cresult": ["None"] * 5,
    })
    split = pd.DataFrame({"patient_nbr": [21, 22, 23, 24],
                          "split": ["development", "development", "test", "test"]})
    counts, missing = cohort_tables(data, split)
    all_rows = counts[counts.split.eq("all")].set_index("cohort")
    assert all_rows.loc["admission", ["encounters", "patients"]].tolist() == [5, 4]
    assert all_rows.loc["readmission", ["encounters", "patients", "label_<30", "label_>30", "label_NO"]].tolist() == [3, 3, 1, 1, 1]
    assert all_rows.loc["association_group", ["encounters", "patients", "label_NO"]].tolist() == [2, 2, 1]
    assert all_rows.loc["association_icd3", "encounters"] == 3
    test = counts[counts.split.eq("test")].set_index("cohort")
    assert test.loc["association_group", "label_NO_fraction"] == 1
    values = missing.set_index(["split", "cohort", "feature"])
    assert values.loc[("all", "readmission", "race"), "missing_fraction"] == pytest.approx(2/3)
    assert values.loc[("all", "association_group", "race"), "missing_fraction"] == 0.5
    assert values.loc[("all", "admission", "A1Cresult"), "missing_count"] == 0
    with pytest.raises(ValueError, match="assignment"):
        cohort_tables(data, split.iloc[1:])
