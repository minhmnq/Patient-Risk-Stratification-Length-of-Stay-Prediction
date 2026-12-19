"""Subgroup Fairness/Calibration Audit, Decision Curve Analysis (DCA), and Serving Calibration Pack.

Operates strictly on frozen 5-fold development OOF predictions (zero held-out test usage).
Generates:
  - subgroup_fairness_calibration.csv & subgroup_fairness.png
  - decision_curve_analysis.csv & decision_curve.png
  - serving_calibration_pack.json (Platt calibration params, operating-point curve, LOS 80% conformal bounds)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, f1_score

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from colab_ultra_benchmark import (
    compute_ece,
    load_frozen_development,
    load_reference_oof,
)
from patient_risk.data import LABELS
from patient_risk.io import write_json


def age_band(age_str: pd.Series) -> pd.Series:
    mapping = {
        "[0-10)": "0-39", "[10-20)": "0-39", "[20-30)": "0-39", "[30-40)": "0-39",
        "[40-50)": "40-59", "[50-60)": "40-59",
        "[60-70)": "60-79", "[70-80)": "60-79",
        "[80-90)": "80-99", "[90-100)": "80-99",
    }
    return age_str.map(mapping).fillna("Other")


def prior_inpatient_band(series: pd.Series) -> pd.Series:
    return np.where(series == 0, "0", np.where(series == 1, "1", "2+"))


def nested_platt_calibrate(raw_scores: np.ndarray, y_bin: np.ndarray, folds: np.ndarray) -> tuple[np.ndarray, dict[str, float]]:
    """Leak-free fold-wise Platt calibration + full-dev parameters for serving."""
    raw_scores = np.asarray(raw_scores, dtype=np.float64)
    cal_oof = np.zeros_like(raw_scores)
    for f in range(5):
        tr = folds != f
        va = folds == f
        lr = LogisticRegression(C=1e4, max_iter=500)
        lr.fit(raw_scores[tr].reshape(-1, 1), y_bin[tr])
        cal_oof[va] = lr.predict_proba(raw_scores[va].reshape(-1, 1))[:, 1]
    full_lr = LogisticRegression(C=1e4, max_iter=500)
    full_lr.fit(raw_scores.reshape(-1, 1), y_bin)
    params = {
        "coef": float(full_lr.coef_[0, 0]),
        "intercept": float(full_lr.intercept_[0]),
        "oof_brier_before": float(brier_score_loss(y_bin, np.clip(raw_scores, 0, 1))),
        "oof_brier_after": float(brier_score_loss(y_bin, np.clip(cal_oof, 0, 1))),
        "oof_ece_before": compute_ece(y_bin, np.clip(raw_scores, 0, 1)),
        "oof_ece_after": compute_ece(y_bin, np.clip(cal_oof, 0, 1)),
    }
    return cal_oof, params


def compute_decision_curve(y_bin: np.ndarray, probs: np.ndarray, thresholds: np.ndarray) -> list[dict[str, float]]:
    """Clinical Net Benefit and Interventions Avoided per 100 patients (Vickers & Elkin, 2006)."""
    n = float(len(y_bin))
    prevalence = float(y_bin.mean())
    rows: list[dict[str, float]] = []
    for pt in thresholds:
        odds = pt / (1.0 - pt)
        pred_pos = probs >= pt
        tp = float((pred_pos & (y_bin == 1)).sum())
        fp = float((pred_pos & (y_bin == 0)).sum())
        nb_model = (tp / n) - (fp / n) * odds
        nb_all = prevalence - (1.0 - prevalence) * odds
        net_avoided_per_100 = ((nb_model - nb_all) / odds) * 100.0 if odds > 0 else 0.0
        flagged_rate = float(pred_pos.mean())
        recall = tp / max(1.0, float(y_bin.sum()))
        precision = tp / max(1.0, tp + fp)
        lift = precision / max(1e-12, prevalence)
        rows.append({
            "threshold": round(float(pt), 4),
            "net_benefit_model": round(nb_model, 6),
            "net_benefit_treat_all": round(nb_all, 6),
            "net_benefit_treat_none": 0.0,
            "net_gain_vs_best_default": round(nb_model - max(0.0, nb_all), 6),
            "interventions_avoided_per_100": round(net_avoided_per_100, 2),
            "flagged_rate": round(flagged_rate, 4),
            "recall": round(recall, 4),
            "precision": round(precision, 4),
            "lift": round(lift, 3),
        })
    return rows


def load_gpu_oofs(oof_root: Path, data: dict[str, Any]) -> dict[str, dict[str, dict[str, np.ndarray]]]:
    loaded: dict[str, dict[str, dict[str, np.ndarray]]] = {"los": {}, "readmission": {}}
    if not oof_root.is_dir():
        return loaded
    for task in ("los", "readmission"):
        n = len(data[task]["y"])
        folds = data[task]["folds"]
        candidates = sorted({p.name.split("_fold")[0][len(task) + 1 :] for p in oof_root.glob(f"{task}_*_fold0") if p.is_dir()})
        for name in candidates:
            paths = [oof_root / f"{task}_{name}_fold{f}/oof.npz" for f in range(5)]
            if not all(p.is_file() for p in paths):
                continue
            assembled: dict[str, np.ndarray] = {}
            covered = np.zeros(n, dtype=int)
            for f, p in enumerate(paths):
                idx = np.flatnonzero(folds == f)
                with np.load(p, allow_pickle=False) as saved:
                    pos = pd.Index(saved["indices"]).get_indexer(idx)
                    if (pos < 0).any():
                        break
                    for k in saved.files:
                        if k == "indices":
                            continue
                        arr = saved[k][pos]
                        if k not in assembled:
                            assembled[k] = np.empty((n, *arr.shape[1:]), dtype=arr.dtype)
                        assembled[k][idx] = arr
                covered[idx] += 1
            if np.all(covered == 1):
                loaded[task][name] = assembled
    return loaded


MONDRIAN_CUTOFFS = (3.3, 4.1)


def _mondrian_stratum_index(preds: np.ndarray, cutoffs: tuple[float, float] = MONDRIAN_CUTOFFS) -> np.ndarray:
    c0, c1 = cutoffs
    return np.where(preds < c0, 0, np.where(preds <= c1, 1, 2))


def compute_conformal_los_residuals(
    y_los: np.ndarray,
    preds: np.ndarray,
    folds: np.ndarray,
    alpha: float = 0.20,
    cutoffs: tuple[float, float] = MONDRIAN_CUTOFFS,
    return_audit: bool = False,
) -> Any:
    """Nested 5-fold Global vs Mondrian (prediction-stratum conditional) 80% conformal LOS residuals."""
    stratum_defs = [
        ("short_lt3_3", None, cutoffs[0]),
        ("standard_3_3_to_4_1", cutoffs[0], cutoffs[1]),
        ("elevated_gt4_1", cutoffs[1], None),
    ]
    s_idx = _mondrian_stratum_index(preds, cutoffs)

    # 1. Global nested conformal baseline
    lo_glob = np.zeros_like(preds)
    hi_glob = np.zeros_like(preds)
    for f in range(5):
        tr = folds != f
        va = folds == f
        res_tr = y_los[tr] - preds[tr]
        ql = float(np.quantile(res_tr, alpha / 2.0))
        qh = float(np.quantile(res_tr, 1.0 - alpha / 2.0))
        lo_glob[va] = np.clip(preds[va] + ql, 1.0, 14.0)
        hi_glob[va] = np.clip(preds[va] + qh, 1.0, 14.0)

    # 2. Mondrian nested conformal conditioned on predicted-LOS stratum
    lo_mond = np.zeros_like(preds)
    hi_mond = np.zeros_like(preds)
    for f in range(5):
        tr = folds != f
        va = folds == f
        res_tr_all = y_los[tr] - preds[tr]
        ql_fallback = float(np.quantile(res_tr_all, alpha / 2.0))
        qh_fallback = float(np.quantile(res_tr_all, 1.0 - alpha / 2.0))
        for g in range(3):
            tr_g = tr & (s_idx == g)
            va_g = va & (s_idx == g)
            if not va_g.any():
                continue
            if int(tr_g.sum()) >= 50:
                res_g = y_los[tr_g] - preds[tr_g]
                ql_g = float(np.quantile(res_g, alpha / 2.0))
                qh_g = float(np.quantile(res_g, 1.0 - alpha / 2.0))
            else:
                ql_g, qh_g = ql_fallback, qh_fallback
            lo_mond[va_g] = np.clip(preds[va_g] + ql_g, 1.0, 14.0)
            hi_mond[va_g] = np.clip(preds[va_g] + qh_g, 1.0, 14.0)

    full_res = y_los - preds
    glob_q10 = round(float(np.quantile(full_res, alpha / 2.0)), 4)
    glob_q90 = round(float(np.quantile(full_res, 1.0 - alpha / 2.0)), 4)

    strata_meta: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []

    for method_name, lo_arr, hi_arr in [
        ("global_conformal_80", lo_glob, hi_glob),
        ("mondrian_conformal_80", lo_mond, hi_mond),
    ]:
        cov_all = (y_los >= lo_arr) & (y_los <= hi_arr)
        audit_rows.append({
            "method": method_name,
            "slice_type": "overall",
            "slice": "ALL",
            "n": int(len(y_los)),
            "empirical_coverage": round(float(cov_all.mean()), 4),
            "mean_width_days": round(float((hi_arr - lo_arr).mean()), 4),
        })
        for g, (sname, _, _) in enumerate(stratum_defs):
            m = s_idx == g
            if m.any():
                audit_rows.append({
                    "method": method_name,
                    "slice_type": "pred_stratum",
                    "slice": sname,
                    "n": int(m.sum()),
                    "empirical_coverage": round(float(cov_all[m].mean()), 4),
                    "mean_width_days": round(float((hi_arr[m] - lo_arr[m]).mean()), 4),
                })
        for grp_lbl, g_lo, g_hi in [("1-3", 1, 3), ("4-7", 4, 7), ("8-14", 8, 14)]:
            m = (y_los >= g_lo) & (y_los <= g_hi)
            audit_rows.append({
                "method": method_name,
                "slice_type": "actual_los",
                "slice": grp_lbl,
                "n": int(m.sum()),
                "empirical_coverage": round(float(cov_all[m].mean()), 4),
                "mean_width_days": round(float((hi_arr[m] - lo_arr[m]).mean()), 4),
            })

    cov_mond = (y_los >= lo_mond) & (y_los <= hi_mond)
    for g, (sname, min_p, max_p) in enumerate(stratum_defs):
        m = s_idx == g
        if int(m.sum()) >= 50:
            res_g = y_los[m] - preds[m]
            q10_g = round(float(np.quantile(res_g, alpha / 2.0)), 4)
            q90_g = round(float(np.quantile(res_g, 1.0 - alpha / 2.0)), 4)
            oof_cov_g = round(float(cov_mond[m].mean()), 4)
            oof_w_g = round(float((hi_mond[m] - lo_mond[m]).mean()), 4)
        else:
            q10_g, q90_g = glob_q10, glob_q90
            oof_cov_g = round(float(cov_mond.mean()), 4)
            oof_w_g = round(float((hi_mond - lo_mond).mean()), 4)
        strata_meta.append({
            "name": sname,
            "min_pred": min_p,
            "max_pred": max_p,
            "n_oof": int(m.sum()),
            "residual_q10": q10_g,
            "residual_q90": q90_g,
            "oof_empirical_coverage": oof_cov_g,
            "oof_mean_width_days": oof_w_g,
        })

    pack_entry = {
        "method": "mondrian_pred_strata_80",
        "alpha": alpha,
        "target_coverage": 1.0 - alpha,
        "cutoffs": list(cutoffs),
        "residual_q10": glob_q10,
        "residual_q90": glob_q90,
        "oof_empirical_coverage": round(float(cov_mond.mean()), 4),
        "oof_mean_width_days": round(float((hi_mond - lo_mond).mean()), 4),
        "global_oof_empirical_coverage": round(float(((y_los >= lo_glob) & (y_los <= hi_glob)).mean()), 4),
        "global_oof_mean_width_days": round(float((hi_glob - lo_glob).mean()), 4),
        "strata": strata_meta,
    }
    return (pack_entry, audit_rows) if return_audit else pack_entry


def compute_mondrian_cqr_rows(
    model_name: str,
    y_los: np.ndarray,
    oof: dict[str, np.ndarray],
    folds: np.ndarray,
    alpha: float = 0.20,
    cutoffs: tuple[float, float] = MONDRIAN_CUTOFFS,
) -> list[dict[str, Any]]:
    """Compare Global CQR vs Mondrian CQR (conditioned on predicted q50 strata) for quantile LOS models."""
    q10 = np.asarray(oof["q10"], dtype=np.float64)
    q50 = np.asarray(oof["q50"], dtype=np.float64)
    q90 = np.asarray(oof["q90"], dtype=np.float64)
    s_idx = _mondrian_stratum_index(q50, cutoffs)
    stratum_names = ["short_lt3_3", "standard_3_3_to_4_1", "elevated_gt4_1"]

    lo_glob, hi_glob = np.zeros_like(q10), np.zeros_like(q90)
    lo_mond, hi_mond = np.zeros_like(q10), np.zeros_like(q90)

    for f in range(5):
        tr = folds != f
        va = folds == f
        scores_tr = np.maximum(q10[tr] - y_los[tr], y_los[tr] - q90[tr])
        n_tr = len(scores_tr)
        lvl = min(1.0, np.ceil((1.0 - alpha) * (n_tr + 1)) / n_tr)
        qhat_glob = float(np.quantile(scores_tr, lvl, method="higher"))
        lo_glob[va] = np.clip(q10[va] - qhat_glob, 1.0, 14.0)
        hi_glob[va] = np.clip(q90[va] + qhat_glob, 1.0, 14.0)

        for g in range(3):
            tr_g = tr & (s_idx == g)
            va_g = va & (s_idx == g)
            if not va_g.any():
                continue
            if int(tr_g.sum()) >= 50:
                sc_g = np.maximum(q10[tr_g] - y_los[tr_g], y_los[tr_g] - q90[tr_g])
                ng = len(sc_g)
                lv_g = min(1.0, np.ceil((1.0 - alpha) * (ng + 1)) / ng)
                qhat_g = float(np.quantile(sc_g, lv_g, method="higher"))
            else:
                qhat_g = qhat_glob
            lo_mond[va_g] = np.clip(q10[va_g] - qhat_g, 1.0, 14.0)
            hi_mond[va_g] = np.clip(q90[va_g] + qhat_g, 1.0, 14.0)

    rows: list[dict[str, Any]] = []
    for method_name, lo_arr, hi_arr in [
        ("global_cqr_80", lo_glob, hi_glob),
        ("mondrian_cqr_80", lo_mond, hi_mond),
    ]:
        cov = (y_los >= lo_arr) & (y_los <= hi_arr)
        rows.append({
            "model": model_name,
            "method": method_name,
            "slice_type": "overall",
            "slice": "ALL",
            "n": int(len(y_los)),
            "empirical_coverage": round(float(cov.mean()), 4),
            "mean_width_days": round(float((hi_arr - lo_arr).mean()), 4),
        })
        for g, sname in enumerate(stratum_names):
            m = s_idx == g
            if m.any():
                rows.append({
                    "model": model_name,
                    "method": method_name,
                    "slice_type": "pred_stratum",
                    "slice": sname,
                    "n": int(m.sum()),
                    "empirical_coverage": round(float(cov[m].mean()), 4),
                    "mean_width_days": round(float((hi_arr[m] - lo_arr[m]).mean()), 4),
                })
        for grp_lbl, g_lo, g_hi in [("1-3", 1, 3), ("4-7", 4, 7), ("8-14", 8, 14)]:
            m = (y_los >= g_lo) & (y_los <= g_hi)
            rows.append({
                "model": model_name,
                "method": method_name,
                "slice_type": "actual_los",
                "slice": grp_lbl,
                "n": int(m.sum()),
                "empirical_coverage": round(float(cov[m].mean()), 4),
                "mean_width_days": round(float((hi_arr[m] - lo_arr[m]).mean()), 4),
            })
    return rows


def run_equity_and_dca(root: Path, oof_dir: Path, out_dir: Path, base_run: str = "fd45891cfdd2", deployed_exp: str = "452996191a04") -> dict[str, Any]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out_dir.mkdir(parents=True, exist_ok=True)
    data = load_frozen_development(root, base_run)
    oofs = load_reference_oof(root, base_run, deployed_exp, data)
    gpu_oofs = load_gpu_oofs(oof_dir, data)
    for task in ("los", "readmission"):
        oofs[task].update(gpu_oofs[task])

    # Load or reconstruct HGB LOS extension OOF (489de08c27f3: hgb_absolute_15) strictly on frozen dev folds
    hgb_paths = [root / f"artifacts/los_extensions/489de08c27f3/hgb_absolute_15_{f}.npz" for f in range(5)]
    n_los = len(data["los"]["y"])
    folds_los = data["los"]["folds"]
    hgb_pred = np.empty(n_los, dtype=np.float64)
    if all(p.is_file() for p in hgb_paths):
        for f, p in enumerate(hgb_paths):
            idx = np.flatnonzero(folds_los == f)
            with np.load(p, allow_pickle=False) as saved:
                pos = pd.Index(saved["indices"]).get_indexer(idx)
                hgb_pred[idx] = saved["prediction"][pos]
    else:
        from sklearn.ensemble import HistGradientBoostingRegressor
        from sklearn.pipeline import Pipeline
        from patient_risk.models import preprocessing

        X_los = data["los"]["X"]
        y_los_arr = data["los"]["y"]
        for f in range(5):
            tr_idx = np.flatnonzero(folds_los != f)
            va_idx = np.flatnonzero(folds_los == f)
            pipe = Pipeline([
                ("preprocess", preprocessing(X_los)),
                ("model", HistGradientBoostingRegressor(
                    loss="absolute_error",
                    early_stopping=False,
                    random_state=42,
                    max_leaf_nodes=15,
                    max_iter=150,
                    learning_rate=0.05,
                    min_samples_leaf=100,
                    l2_regularization=10.0,
                )),
            ])
            pipe.fit(X_los.iloc[tr_idx], y_los_arr[tr_idx])
            hgb_pred[va_idx] = np.clip(pipe.predict(X_los.iloc[va_idx]), 1.0, 14.0)
    oofs["los"]["hgb_extension_489de08c27f3"] = {"prediction": hgb_pred}

    # Build nested ensemble OOF if CatBoost GPU + TabICL exist
    frame_clf = data["readmission"]["frame"]
    y_clf = data["readmission"]["y"]
    y_early = (y_clf == "<30").astype(int)
    folds_clf = data["readmission"]["folds"]

    if "catboost_gpu_d7_1200" in oofs["readmission"] and "tabicl_full_e8" in oofs["readmission"]:
        cb_p = oofs["readmission"]["catboost_gpu_d7_1200"]["probabilities"]
        icl_raw = oofs["readmission"]["tabicl_full_e8"]["probabilities"]
        # Prior-align TabICL strictly inside each fold then 40/60 blend
        icl_adj = np.zeros_like(icl_raw)
        for f in range(5):
            tr = folds_clf != f
            va = folds_clf == f
            priors = np.array([(y_clf[tr] == lbl).mean() for lbl in LABELS], dtype=np.float64)
            best_pw, best_f1 = 0.0, -1.0
            for pw in np.linspace(0.0, 1.2, 25):
                sc = icl_raw[tr] * (priors ** (-pw))
                f1v = f1_score(y_clf[tr], np.asarray(LABELS)[sc.argmax(axis=1)], labels=LABELS, average="macro")
                if f1v > best_f1:
                    best_f1, best_pw = f1v, float(pw)
            sc_va = icl_raw[va] * (priors ** (-best_pw))
            sc_va /= sc_va.sum(axis=1, keepdims=True)
            icl_adj[va] = sc_va
        ens_p = 0.4 * cb_p + 0.6 * icl_adj
        oofs["readmission"]["nested_ensemble_cb_tabicl"] = {
            "prediction": np.asarray(LABELS)[ens_p.argmax(axis=1)].astype(str),
            "early": ens_p[:, 0],
            "probabilities": ens_p,
        }

    # 1. Nested Platt calibration + DCA across models
    thresholds = np.round(np.arange(0.05, 0.405, 0.01), 4)
    dca_rows: list[dict[str, Any]] = []
    cal_oofs: dict[str, np.ndarray] = {}
    serving_pack: dict[str, Any] = {
        "scope": "Development 5-fold frozen patient OOF (fd45891cfdd2); zero held-out test tuning",
        "readmission_calibration": {},
        "los_conformal_80": {},
    }

    target_models = [
        m for m in [
            "rf_balanced_base",
            "catboost_cpu_deployed",
            "catboost_gpu_d7_1200",
            "tabicl_full_e8",
            "tabicl_topics_e8",
            "nested_ensemble_cb_tabicl",
        ]
        if m in oofs["readmission"]
    ]

    for m in target_models:
        raw_p = oofs["readmission"][m]["early"]
        cal_p, platt_params = nested_platt_calibrate(raw_p, y_early, folds_clf)
        cal_oofs[m] = cal_p
        curve = compute_decision_curve(y_early, cal_p, thresholds)
        for row in curve:
            dca_rows.append({"model": m, **row})

        # Compute exact percentile cutoffs for Top 5% / 10% / 20% risk tiers
        tier_cutoffs = {
            "top_5pct_prob": round(float(np.quantile(cal_p, 0.95)), 4),
            "top_10pct_prob": round(float(np.quantile(cal_p, 0.90)), 4),
            "top_20pct_prob": round(float(np.quantile(cal_p, 0.80)), 4),
        }
        # Sparse operating curve for Web UI slider (0.05 to 0.40 step 0.01)
        serving_pack["readmission_calibration"][m] = {
            "platt": platt_params,
            "tier_cutoffs": tier_cutoffs,
            "operating_curve": [
                {k: r[k] for k in ("threshold", "recall", "precision", "flagged_rate", "lift", "net_benefit_model", "interventions_avoided_per_100")}
                for r in curve
            ],
        }

    dca_df = pd.DataFrame(dca_rows)
    dca_df.to_csv(out_dir / "decision_curve_analysis.csv", index=False)

    # 2. Subgroup Fairness & Calibration Equity Audit
    subgroups = {
        "age_band": age_band(frame_clf["age"]),
        "gender": frame_clf["gender"].fillna("Unknown"),
        "race": frame_clf["race"].fillna("Missing"),
        "prior_inpatient": pd.Series(prior_inpatient_band(frame_clf["number_inpatient"]), index=frame_clf.index),
    }
    fairness_rows: list[dict[str, Any]] = []
    for feat_name, grp_series in subgroups.items():
        for grp_val in sorted(grp_series.unique()):
            mask = (grp_series == grp_val).to_numpy()
            n_enc = int(mask.sum())
            if n_enc < 50:
                continue
            y_sub = y_clf[mask]
            ye_sub = y_early[mask]
            prev = float(ye_sub.mean())
            for m in target_models:
                preds = oofs["readmission"][m]["prediction"][mask]
                cal_p = cal_oofs[m][mask]
                tp = float(((preds == "<30") & (y_sub == "<30")).sum())
                rec = tp / max(1.0, float(ye_sub.sum()))
                prec = tp / max(1.0, float((preds == "<30").sum()))
                mf1 = float(f1_score(y_sub, preds, labels=LABELS, average="macro"))
                ap = float(average_precision_score(ye_sub, cal_p)) if ye_sub.sum() > 0 else float("nan")
                brier = float(brier_score_loss(ye_sub, np.clip(cal_p, 0, 1)))
                ece = compute_ece(ye_sub, np.clip(cal_p, 0, 1))
                fairness_rows.append({
                    "subgroup_feature": feat_name,
                    "subgroup": str(grp_val),
                    "encounters": n_enc,
                    "patients": int(frame_clf.loc[mask, "patient_nbr"].nunique()),
                    "early_prevalence": round(prev, 4),
                    "model": m,
                    "macro_f1": round(mf1, 4),
                    "early_ap": round(ap, 4),
                    "early_recall": round(rec, 4),
                    "early_precision": round(prec, 4),
                    "calibrated_brier": round(brier, 4),
                    "calibrated_ece": round(ece, 4),
                })

    fair_df = pd.DataFrame(fairness_rows)
    fair_df.to_csv(out_dir / "subgroup_fairness_calibration.csv", index=False)

    # 3. Global & Mondrian Conformal 80% LOS residual bounds for serving & quantile models
    y_los = data["los"]["y"]
    folds_los = data["los"]["folds"]
    mondrian_rows: list[dict[str, Any]] = []
    for m_los in ["dummy_median", "hgb_extension_489de08c27f3", "catboost_cpu_deployed", "lgbm_full"]:
        if m_los in oofs["los"]:
            pack_entry, audit_rows = compute_conformal_los_residuals(
                y_los, oofs["los"][m_los]["prediction"], folds_los, alpha=0.20, return_audit=True
            )
            serving_pack["los_conformal_80"][m_los] = pack_entry
            for r in audit_rows:
                mondrian_rows.append({"model": m_los, **r})
    for m_q in ["catboost_gpu_multiq", "tabicl_full_e8"]:
        if m_q in oofs["los"] and {"q10", "q50", "q90"}.issubset(oofs["los"][m_q].keys()):
            mondrian_rows.extend(compute_mondrian_cqr_rows(m_q, y_los, oofs["los"][m_q], folds_los, alpha=0.20))
    if mondrian_rows:
        pd.DataFrame(mondrian_rows).to_csv(out_dir / "los_mondrian_conformal.csv", index=False)
    write_json(out_dir / "serving_calibration_pack.json", serving_pack)

    # 4. Plot Decision Curve Analysis
    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    first_m = target_models[0]
    base_curve = dca_df[dca_df.model == first_m]
    ax.plot(base_curve["threshold"], base_curve["net_benefit_treat_all"], "k--", lw=1.2, label="Treat All (intervene everyone)")
    ax.axhline(0.0, color="gray", linestyle=":", lw=1.2, label="Treat None (0.0)")
    for m in target_models:
        sub = dca_df[dca_df.model == m]
        ax.plot(sub["threshold"], sub["net_benefit_model"], lw=1.8, label=m)
    ax.set_xlim(0.05, 0.35)
    ax.set_ylim(-0.01, max(0.08, float(dca_df["net_benefit_model"].max()) + 0.01))
    ax.set_xlabel("Intervention Risk Threshold ($p_t$)")
    ax.set_ylabel("Clinical Net Benefit")
    ax.set_title("Decision Curve Analysis — <30 Readmission (5-Fold Nested Calibrated OOF)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "decision_curve.png", dpi=150)
    plt.close(fig)

    # 5. Plot Subgroup Calibration ECE & AP Comparison (Age + Prior Inpatient)
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.5))
    plot_models = [m for m in ["rf_balanced_base", "catboost_cpu_deployed", "catboost_gpu_d7_1200", "nested_ensemble_cb_tabicl"] if m in target_models]
    for ax, feat, title in [
        (axes[0], "age_band", "Average Precision (<30) by Age Band"),
        (axes[1], "prior_inpatient", "Average Precision (<30) by Prior Inpatient Visits"),
    ]:
        sub = fair_df[(fair_df.subgroup_feature == feat) & (fair_df.model.isin(plot_models))]
        piv = sub.pivot(index="subgroup", columns="model", values="early_ap")
        piv.plot(kind="bar", ax=ax, width=0.75)
        ax.set_title(title)
        ax.set_ylabel("Average Precision (<30)")
        ax.set_xlabel("")
        ax.tick_params(axis="x", rotation=0)
        ax.legend(fontsize=7.5)
        ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "subgroup_fairness.png", dpi=150)
    plt.close(fig)

    print(f"Wrote subgroup_fairness_calibration.csv ({len(fair_df)} rows), decision_curve_analysis.csv ({len(dca_df)} rows), and serving_calibration_pack.json", flush=True)
    return {"fairness_rows": len(fair_df), "dca_rows": len(dca_df), "models": target_models}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--oof-dir", type=Path, default=ROOT / "artifacts/colab_ultra/oof")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "reports/extensions/colab_ultra")
    args = parser.parse_args()
    run_equity_and_dca(args.root, args.oof_dir, args.output_dir)


if __name__ == "__main__":
    main()

