"""End-to-end 1e-10 parity test between Python DemoService and JS Web Worker engine.mjs.

Runs without gitignored data/raw or saved binary artifacts so GitHub Actions CI enforces
Python-vs-JS schema, numeric (1e-10), Mondrian Conformal, Platt calibration, and local
perturbation explanation parity on every push and pull request.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pandas as pd
import pytest
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestClassifier
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from build_shared_web import export_model, write_json
from check_shared_web import compare
from patient_risk.clustering import Gower
from patient_risk.data import ADMISSION, COUNTS, DRUGS, EXCLUDED_DISCHARGES, PRIOR, admission_features, discharge_features
from patient_risk.models import preprocessing
from patient_risk.serving.app import DemoService, json_clean
from patient_risk.serving.predict import DISCHARGE_RAW
from test_methodology import synthetic_frame


def test_all_js_and_mjs_modules_pass_node_syntax_check():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not installed")
    targets = [
        ROOT / "src/patient_risk/serving/web/app.js",
        ROOT / "src/patient_risk/serving/shared/engine.mjs",
        ROOT / "src/patient_risk/serving/shared/client.mjs",
        ROOT / "src/patient_risk/serving/shared/worker.mjs",
        ROOT / "scripts/check_shared_web.mjs",
        ROOT / "scripts/check_exported_model.mjs",
    ]
    for target in targets:
        assert target.is_file(), f"Missing JS file: {target}"
        subprocess.run([node, "--check", str(target)], check=True, capture_output=True, text=True)


def test_python_demoservice_and_js_worker_engine_match_at_1e_10(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js not installed")

    frame = synthetic_frame(48)
    frame["change"] = ["No" if i % 2 == 0 else "Ch" for i in range(len(frame))]
    frame["diabetesMed"] = ["Yes" if i % 3 else "No" for i in range(len(frame))]
    # Ensure non-excluded discharge dispositions for readmission cohort
    frame["discharge_disposition_id"] = ["1" if i % 2 == 0 else "6" for i in range(len(frame))]

    x_adm = admission_features(frame)
    x_dis = discharge_features(frame)

    los_init = Pipeline([
        ("preprocess", preprocessing(x_adm)),
        ("model", DummyRegressor(strategy="median")),
    ]).fit(x_adm, frame.time_in_hospital)

    los_ext = Pipeline([
        ("preprocess", preprocessing(x_adm)),
        ("model", HistGradientBoostingRegressor(
            loss="absolute_error", early_stopping=False, max_iter=20,
            max_leaf_nodes=7, min_samples_leaf=5, random_state=42,
        )),
    ]).fit(x_adm, frame.time_in_hospital)

    readm_rf = Pipeline([
        ("preprocess", preprocessing(x_dis)),
        ("model", RandomForestClassifier(
            n_estimators=15, max_depth=5, class_weight="balanced", random_state=42,
        )),
    ]).fit(x_dis, frame.readmitted)

    service = DemoService.__new__(DemoService)
    service.root = None
    service.base_run = "fd45891cfdd2"
    service.los_extension = "489de08c27f3"
    service.lock = threading.RLock()
    service.models = {
        "los_initial": los_init,
        "los_extension": los_ext,
        "readmission": readm_rf,
    }
    service.model_metadata = {
        "los_initial": {"model": "dummy", "extension_id": None},
        "los_extension": {"model": "hgb_absolute_15", "extension_id": "489de08c27f3"},
        "readmission": {"model": "random_forest_balanced", "extension_id": None},
    }
    service.clustering = {
        "metric": Gower(log_counts=True).fit(x_adm),
        "medoids": x_adm.iloc[:3].copy(),
    }
    service.profiles = pd.DataFrame({
        "split": ["development"] * 3,
        "cluster": [0, 1, 2],
        "early_rate": [0.10, 0.12, 0.15],
    })
    service.mapping = {
        "admission_type_id": {"1": "Emergency", "3": "Elective"},
        "admission_source_id": {"1": "Physician Referral", "7": "Emergency Room"},
        "discharge_disposition_id": {"1": "Discharged to home", "6": "Home health"},
    }
    service.rule_tables = {
        "icd3": pd.DataFrame([{
            "antecedent": "411", "consequent": "414",
            "support_count": 505, "support": 0.025, "confidence": 0.82, "lift": 6.88,
        }]),
        "group": pd.DataFrame(),
    }
    adm_examples = json.loads(frame[ADMISSION].head(3).to_json(orient="records"))
    dis_examples = json.loads(frame[DISCHARGE_RAW].head(3).to_json(orient="records"))
    service.examples = {"los": adm_examples, "readmission": dis_examples}
    service.calibration_pack = {
        "scope": "synthetic-parity-test",
        "readmission_calibration": {
            "rf_balanced_base": {
                "platt": {
                    "coef": 8.437,
                    "intercept": -4.830,
                    "oof_ece_before": 0.198,
                    "oof_ece_after": 0.0023,
                    "oof_brier_after": 0.0976,
                },
                "tier_cutoffs": {
                    "top_5pct_prob": 0.2417,
                    "top_10pct_prob": 0.2034,
                    "top_20pct_prob": 0.1619,
                },
                "operating_curve": [{
                    "threshold": 0.15, "recall": 0.4366, "precision": 0.2064,
                    "flagged_rate": 0.2436, "lift": 1.792, "net_benefit_model": 0.016176,
                    "interventions_avoided_per_100": 32.38,
                }],
            }
        },
        "los_conformal_80": {
            "dummy_median": {
                "residual_q10": -3.0,
                "residual_q90": 5.0,
                "oof_empirical_coverage": 0.9221,
            },
            "hgb_extension_489de08c27f3": {
                "method": "mondrian_pred_strata_80",
                "cutoffs": [3.3, 4.1],
                "residual_q10": -2.0005,
                "residual_q90": 5.0,
                "oof_empirical_coverage": 0.8431,
                "strata": [
                    {"name": "short_lt3_3", "min_pred": None, "max_pred": 3.3, "residual_q10": -1.9, "residual_q90": 4.2, "oof_empirical_coverage": 0.801},
                    {"name": "standard_3_3_to_4_1", "min_pred": 3.3, "max_pred": 4.1, "residual_q10": -2.1, "residual_q90": 5.1, "oof_empirical_coverage": 0.805},
                    {"name": "elevated_gt4_1", "min_pred": 4.1, "max_pred": None, "residual_q10": -2.4, "residual_q90": 6.8, "oof_empirical_coverage": 0.798},
                ],
            },
        },
    }

    spec = {
        "format": 1,
        "metadata": service.metadata(),
        "counts": COUNTS,
        "prior": PRIOR,
        "excluded_discharges": sorted(EXCLUDED_DISCHARGES),
        "models": {name: export_model(model, tmp_path, name) for name, model in service.models.items()},
        "cluster": {
            "specs": service.clustering["metric"].specs,
            "log_counts": service.clustering["metric"].log_counts,
            "medoids": json_clean(service.clustering["medoids"].to_dict("records")),
            "profiles": json_clean(service.profiles.to_dict("records")),
        },
        "rules": {level: json_clean(tbl.to_dict("records")) for level, tbl in service.rule_tables.items()},
    }
    write_json(tmp_path / "models.json", spec)
    shutil.copyfile(ROOT / "src/patient_risk/serving/shared/engine.mjs", tmp_path / "engine.mjs")

    cases, expected = [], []

    def add(path: str, body, fn):
        cases.append({"path": path, "body": body})
        try:
            expected.append({"result": fn()})
        except (ValueError, TypeError, KeyError):
            expected.append({"error": True})

    add("/api/metadata", None, service.metadata)

    # Single predictions (including edge cases: unseen specialty, missing race, large count)
    edge_adm = {**adm_examples[0], "race": "?", "gender": "Unseen", "number_inpatient": str(2**25 + 1)}
    edge_dis = {**dis_examples[0], **edge_adm, "medical_specialty": "?", "diag_1": "411.0", "diag_2": "E888", "diag_3": ""}

    for rec in [*adm_examples, edge_adm]:
        add("/api/predict", {"task": "los", "record": rec, "model": "extension"},
            lambda r=rec: service.predict("los", [r], "extension"))
        add("/api/predict", {"task": "los", "record": rec, "model": "initial"},
            lambda r=rec: service.predict("los", [r], "initial"))
        add("/api/cluster", {"record": rec}, lambda r=rec: service.cluster(r))

    for rec in [*dis_examples, edge_dis]:
        add("/api/predict", {"task": "readmission", "record": rec},
            lambda r=rec: service.predict("readmission", [r]))

    # Multi-row CSV batches
    adm_csv = pd.DataFrame([*adm_examples, edge_adm]).fillna("").to_csv(index=False)
    dis_csv = pd.DataFrame([*dis_examples, edge_dis]).fillna("").to_csv(index=False)
    add("/api/batch", {"task": "los", "csv": adm_csv, "model": "extension"},
        lambda: service.batch("los", adm_csv, "extension"))
    add("/api/batch", {"task": "readmission", "csv": dis_csv, "model": "extension"},
        lambda: service.batch("readmission", dis_csv, "extension"))

    # Rule lookup & invalid input rejection parity
    add("/api/rules", {"codes": ["411", "414"], "level": "icd3"}, lambda: service.rules(["411", "414"], "icd3"))
    for bad in [
        {"task": "los", "record": {**adm_examples[0], "age": "invalid"}},
        {"task": "los", "record": {**adm_examples[0], "number_inpatient": True}},
        {"task": "readmission", "record": {**dis_examples[0], "discharge_disposition_id": "11"}},
    ]:
        add("/api/predict", bad, lambda b=bad: service.predict(b["task"], [b["record"]]))

    proc = subprocess.run(
        [node, str(ROOT / "scripts/check_shared_web.mjs"), str(tmp_path)],
        input=json.dumps(cases),
        text=True,
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    actual = json.loads(proc.stdout)
    assert len(actual) == len(expected)
    for idx, (act, exp) in enumerate(zip(actual, expected)):
        if "error" in exp:
            assert "error" in act, (idx, act)
        else:
            assert "result" in act, (idx, act)
            compare(act["result"], exp["result"], f"case[{idx}]")
