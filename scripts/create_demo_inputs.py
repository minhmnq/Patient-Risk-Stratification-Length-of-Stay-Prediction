"""Create fictional CSV inputs to demonstrate inference; no patient records are copied."""
from pathlib import Path

import pandas as pd

from patient_risk.data import ADMISSION, DRUGS
from patient_risk.serving.predict import DISCHARGE_RAW


def main():
    root = Path(__file__).resolve().parents[1]
    admission = pd.DataFrame([
        {"encounter_id": "DEMO001", "age": "[60-70)", "gender": "Female", "race": "Caucasian",
         "admission_type_id": "1", "admission_source_id": "7", "number_outpatient": 0,
         "number_emergency": 0, "number_inpatient": 0},
        {"encounter_id": "DEMO002", "age": "[70-80)", "gender": "Male", "race": "AfricanAmerican",
         "admission_type_id": "2", "admission_source_id": "1", "number_outpatient": 2,
         "number_emergency": 1, "number_inpatient": 3},
        {"encounter_id": "DEMO003", "age": "[40-50)", "gender": "Female", "race": "Hispanic",
         "admission_type_id": "3", "admission_source_id": "1", "number_outpatient": 1,
         "number_emergency": 0, "number_inpatient": 1},
    ])
    discharge = admission.copy()
    defaults = {"medical_specialty": "InternalMedicine", "discharge_disposition_id": "1",
        "max_glu_serum": "None", "A1Cresult": "None", "change": "No", "diabetesMed": "Yes",
        "time_in_hospital": 4, "num_lab_procedures": 40, "num_procedures": 0,
        "num_medications": 10, "number_diagnoses": 5, "diag_1": "250.01", "diag_2": "414", "diag_3": "401",
        **{column: "No" for column in DRUGS}}
    defaults["insulin"] = "Steady"
    for column, value in defaults.items():
        discharge[column] = value
    folder = root / "examples"
    folder.mkdir(exist_ok=True)
    admission[["encounter_id", *ADMISSION]].to_csv(folder / "admission.csv", index=False)
    discharge[["encounter_id", *DISCHARGE_RAW]].to_csv(folder / "discharge.csv", index=False)
    print("Created three fictional admission/discharge inputs in examples/")


if __name__ == "__main__":
    main()
