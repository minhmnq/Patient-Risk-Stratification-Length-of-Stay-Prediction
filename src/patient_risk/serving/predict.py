"""Predict LOS or readmission scores for a CSV using a saved local model."""
from __future__ import annotations

import argparse
import csv
import importlib.metadata
import re
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from patient_risk.data import (ADMISSION, COUNTS, DRUGS, LABELS, PRIOR, admission_features,
                               discharge_features)
from patient_risk.io import digest, read_json, write_json

AGE_LEVELS = {f"[{n}-{n+10})" for n in range(0, 100, 10)}
DISCHARGE_RAW = [*ADMISSION, "medical_specialty", "discharge_disposition_id", "max_glu_serum",
    "A1Cresult", "change", "diabetesMed", *DRUGS, *[c for c in COUNTS if c not in PRIOR],
    "diag_1", "diag_2", "diag_3"]


def validate_input(frame: pd.DataFrame, task: str) -> pd.DataFrame:
    if task not in {"los", "readmission"}:
        raise ValueError("Task must be los or readmission")
    if frame.empty or not frame.columns.is_unique:
        raise ValueError("Input must have rows and unique column names")
    required = ADMISSION if task == "los" else DISCHARGE_RAW
    missing = sorted(set(required) - set(frame))
    if missing:
        raise ValueError(f"Missing required input columns: {missing}")
    # Explicit allowlist: IDs, target columns and any other extras never reach the model.
    clean = frame[required].copy()
    if not clean.age.isin(AGE_LEVELS).all():
        raise ValueError("age must use a source interval such as [60-70)")
    counts = PRIOR if task == "los" else COUNTS
    for column in counts:
        if clean[column].map(lambda value: isinstance(value, (bool, np.bool_))).any():
            raise ValueError(f"{column} must contain nonnegative, finite integers, not booleans")
        numeric = pd.to_numeric(clean[column], errors="raise")
        if (not np.isfinite(numeric.to_numpy(dtype=float)).all() or (numeric < 0).any()
                or (numeric > 2**53-1).any() or (numeric % 1 != 0).any()):
            raise ValueError(f"{column} must contain nonnegative, finite integers")
        clean[column] = numeric.astype("int64")
    administrative = ["admission_type_id", "admission_source_id"]
    if task == "readmission":
        if not clean.time_in_hospital.between(1, 14).all():
            raise ValueError("time_in_hospital must be 1..14 for this study")
        administrative.append("discharge_disposition_id")
        levels = {"max_glu_serum": {"None", "Norm", ">200", ">300"},
                  "A1Cresult": {"None", "Norm", ">7", ">8"},
                  "change": {"Ch", "No"}, "diabetesMed": {"Yes", "No"},
                  **{column: {"No", "Steady", "Up", "Down"} for column in DRUGS}}
        for column, allowed in levels.items():
            if not clean[column].isin(allowed).all():
                raise ValueError(f"Unexpected value in {column}; allowed={sorted(allowed)}")
        # This model's readmission cohort excluded death and hospice dispositions.
        from patient_risk.data import EXCLUDED_DISCHARGES
    for column in administrative:
        if clean[column].map(lambda value: isinstance(value, (bool, np.bool_))).any():
            raise ValueError(f"{column} must contain integer category codes, not booleans")
        numeric = pd.to_numeric(clean[column], errors="raise")
        if (not np.isfinite(numeric.to_numpy(dtype=float)).all() or (numeric < 0).any()
                or (numeric > 2**53-1).any() or (numeric % 1 != 0).any()):
            raise ValueError(f"{column} must contain integer category codes")
        clean[column] = numeric.astype("int64").astype(str)
    if task == "readmission" and clean.discharge_disposition_id.isin(EXCLUDED_DISCHARGES).any():
        raise ValueError("Death/hospice encounters are outside the readmission training cohort")
    for column in clean:
        if column not in counts:
            clean[column] = clean[column].astype(object).where(clean[column].notna(), np.nan)
    return admission_features(clean) if task == "los" else discharge_features(clean)


