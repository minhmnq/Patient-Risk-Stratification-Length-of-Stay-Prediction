from __future__ import annotations

import csv
import io
import re
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from .io import digest, write_json

SOURCE_URL = "https://archive.ics.uci.edu/static/public/296/diabetes%2B130-us%2Bhospitals%2Bfor%2Byears%2B1999-2008.zip"
EXPECTED_CSV_SHA256 = "0689e7ec031237dc63031b938805c48377748761a3b26acab621567afa24df97"
LABELS = ["<30", ">30", "NO"]
EXCLUDED_DISCHARGES = {"11", "19", "20", "21", "13", "14"}
PRIOR = ["number_outpatient", "number_emergency", "number_inpatient"]
ADMISSION = ["age", "gender", "race", "admission_type_id", "admission_source_id", *PRIOR]
COUNTS = ["time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
          "number_diagnoses", *PRIOR]
DRUGS = ["metformin", "repaglinide", "nateglinide", "chlorpropamide", "glimepiride",
         "acetohexamide", "glipizide", "glyburide", "tolbutamide", "pioglitazone",
         "rosiglitazone", "acarbose", "miglitol", "troglitazone", "tolazamide",
         "examide", "citoglipton", "insulin", "glyburide-metformin", "glipizide-metformin",
         "glimepiride-pioglitazone", "metformin-rosiglitazone", "metformin-pioglitazone"]
REQUIRED = {"encounter_id", "patient_nbr", "race", "gender", "age", "weight",
            "admission_type_id", "discharge_disposition_id", "admission_source_id", "payer_code",
            "medical_specialty", "diag_1", "diag_2", "diag_3", "max_glu_serum", "A1Cresult",
            "change", "diabetesMed", "readmitted", *COUNTS, *DRUGS}


def download(raw: Path) -> None:
    raw.mkdir(parents=True, exist_ok=True)
    names = ["diabetic_data.csv", "IDS_mapping.csv"]
    if not all((raw / name).exists() for name in names):
        with urllib.request.urlopen(SOURCE_URL, timeout=90) as response:
            payload = response.read()
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            # Explicit members only; no archive-controlled extraction paths.
            for name in names:
                (raw / name).write_bytes(archive.read(name))
    actual_hash = digest(raw / names[0])
    if actual_hash != EXPECTED_CSV_SHA256:
        raise ValueError("Source CSV checksum differs from reviewed UCI release")
    write_json(raw / "source.json", {"url": SOURCE_URL, "license": "CC BY 4.0",
                                    "sha256": {name: digest(raw / name) for name in names}})


def load_data(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=["?"], low_memory=False)
    if set(df) != REQUIRED:
        raise ValueError(f"Unexpected schema: missing={REQUIRED-set(df)}, extra={set(df)-REQUIRED}")
    for column in ["encounter_id", "patient_nbr", *COUNTS]:
        values = pd.to_numeric(df[column], errors="raise")
        if values.isna().any() or (values % 1 != 0).any():
            raise ValueError(f"Invalid integer column: {column}")
        df[column] = values.astype("int64")
    if df.encounter_id.duplicated().any():
        raise ValueError("Duplicate encounter_id")
    if not df.readmitted.isin(LABELS).all():
        raise ValueError("Unexpected readmission label")
    if not df.time_in_hospital.between(1, 14).all():
        raise ValueError("LOS outside source selection range 1..14")
    if (df[COUNTS] < 0).any().any():
        raise ValueError("Negative counts")
    if not df.age.str.fullmatch(r"\[(?:0|[1-9]0)-(?:[1-9]0|100)\)").all():
        raise ValueError("Unexpected age category")
    for column, levels in {"A1Cresult": {"None", "Norm", ">7", ">8"},
                           "max_glu_serum": {"None", "Norm", ">200", ">300"}}.items():
        if not df[column].isin(levels).all():
            raise ValueError(f"Invalid test levels: {column}")
    return df


def read_id_mapping(path: Path) -> dict:
    result = {}
    current = None
    for row in csv.reader(io.StringIO(path.read_text(encoding="utf-8"))):
        if not row or not row[0].strip():
            continue
        key = row[0].strip()
        if key.endswith("_id"):
            current = key
            result[current] = {}
        elif current and len(row) >= 2:
            if key in result[current]:
                raise ValueError(f"Duplicate mapping {current}/{key}")
            result[current][key] = row[1].strip()
    if set(result) != {"admission_type_id", "admission_source_id", "discharge_disposition_id"}:
        raise ValueError("Missing mapping table")
    return result


def diagnosis_group(value) -> str:
    if pd.isna(value) or value in ("?", ""):
        return "Missing"
    value = str(value).strip().upper()
    if value.startswith(("V", "E")):
        return "Other"
    if not re.fullmatch(r"\d{1,3}(?:\.\d+)?", value):
        raise ValueError(f"Unrecognized ICD-9 code: {value}")
    number = int(value.split(".")[0])
    if number == 250:
        return "Diabetes"
    for low, high, special, name in [
        (390, 459, 785, "Circulatory"), (460, 519, 786, "Respiratory"),
        (520, 579, 787, "Digestive"), (800, 999, None, "Injury"),
        (710, 739, None, "Musculoskeletal"), (580, 629, 788, "Genitourinary"),
        (140, 239, None, "Neoplasms")]:
        if low <= number <= high or number == special:
            return name
    return "Other"


def readmission_mask(df: pd.DataFrame) -> pd.Series:
    return df.readmitted.isin(LABELS) & ~df.discharge_disposition_id.isin(EXCLUDED_DISCHARGES)


def split_patients(df: pd.DataFrame, seed: int, test_size: float) -> pd.DataFrame:
    development, test = next(GroupShuffleSplit(n_splits=1, test_size=test_size,
                                               random_state=seed).split(df, groups=df.patient_nbr))
    assert_disjoint(df.iloc[development].patient_nbr, df.iloc[test].patient_nbr)
    assignment = df[["patient_nbr"]].drop_duplicates().sort_values("patient_nbr")
    test_ids = set(df.iloc[test].patient_nbr)
    assignment["split"] = np.where(assignment.patient_nbr.isin(test_ids), "test", "development")
    return assignment


def assert_disjoint(left, right) -> None:
    if set(left) & set(right):
        raise ValueError("Patient leakage between splits")


def admission_features(df: pd.DataFrame) -> pd.DataFrame:
    result = df[ADMISSION].copy()
    result["age"] = result.age.str.extract(r"\[(\d+)-", expand=False).astype(float) / 10
    return result


def discharge_features(df: pd.DataFrame) -> pd.DataFrame:
    result = admission_features(df)
    columns = ["medical_specialty", "discharge_disposition_id", "max_glu_serum", "A1Cresult",
               "change", "diabetesMed", *DRUGS, *[c for c in COUNTS if c not in PRIOR]]
    for column in columns:
        result[column] = df[column]
    for column in ["diag_1", "diag_2", "diag_3"]:
        result[column + "_group"] = df[column].map(diagnosis_group)
    return result
