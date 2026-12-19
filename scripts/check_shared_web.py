"""Check exported JS inference against Python on development and edge inputs."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from patient_risk.data import ADMISSION, EXCLUDED_DISCHARGES, load_data
from patient_risk.serving.app import DemoService
from patient_risk.serving.predict import DISCHARGE_RAW


def compare(actual, expected, path="result"):
    if isinstance(expected, dict):
        assert set(actual) == set(expected), (path, set(actual) ^ set(expected))
        for key in expected:
            if key == "csv":
                a = list(csv.DictReader(io.StringIO(actual[key])))
                b = list(csv.DictReader(io.StringIO(expected[key])))
                assert len(a) == len(b)
                for left, right in zip(a, b):
                    for column in right:
                        if column.startswith(("score_", "calibrated_", "interval_")) or column == "predicted_days":
                            assert abs(float(left[column])-float(right[column])) < 1e-10
                        else:
                            assert left[column] == right[column], (column, left[column], right[column])
            else:
                compare(actual[key], expected[key], path+"."+key)
    elif isinstance(expected, list):
        assert len(actual) == len(expected), path
        for index, (a, b) in enumerate(zip(actual, expected)):
            compare(a, b, f"{path}[{index}]")
    elif isinstance(expected, (int, float)) and not isinstance(expected, bool):
        assert np.isclose(actual, expected, atol=1e-10, rtol=0), (path, actual, expected)
    else:
        assert actual == expected, (path, actual, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--public", type=Path, default=Path(".delivery-cache/patient-risk-site/public"))
    parser.add_argument("--experiment", help="Use the exact approved model upgrades exported into this Site")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    service = DemoService(root, "fd45891cfdd2", "489de08c27f3")
    if args.experiment:
        from patient_risk.serving.promoted import apply_promoted_models
        apply_promoted_models(service, root, args.experiment)
    cases, expected = [], []

    def add(path, body, call):
        cases.append({"path": "/api/"+path, "body": body})
        try:
            expected.append({"result": call()})
        except (ValueError, TypeError, KeyError):
            expected.append({"error": True})

    # Only development patients; parity checks do not evaluate or select models.
    data = load_data(root / "data/raw/diabetic_data.csv")
    assignment = pd.read_csv(root / "reports/runs/fd45891cfdd2/patient_split.csv")
    ids = set(assignment.loc[assignment.split == "development", "patient_nbr"])
    sample = data[data.patient_nbr.isin(ids) & ~data.discharge_disposition_id.isin(EXCLUDED_DISCHARGES)].sample(256, random_state=906)
    admission = json.loads(sample[ADMISSION].to_json(orient="records")) + service.examples["los"]
    discharge = json.loads(sample[DISCHARGE_RAW].to_json(orient="records")) + service.examples["readmission"]
    for age in range(0, 100, 10):
        for count in [0, 1, 50, 2**25+1]:
            record = {**service.examples["los"][0], "age": f"[{age}-{age+10})",
                      "race": "?", "gender": "Unseen", "admission_type_id": "999",
                      "number_inpatient": str(count)}
            admission.append(record)
            discharge.append({**service.examples["readmission"][0], **record,
                              "medical_specialty": "Unknown new specialty", "diag_1": "E999", "diag_2": "", "diag_3": "250.01"})
    for task, records, choice in [("los", admission, "extension"), ("los", admission, "initial"), ("readmission", discharge, "extension")]:
        text = pd.DataFrame(records).fillna("").to_csv(index=False)
        body = {"task": task, "csv": text, "model": choice}
        add("batch", body, lambda: service.batch(task, text, choice))
    for record in admission:
        add("cluster", {"record": record}, lambda: service.cluster(record))
    for level in ["icd3", "group"]:
        for codes in [["411"], ["411", "414", "250.01"], ["V45", "E999", "786"], ["001", "?", ""], []]:
            add("rules", {"codes": codes, "level": level}, lambda: service.rules(codes, level))
    for task, record in [("los", service.examples["los"][0]), ("readmission", service.examples["readmission"][0])]:
        add("predict", {"task": task, "record": record}, lambda: service.predict(task, [record]))
        for bad in [{**record, "age": "wrong"}, {**record, "number_inpatient": -1}, {}, {**record, "admission_type_id": "nan"}]:
            add("predict", {"task": task, "record": bad}, lambda: service.predict(task, [bad]))
        for invalid in [True, " ", "0x10", 2**53, [], {"bad": 1}]:
            bad = {**record, "number_inpatient": invalid}
            add("predict", {"task": task, "record": bad}, lambda: service.predict(task, [bad]))
        for valid in [" 2 ", "2.0", "2e0"]:
            changed = {**record, "number_inpatient": valid}
            add("predict", {"task": task, "record": changed}, lambda: service.predict(task, [changed]))
    for bad in [{**service.examples["readmission"][0], "discharge_disposition_id": "11"},
                {**service.examples["readmission"][0], "time_in_hospital": "15"},
                {**service.examples["readmission"][0], "insulin": "wrong"}]:
        add("predict", {"task": "readmission", "record": bad}, lambda: service.predict("readmission", [bad]))
    for text in ["age,age\n1,2", "age\n[60-70)", "", "age\n"]:
        add("batch", {"task": "los", "csv": text}, lambda: service.batch("los", text))
    result = subprocess.run(["node", str(root / "scripts/check_shared_web.mjs"), str(args.public.resolve())],
                            input=json.dumps(cases), capture_output=True, text=True, encoding="utf-8", check=True)
    actual = json.loads(result.stdout)
    assert len(actual) == len(expected)
    for index, (left, right) in enumerate(zip(actual, expected)):
        if "error" in right:
            assert "error" in left, (index, left)
        else:
            assert "result" in left, (index, left)
            compare(left["result"], right["result"], str(index))
    print(f"Parity passed: {len(cases)} requests, {len(admission)} LOS/cluster records, {len(discharge)} readmission records, CSV and validation; tolerance 1e-10.")


if __name__ == "__main__":
    main()