def model_location(root: Path, base_id: str, task: str, extension_id=None):
    if not re.fullmatch(r"[a-f0-9]{12}", base_id):
        raise ValueError("Invalid initial run ID")
    if task not in {"los", "readmission"}:
        raise ValueError("Invalid task")
    base = root / "reports" / "runs" / base_id
    manifest = read_json(base / "manifest.json")
    for name in ["numpy", "pandas", "scipy", "scikit-learn", "joblib"]:
        if importlib.metadata.version(name) != manifest["versions"][name]:
            raise ValueError(f"Library differs from saved model environment: {name}")
    for name, expected in manifest["code_sha256"].items():
        if digest(root / "src" / "patient_risk" / name) != expected:
            raise ValueError(f"Training source differs from saved model: {name}")
    if extension_id:
        if task != "los" or not re.fullmatch(r"[a-f0-9]{12}", extension_id):
            raise ValueError("A LOS extension ID is valid only for task los")
        folder = root / "reports" / "extensions" / "los" / extension_id
        extension = read_json(folder / "manifest.json")
        if extension["base_run"] != base_id or extension["base_manifest_sha256"] != digest(base / "manifest.json"):
            raise ValueError("Extension belongs to a different initial experiment")
        if read_json(folder / "status.json")["state"] != "complete":
            raise ValueError("Extension training is incomplete")
        selection = read_json(folder / "selection.json")
        model_path = root / "artifacts" / "los_extensions" / extension_id / "selected_model.joblib"
        expected = selection["model_sha256"]
        scope = "development-only extension; no independent test evaluation"
    else:
        model_task = "regression" if task == "los" else "classification"
        selection_path = base / model_task / "selection.json"
        frozen = read_json(base / "frozen_development.json")
        # Frozen keys were generated on the training host; accept slash normalization.
        normalized = {key.replace("\\", "/"): value for key, value in frozen.items()}
        if digest(selection_path) != normalized[f"{model_task}/selection.json"]:
            raise ValueError("Model selection differs from frozen development")
        selection = read_json(selection_path)
        name = selection["model"]
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
            raise ValueError("Invalid model name in selection")
        model_path = base / model_task / f"model_{name}.joblib"
        delivery = read_json(root / "reports" / "delivery" / base_id / "delivery_manifest.json")
        hashes = delivery["source_artifact_sha256"]
        expected = hashes[f"{model_task}/model_{name}.joblib"]
        scope = "model selected in initial study; historical test evaluation in initial report"
    if digest(model_path) != expected:
        raise ValueError("Saved model checksum mismatch")
    return model_path, {"base_run": base_id, "extension_id": extension_id,
                        "model": selection["model"], "model_sha256": expected, "scope": scope}


def predict_batch(root, base_id, task, input_path: Path, output_path: Path, extension_id=None):
    if input_path.resolve() == output_path.resolve():
        raise ValueError("Prediction output must differ from input CSV")
    with input_path.open(encoding="utf-8-sig", newline="") as source:
        header = next(csv.reader(source), [])
    if not header or len(header) != len(set(header)):
        raise ValueError("CSV must have nonempty, unique column names")
    frame = pd.read_csv(input_path, dtype=str, keep_default_na=False, na_values=["?", ""], low_memory=False)
    features = validate_input(frame, task)
    model_path, metadata = model_location(root, base_id, task, extension_id)
    fitted = joblib.load(model_path)
    if list(fitted.feature_names_in_) != list(features):
        raise ValueError("Saved model feature order differs from validated input")
    output = pd.DataFrame({"input_row": np.arange(1, len(frame) + 1)})
    for column in ["encounter_id", "patient_nbr"]:
        if column in frame:
            output[column] = frame[column]
    prediction = fitted.predict(features)
    if task == "los":
        if not np.isfinite(prediction).all():
            raise ValueError("Model produced nonfinite LOS")
        output["predicted_days"] = np.clip(prediction, 1, 14)
    else:
        if not set(prediction).issubset(LABELS) or set(fitted.classes_) != set(LABELS):
            raise ValueError("Model produced unexpected readmission classes")
        scores = fitted.predict_proba(features)
        if not np.isfinite(scores).all() or not np.allclose(scores.sum(axis=1), 1) or (scores < 0).any():
            raise ValueError("Invalid model scores")
        output["predicted_readmission"] = prediction
        for label, column in [("<30", "score_lt30"), (">30", "score_gt30"), ("NO", "score_no")]:
            output[column] = scores[:, list(fitted.classes_).index(label)]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(output_path, index=False)
    write_json(output_path.with_suffix(output_path.suffix + ".json"), {**metadata,
        "task": task, "input_file": input_path.name, "input_sha256": digest(input_path),
        "output_sha256": digest(output_path), "rows": len(output), "features": list(features),
        "score_interpretation": "Uncalibrated class scores, not clinically validated probabilities" if task == "readmission" else "Days before rounding, clipped to source 1..14 range"})
    return output


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-run", required=True)
    parser.add_argument("--task", choices=["los", "readmission"], required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--los-extension")
    args = parser.parse_args()
    result = predict_batch(Path(__file__).resolve().parents[3], args.base_run, args.task,
                           args.input, args.output, args.los_extension)
    print(f"Predicted {len(result)} rows: {args.output}")


if __name__ == "__main__":
    main()
