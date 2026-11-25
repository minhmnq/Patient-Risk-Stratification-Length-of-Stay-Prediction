"""Encounter, patient and missing-value denominators for the published cohorts."""
from pathlib import Path

import pandas as pd

from patient_risk.data import LABELS, diagnosis_group, readmission_mask
from patient_risk.io import read_json


def cohort_tables(data, assignment):
    by_patient = assignment.set_index("patient_nbr").split
    if (not by_patient.index.is_unique or set(by_patient.index) != set(data.patient_nbr)
            or not by_patient.isin(["development", "test"]).all()):
        raise ValueError("Invalid patient assignment for cohort audit")
    split = data.patient_nbr.map(by_patient)
    diagnoses = data[["diag_1", "diag_2", "diag_3"]]
    codes = pd.unique(diagnoses.to_numpy().ravel())
    specific_codes = {code for code in codes if pd.notna(code)
                      and diagnosis_group(code) not in {"Other", "Missing"}}
    specific = diagnoses.isin(specific_codes)
    numeric = diagnoses.apply(lambda col: col.astype("string").str.match(r"^[0-9]", na=False))
    masks = {
        "admission": pd.Series(True, index=data.index),
        "readmission": readmission_mask(data),
        "association_group": specific.any(axis=1),
        "association_icd3": numeric.any(axis=1),
    }
    counts, missing = [], []
    for name in ["all", "development", "test"]:
        for cohort, mask in masks.items():
            selected = data.loc[mask if name == "all" else mask & split.eq(name)]
            n = len(selected)
            row = {"split": name, "cohort": cohort, "encounters": n,
                   "patients": selected.patient_nbr.nunique()}
            labels = selected.readmitted.value_counts()
            for label in LABELS:
                count = int(labels.get(label, 0))
                row["label_" + label] = count
                row["label_" + label + "_fraction"] = count / n if n else None
            counts.append(row)
            for feature, count in selected.isna().sum().items():
                missing.append({"split": name, "cohort": cohort, "feature": feature,
                                "encounters": n, "missing_count": int(count),
                                "missing_fraction": count / n if n else None})
    return pd.DataFrame(counts), pd.DataFrame(missing)


def write_cohort_audit(data, run: Path, destination: Path):
    counts, missing = cohort_tables(data, pd.read_csv(run / "patient_split.csv"))
    for level in ["group", "icd3"]:
        for split in ["development", "test"]:
            summary = read_json(run / "association" / f"{level}_{split}_summary.json")
            rows = counts[counts.split.eq(split)].set_index("cohort").encounters
            eligible = rows["association_" + level]
            if eligible != summary["eligible_transactions"] or rows["admission"] - eligible != summary["empty_transactions"]:
                raise ValueError(f"Cohort audit disagrees with mined baskets for {split}/{level}")
    counts.to_csv(destination / "cohort_audit.csv", index=False)
    missing.to_csv(destination / "missingness_by_cohort.csv", index=False)
