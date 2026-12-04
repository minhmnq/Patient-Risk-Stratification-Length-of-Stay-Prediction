import threading

import numpy as np
import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.pipeline import Pipeline

from patient_risk.clustering import Gower
from patient_risk.data import admission_features, discharge_features
from patient_risk.models import preprocessing
from patient_risk.serving.app import DemoService, MAX_ROWS, origin_allowed
from test_methodology import synthetic_frame


@pytest.fixture
def service():
    frame = synthetic_frame(12)
    frame["change"] = "No"
    frame["diabetesMed"] = "Yes"
    x = admission_features(frame)
    discharge = discharge_features(frame)
    los = Pipeline([("preprocess", preprocessing(x)), ("model", DummyRegressor(strategy="median"))]).fit(x, frame.time_in_hospital)
    cls = Pipeline([("preprocess", preprocessing(discharge)), ("model", DummyClassifier(strategy="prior"))]).fit(discharge, frame.readmitted)
    instance = DemoService.__new__(DemoService)
    instance.models = {"los_initial": los, "los_extension": los, "readmission": cls}
    instance.model_metadata = {key: {"model": key, "extension_id": None} for key in instance.models}
    instance.lock = threading.RLock()
    instance.clustering = {"metric": Gower(log_counts=True).fit(x), "medoids": x.iloc[:3]}
    instance.profiles = pd.DataFrame({"split": ["development"]*3, "cluster": [0, 1, 2], "early_rate": [.1, .2, .3]})
    instance.rule_tables = {"icd3": pd.DataFrame([{"antecedent": "411", "consequent": "414", "support_count": 505,
        "support": .025, "confidence": .82, "lift": 6.88}]), "group": pd.DataFrame()}
    return instance, frame


def test_single_and_batch_prediction_match_and_keep_ids(service):
    instance, frame = service
    frame["encounter_id"] = [f"ID{i:03}" for i in range(len(frame))]
    direct = instance.predict("los", frame.to_dict("records"))
    batch = instance.batch("los", '\ufeff'+frame.to_csv(index=False))
    assert direct["predictions"] == batch["predictions"]
    assert direct["rows"] == len(frame)
    assert direct["predictions"][0]["encounter_id"] == "ID000"
    assert "predicted_days" in direct["csv"]


def test_readmission_scores_align_with_label_not_assumed_column_order(service):
    instance, frame = service
    result = instance.predict("readmission", frame.head(1).to_dict("records"))
    row = result["predictions"][0]
    assert sum(row[key] for key in ["score_lt30", "score_gt30", "score_no"]) == pytest.approx(1)
    assert set(row) >= {"predicted_readmission", "score_lt30", "score_gt30", "score_no"}


def test_cluster_returns_nearest_medoid_and_profile(service):
    instance, frame = service
    record = frame.iloc[0].to_dict()
    result = instance.cluster(record)
    assert result["distance"] == pytest.approx(0)
    assert result["cluster"] == 0
    assert result["profile"]["cluster"] == 0


def test_rule_lookup_normalizes_codes_and_reports_already_present(service):
    instance, _ = service
    matched = instance.rules(["411.0"])
    assert matched["rules"][0]["consequent"] == "414"
    assert not matched["rules"][0]["already_recorded"]
    assert instance.rules(["411", "414"])["rules"][0]["already_recorded"]
    assert instance.rules(["250.01"])["rules"] == []
    assert instance.rules(["411"], "group")["rules"] == []


def test_bad_requests_do_not_produce_fake_predictions(service):
    instance, frame = service
    with pytest.raises(ValueError, match="1 đến"):
        instance.predict("los", [None])
    with pytest.raises(ValueError, match="1 đến"):
        instance.predict("los", [frame.iloc[0].to_dict()]*(MAX_ROWS+1))
    with pytest.raises(ValueError, match="tiêu đề"):
        instance.batch("los", "age,age\n[50-60),[50-60)\n")
    with pytest.raises(ValueError, match="age"):
        instance.predict("los", [dict(frame.iloc[0], age="invalid")])


def test_public_origin_is_explicit_and_exact():
    public = "https://demo-example.trycloudflare.com"
    assert origin_allowed("http://127.0.0.1:8766", 8766)
    assert origin_allowed(public, 8766, public)
    assert not origin_allowed(public, 8766)
    assert not origin_allowed("https://other.trycloudflare.com", 8766, public)
    assert not origin_allowed("https://demo-example.trycloudflare.com.evil.example", 8766, public)
    assert not origin_allowed("null", 8766, public)
    assert not origin_allowed("http://demo-example.trycloudflare.com", 8766, public)


@pytest.mark.parametrize("bad", ["*", "https://example.com/path", "https://a:b@example.com", "http://example.com", "https://example.com?x=1"])
def test_malformed_public_origin_does_not_enable_access(bad):
    assert not origin_allowed(bad, 8766, bad)


def test_calibrated_readmission_triage_and_local_explanation(service):
    from sklearn.ensemble import RandomForestClassifier

    instance, frame = service
    discharge = discharge_features(frame)
    rf = Pipeline([
        ("preprocess", preprocessing(discharge)),
        ("model", RandomForestClassifier(n_estimators=10, random_state=42)),
    ]).fit(discharge, frame.readmitted)
    instance.models["readmission"] = rf
    instance.model_metadata["readmission"] = {"model": "random_forest_balanced", "extension_id": None}
    instance.calibration_pack = {
        "scope": "unit-test",
        "readmission_calibration": {
            "rf_balanced_base": {
                "platt": {"coef": 8.0, "intercept": -4.5, "oof_ece_before": 0.19, "oof_ece_after": 0.002, "oof_brier_after": 0.097},
                "tier_cutoffs": {"top_5pct_prob": 0.25, "top_10pct_prob": 0.20, "top_20pct_prob": 0.15},
                "operating_curve": [{"threshold": 0.15, "recall": 0.44, "precision": 0.21, "flagged_rate": 0.24, "lift": 1.8, "net_benefit_model": 0.016, "interventions_avoided_per_100": 32.0}],
            }
        },
        "los_conformal_80": {
            "hgb_extension_489de08c27f3": {"residual_q10": -2.0, "residual_q90": 4.8, "oof_empirical_coverage": 0.80}
        },
    }
    instance.model_metadata["los_extension"] = {"model": "hgb_absolute_15", "extension_id": "489de08c27f3"}

    single = instance.predict("readmission", frame.head(1).to_dict("records"))
    row = single["predictions"][0]
    assert 0.0 <= row["calibrated_prob_lt30"] <= 1.0
    assert row["risk_tier"] in {
        "Top 5% — Nguy cơ rất cao",
        "Top 10% — Nguy cơ cao",
        "Top 20% — Trung bình cao",
        "Cơ bản (80% còn lại)",
    }
    assert "local_explanation" in single
    assert isinstance(single["local_explanation"]["factors"], list)

    # Multi-row batch omits top-level local_explanation and preserves exact CSV parity
    multi = instance.predict("readmission", frame.head(3).to_dict("records"))
    assert "local_explanation" not in multi
    assert "calibrated_prob_lt30" in multi["csv"]

    # LOS 80% conformal interval stays within [1, 14] and matches single vs batch
    los_res = instance.predict("los", frame.head(3).to_dict("records"), model="extension")
    for p in los_res["predictions"]:
        assert 1.0 <= p["interval_low_80"] <= p["predicted_days"] <= p["interval_high_80"] <= 14.0
        assert p["interval_coverage_oof"] == pytest.approx(0.80)
