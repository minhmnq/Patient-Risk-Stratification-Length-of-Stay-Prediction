"""Unit tests for GPU/Colab extension metrics: ECE, Recall@Top-K, Platt calibration, DCA, Conformal LOS, and Apriori parity."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from mlxtend.frequent_patterns import apriori, fpgrowth
from mlxtend.preprocessing import TransactionEncoder

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from clinical_equity_and_dca import (
    compute_conformal_los_residuals,
    compute_decision_curve,
    nested_platt_calibrate,
)
from colab_ultra_benchmark import compute_ece, recall_at_topk


def test_compute_ece_perfect_and_shifted():
    y = np.array([0, 0, 0, 0, 1, 1, 1, 1], dtype=int)
    perfect = np.array([0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0])
    assert compute_ece(y, perfect) == pytest.approx(0.0)
    constant_half = np.full(8, 0.5)
    assert compute_ece(y, constant_half) == pytest.approx(0.0)
    overconfident = np.full(8, 0.8)
    assert compute_ece(y, overconfident) == pytest.approx(0.3, abs=1e-6)


def test_recall_at_topk_exact_values():
    y = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 0], dtype=int)
    scores = np.array([0.95, 0.90, 0.80, 0.70, 0.60, 0.50, 0.40, 0.30, 0.20, 0.10])
    recall, precision, lift = recall_at_topk(y, scores, 0.20)
    assert recall == pytest.approx(1.0)
    assert precision == pytest.approx(1.0)
    assert lift == pytest.approx(5.0)


def test_nested_platt_reduces_balanced_class_miscalibration():
    rng = np.random.default_rng(7)
    n = 2500
    folds = np.arange(n) % 5
    latent = rng.normal(0.0, 1.0, size=n)
    true_p = 1.0 / (1.0 + np.exp(-(1.2 * latent - 2.1)))
    y = (rng.random(n) < true_p).astype(int)
    # Simulate balanced class_weight inflation (raw scores shifted upward near 0.35-0.65)
    inflated_raw = 1.0 / (1.0 + np.exp(-(1.2 * latent - 0.1)))

    cal_oof, params = nested_platt_calibrate(inflated_raw, y, folds)
    assert cal_oof.shape == (n,)
    assert np.all((cal_oof >= 0.0) & (cal_oof <= 1.0))
    assert params["oof_ece_before"] > 0.15
    assert params["oof_ece_after"] < 0.03
    assert params["oof_brier_after"] < params["oof_brier_before"]


def test_decision_curve_formula_matches_vickers_elkin():
    y = np.array([1, 1, 0, 0, 0, 0, 0, 0, 0, 0], dtype=int)
    probs = np.array([0.35, 0.25, 0.22, 0.10, 0.08, 0.05, 0.04, 0.03, 0.02, 0.01])
    rows = compute_decision_curve(y, probs, np.array([0.20]))
    r = rows[0]
    # At pt=0.20, odds = 0.25; flagged = 3 (tp=2, fp=1)
    expected_nb = (2 / 10) - (1 / 10) * (0.20 / 0.80)
    expected_all = 0.20 - 0.80 * (0.20 / 0.80)
    assert r["net_benefit_model"] == pytest.approx(expected_nb, abs=1e-6)
    assert r["net_benefit_treat_all"] == pytest.approx(expected_all, abs=1e-6)
    assert r["net_benefit_treat_none"] == 0.0
    assert r["recall"] == pytest.approx(1.0)
    assert r["precision"] == pytest.approx(2 / 3, abs=1e-4)
    assert r["interventions_avoided_per_100"] == pytest.approx(((expected_nb - expected_all) / 0.25) * 100.0, abs=0.05)


def test_conformal_los_residuals_target_coverage_and_bounds():
    rng = np.random.default_rng(12)
    n = 2000
    folds = np.arange(n) % 5
    preds = rng.uniform(2.0, 9.0, size=n)
    noise = rng.normal(0.0, 1.5, size=n)
    y_los = np.clip(np.round(preds + noise), 1.0, 14.0)
    res = compute_conformal_los_residuals(y_los, preds, folds, alpha=0.20)
    assert res["target_coverage"] == pytest.approx(0.80)
    assert 0.76 <= res["oof_empirical_coverage"] <= 0.88
    assert res["residual_q10"] < 0.0 < res["residual_q90"]
    assert 0.0 < res["oof_mean_width_days"] <= 13.0
    assert len(res["strata"]) == 3


def test_mondrian_conformal_restores_high_stratum_coverage_under_heteroscedasticity():
    rng = np.random.default_rng(99)
    n = 4500
    folds = np.arange(n) % 5
    # Three predicted strata (<3.3, 3.3..4.1, >4.1) with sharply increasing right-skew noise in >4.1
    preds = np.concatenate([
        rng.uniform(2.5, 3.25, size=n // 3),
        rng.uniform(3.35, 4.05, size=n // 3),
        rng.uniform(4.2, 5.5, size=n // 3),
    ])
    scale = np.where(preds < 3.3, 0.7, np.where(preds <= 4.1, 1.4, 3.6))
    y_los = np.clip(preds + rng.normal(0.0, scale, size=n), 1.0, 14.0)

    pack, audit = compute_conformal_los_residuals(y_los, preds, folds, alpha=0.20, return_audit=True)
    df = pd.DataFrame(audit)
    glob_high = float(df[(df.method == "global_conformal_80") & (df.slice == "elevated_gt4_1")]["empirical_coverage"].iloc[0])
    mond_high = float(df[(df.method == "mondrian_conformal_80") & (df.slice == "elevated_gt4_1")]["empirical_coverage"].iloc[0])
    glob_low_w = float(df[(df.method == "global_conformal_80") & (df.slice == "short_lt3_3")]["mean_width_days"].iloc[0])
    mond_low_w = float(df[(df.method == "mondrian_conformal_80") & (df.slice == "short_lt3_3")]["mean_width_days"].iloc[0])

    # Global conformal severely under-covers elevated stratum, while Mondrian restores ~80% and narrows low stratum
    assert glob_high < 0.65
    assert 0.77 <= mond_high <= 0.85
    assert mond_low_w < glob_low_w
    assert pack["method"] == "mondrian_pred_strata_80"


def test_fpgrowth_apriori_exact_itemset_parity():
    baskets = [
        ["Circulatory", "Diabetes", "Respiratory"],
        ["Circulatory", "Diabetes"],
        ["Diabetes", "Digestive"],
        ["Circulatory", "Respiratory", "Genitourinary"],
        ["Circulatory", "Diabetes", "Genitourinary"],
    ] * 20
    te = TransactionEncoder()
    mat = pd.DataFrame(te.fit_transform(baskets), columns=te.columns_)
    fp = {frozenset(x) for x in fpgrowth(mat, min_support=0.10, use_colnames=True, max_len=3).itemsets}
    ap = {frozenset(x) for x in apriori(mat, min_support=0.10, use_colnames=True, max_len=3).itemsets}
    assert fp == ap
    assert len(fp) > 0


def test_extension_report_artifacts_schema_valid():
    ext_dir = ROOT / "reports/extensions/colab_ultra"
    pack = json.loads((ext_dir / "serving_calibration_pack.json").read_text(encoding="utf-8"))
    assert "rf_balanced_base" in pack["readmission_calibration"]
    assert "catboost_cpu_deployed" in pack["readmission_calibration"]
    for m in ("rf_balanced_base", "catboost_cpu_deployed"):
        entry = pack["readmission_calibration"][m]
        assert entry["platt"]["oof_ece_after"] < 0.01
        assert len(entry["operating_curve"]) >= 30
        c = entry["tier_cutoffs"]
        assert c["top_5pct_prob"] > c["top_10pct_prob"] > c["top_20pct_prob"]
    assert "catboost_cpu_deployed" in pack["los_conformal_80"]

    bench = json.loads((ext_dir / "gpu_perf_benchmark.json").read_text(encoding="utf-8"))
    assert bench["hardware"]["profile_id"]
    assert len(bench["benchmarks"]) >= 2

    dca = pd.read_csv(ext_dir / "decision_curve_analysis.csv")
    assert {"model", "threshold", "net_benefit_model", "interventions_avoided_per_100"}.issubset(dca.columns)
    fair = pd.read_csv(ext_dir / "subgroup_fairness_calibration.csv")
    assert {"subgroup_feature", "subgroup", "model", "early_ap", "calibrated_ece"}.issubset(fair.columns)
