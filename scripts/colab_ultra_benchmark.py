"""Resumable Google Colab Ultra (A100/H100 GPU) Full 5-Fold Benchmark Suite.

Strictly preserves frozen fd45891cfdd2 patient splits and development-only scope
(original held-out test is never touched for model selection or calibration).

Stages:
  1. models      : Full 5-fold GPU models (TabICLv2 full context, TabPFN v2 10k,
                   CatBoost GPU MultiQuantile LOS & Balanced Readmission, LightGBM)
  2. calibration : Strictly nested fold-wise Platt/Isotonic calibration, Brier/ECE,
                   Recall@Top-K%, and multi-model blending/stacking (zero leakage)
  3. conformal   : Nested fold-wise Conformalized Quantile Regression (80% PI) for LOS
  4. spec_extras : 5-fold in-fold Gower K-Medoids cluster_id ablation (Spec 5.4),
                   FP-Growth vs Apriori parity + Jaccard + diag->drug rules (Spec 4/5.2),
                   CatBoost TreeSHAP global top-20 & TP/FP/FN patient case studies
  5. report      : Generate Vietnamese SUMMARY_REPORT.md + figures + downloadable ZIP
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import inspect
import json
import os
import sys
import time
import zipfile
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# Allow importing patient_risk from bundled src/
SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_ROOT = SCRIPT_DIR.parent
if str(DEFAULT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(DEFAULT_ROOT / "src"))

from patient_risk.association import RULE_COLUMNS, item_counts, score_rule, transactions
from patient_risk.clustering import Gower, assign, kmedoids
from patient_risk.data import (
    ADMISSION,
    COUNTS,
    DRUGS,
    EXPECTED_CSV_SHA256,
    LABELS,
    admission_features,
    assert_disjoint,
    diagnosis_group,
    discharge_features,
    load_data,
    readmission_mask,
)
from patient_risk.evaluation import class_metrics, los_groups, regression_metrics
from patient_risk.experiments.gpu_profiles import (
    GPUProfile,
    apply_pytorch_runtime,
    catboost_gpu_kwargs,
    detect_hardware,
    resolve_gpu_profile,
    tabicl_kwargs,
    tabpfn_kwargs,
)
from patient_risk.io import digest, read_json, write_json
from patient_risk.models import preprocessing
from patient_risk.reporting import markdown_table

FROZEN_CHECKSUMS = {
    "data/raw/diabetic_data.csv": EXPECTED_CSV_SHA256,
    "reports/runs/fd45891cfdd2/patient_split.csv": "cd8529a8db8195f9ec3dcb62f654d5f5971d011add232ea06bbc97f193566fb0",
    "reports/runs/fd45891cfdd2/classification/fold_assignment.csv": "338ffd179cbee2db8cdabdf07b0aba464331c2d20d553e0327abae1a8ea50d57",
    "reports/runs/fd45891cfdd2/regression/fold_assignment.csv": "0fa88d21ede202370fa3b4c248e81ff7aca66a89c42929a1d865b87e0ae1c772",
}


# ---------------------------------------------------------------------------
# Provenance & Data Loading (Cross-platform safe, strict SHA-256 verification)
# ---------------------------------------------------------------------------
def verify_frozen_provenance(root: Path, base_run: str = "fd45891cfdd2") -> dict[str, str]:
    verified = {}
    for rel, expected in FROZEN_CHECKSUMS.items():
        actual_rel = rel.replace("fd45891cfdd2", base_run)
        path = root / actual_rel
        if not path.is_file():
            raise FileNotFoundError(f"Missing frozen file: {path}")
        got = digest(path)
        if base_run == "fd45891cfdd2" and got != expected:
            raise ValueError(f"Checksum mismatch for {actual_rel}: expected {expected}, got {got}")
        verified[actual_rel] = got
    return verified


def load_frozen_development(root: Path, base_run: str = "fd45891cfdd2") -> dict[str, Any]:
    """Load exact frozen development cohorts and 5-fold patient assignments."""
    verify_frozen_provenance(root, base_run)
    base = root / "reports/runs" / base_run
    raw_df = load_data(root / "data/raw/diabetic_data.csv")
    split_df = pd.read_csv(base / "patient_split.csv")
    dev_ids = split_df.loc[split_df.split == "development", "patient_nbr"]
    test_ids = split_df.loc[split_df.split == "test", "patient_nbr"]
    assert_disjoint(dev_ids, test_ids)

    dev_los = raw_df[raw_df.patient_nbr.isin(dev_ids)].reset_index(drop=True)
    los_folds_df = pd.read_csv(base / "regression/fold_assignment.csv")
    if not np.array_equal(dev_los.encounter_id, los_folds_df.encounter_id):
        raise ValueError("LOS development order differs from frozen regression folds")
    los_folds = los_folds_df.fold.to_numpy(dtype=int)
    for f in range(5):
        assert_disjoint(dev_los.loc[los_folds != f, "patient_nbr"], dev_los.loc[los_folds == f, "patient_nbr"])

    dev_clf = dev_los.loc[readmission_mask(dev_los)].reset_index(drop=True)
    clf_folds_df = pd.read_csv(base / "classification/fold_assignment.csv")
    if not np.array_equal(dev_clf.encounter_id, clf_folds_df.encounter_id):
        raise ValueError("Readmission development order differs from frozen classification folds")
    clf_folds = clf_folds_df.fold.to_numpy(dtype=int)
    for f in range(5):
        assert_disjoint(dev_clf.loc[clf_folds != f, "patient_nbr"], dev_clf.loc[clf_folds == f, "patient_nbr"])

    X_los = admission_features(dev_los)
    if list(X_los) != ADMISSION:
        raise ValueError("LOS feature allowlist mismatch")
    X_clf = discharge_features(dev_clf)

    return {
        "los": {
            "frame": dev_los,
            "X": _numeric_frame(X_los),
            "y": dev_los.time_in_hospital.to_numpy(dtype=float),
            "folds": los_folds,
        },
        "readmission": {
            "frame": dev_clf,
            "X": _numeric_frame(X_clf),
            "y": dev_clf.readmitted.to_numpy(dtype=str),
            "folds": clf_folds,
        },
    }


def _numeric_frame(features: pd.DataFrame) -> pd.DataFrame:
    result = features.copy()
    for col in result:
        if col == "age" or col in COUNTS:
            result[col] = pd.to_numeric(result[col], errors="raise").astype(float)
        else:
            result[col] = result[col].astype(object).where(result[col].notna(), np.nan)
    return result


def patient_subset(frame: pd.DataFrame, indices: np.ndarray, limit: int | None, seed: int) -> np.ndarray:
    indices = np.asarray(indices, dtype=int)
    if limit is None or len(indices) <= limit:
        return indices.copy()
    patients = frame.iloc[indices].patient_nbr.to_numpy()
    ordered = np.random.default_rng(seed).permutation(np.unique(patients))
    groups: dict[int, list[int]] = {}
    for idx, pat in zip(indices, patients):
        groups.setdefault(int(pat), []).append(int(idx))
    selected: list[int] = []
    for pat in ordered:
        selected.extend(groups[int(pat)])
        if len(selected) >= limit:
            break
    return np.sort(np.asarray(selected[:limit], dtype=int))


def checkpoint_read(path: Path, indices: np.ndarray) -> dict[str, np.ndarray] | None:
    meta = path.with_suffix(".json")
    if not path.is_file() or not meta.is_file():
        return None
    proof = read_json(meta)
    if digest(path) != proof["sha256"]:
        raise ValueError(f"Corrupted checkpoint checksum: {path}")
    with np.load(path, allow_pickle=False) as saved:
        if not np.array_equal(saved["indices"], indices):
            raise ValueError(f"Checkpoint indices mismatch: {path}")
        return {k: saved[k] for k in saved.files if k != "indices"}


def checkpoint_write(path: Path, indices: np.ndarray, payload: dict[str, np.ndarray]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, indices=indices, **payload)
    tmp.replace(path)
    write_json(path.with_suffix(".json"), {"sha256": digest(path), "rows": int(len(indices))})


def load_reference_oof(root: Path, base_run: str, deployed_exp: str, data: dict[str, Any]) -> dict[str, dict[str, dict[str, np.ndarray]]]:
    """Assemble full 5-fold OOF arrays for deployed CatBoost CPU & baseline RF/Dummy."""
    refs: dict[str, dict[str, dict[str, np.ndarray]]] = {"los": {}, "readmission": {}}
    sources = {
        "los": {
            "dummy_median": lambda f: root / f"reports/runs/{base_run}/regression/cv_dummy_{f}.npz",
            "catboost_cpu_deployed": lambda f: root / f"artifacts/pretrained/{deployed_exp}/los_catboost_depth5_fold{f}/oof.npz",
        },
        "readmission": {
            "dummy_prior": lambda f: root / f"reports/runs/{base_run}/classification/cv_dummy_{f}.npz",
            "rf_balanced_base": lambda f: root / f"reports/runs/{base_run}/classification/cv_random_forest_balanced_{f}.npz",
            "catboost_cpu_deployed": lambda f: root / f"artifacts/pretrained/{deployed_exp}/readmission_catboost_depth7_fold{f}/oof.npz",
        },
    }
    for task, task_sources in sources.items():
        n = len(data[task]["y"])
        folds = data[task]["folds"]
        for model_name, path_fn in task_sources.items():
            if not all(path_fn(f).is_file() for f in range(5)):
                continue
            assembled: dict[str, np.ndarray] = {}
            covered = np.zeros(n, dtype=int)
            for f in range(5):
                idx = np.flatnonzero(folds == f)
                with np.load(path_fn(f), allow_pickle=False) as saved:
                    orig = saved["indices"]
                    pos = pd.Index(orig).get_indexer(idx)
                    if (pos < 0).any():
                        raise ValueError(f"Reference {model_name} fold {f} incomplete")
                    for key in saved.files:
                        if key == "indices":
                            continue
                        arr = saved[key][pos]
                        if key not in assembled:
                            assembled[key] = np.empty((n, *arr.shape[1:]), dtype=arr.dtype)
                        assembled[key][idx] = arr
                covered[idx] += 1
            if not np.all(covered == 1):
                raise ValueError(f"Reference {model_name} coverage invalid")
            refs[task][model_name] = assembled
    return refs


# ---------------------------------------------------------------------------
# Stage 1: Full 5-Fold GPU Models (TabICLv2, TabPFN v2, CatBoost GPU, LightGBM)
# ---------------------------------------------------------------------------
def download_verified_checkpoints(root: Path, cache_dir: Path, families: list[str] | None = None) -> dict[str, Path]:
    from huggingface_hub import hf_hub_download

    cfg = read_json(root / "configs/pretrained_checkpoints.json")
    resolved: dict[str, Path] = {}
    for family, spec in cfg.items():
        if families and family not in families:
            continue
        dest_dir = cache_dir / family
        dest_dir.mkdir(parents=True, exist_ok=True)
        for info in spec["files"]:
            dest = dest_dir / info["name"]
            if not dest.is_file() or digest(dest) != info["sha256"]:
                print(f"[HF] Downloading {spec['repo']}/{info['name']} ...", flush=True)
                downloaded = Path(
                    hf_hub_download(
                        repo_id=spec["repo"],
                        filename=info["name"],
                        revision=spec["revision"],
                        local_dir=str(dest_dir),
                    )
                )
                if downloaded.resolve() != dest.resolve() and downloaded.is_file():
                    dest.write_bytes(downloaded.read_bytes())
            got = digest(dest)
            if got != info["sha256"]:
                raise ValueError(f"Checkpoint SHA-256 mismatch for {dest}: {got} != {info['sha256']}")
            resolved[f"{family}:{info['name']}"] = dest
    return resolved


def _filter_supported_kwargs(cls: type, kwargs: dict[str, Any]) -> dict[str, Any]:
    sig = inspect.signature(cls.__init__)
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()):
        return kwargs
    return {k: v for k, v in kwargs.items() if k in sig.parameters}


def _detect_cuda() -> tuple[bool, str]:
    try:
        import torch

        if torch.cuda.is_available():
            return True, torch.cuda.get_device_name(0)
    except Exception:
        pass
    return False, "cpu"


def run_gpu_models(
    root: Path,
    out_dir: Path,
    data: dict[str, Any],
    models_to_run: list[str],
    tasks_to_run: list[str] | None = None,
    seed: int = 42,
    smoke: bool = False,
) -> dict[str, dict[str, dict[str, np.ndarray]]]:
    hw = detect_hardware()
    profile = resolve_gpu_profile(hw)
    if smoke and profile.spec.device == "cuda":
        from patient_risk.experiments.gpu_profiles import HardwareSpec
        profile = resolve_gpu_profile(HardwareSpec("cpu", "CPU-smoke", 0, 0, 0.0, 0.0, 0, False, hw.os_name, hw.cpu_threads))
    rt_info = apply_pytorch_runtime(profile)
    device = profile.spec.device
    write_json(out_dir / "gpu_profile_used.json", {"profile": profile.to_dict(), "runtime_applied": rt_info})
    print(
        f"[Stage 1] Profile={profile.profile_id} | Device={device} ({profile.spec.name}, "
        f"cc={profile.spec.compute_major}.{profile.spec.compute_minor}, usable_vram={profile.usable_vram_gb}GB, "
        f"amp={profile.amp_dtype}, tf32={profile.allow_tf32}), models={models_to_run}, smoke={smoke}",
        flush=True,
    )

    ckpt_dir = out_dir / "checkpoints_hf"
    need_families = []
    if any(m.startswith("tabicl") for m in models_to_run):
        need_families.append("tabicl")
    if any(m.startswith("tabpfn") for m in models_to_run):
        need_families.extend(["tabpfn_v2_classifier", "tabpfn_v2_regressor"])
    ckpts = download_verified_checkpoints(root, ckpt_dir, need_families) if need_families and not smoke else {}

    oof_store: dict[str, dict[str, dict[str, np.ndarray]]] = {"los": {}, "readmission": {}}
    cv_rows: list[dict[str, Any]] = []
    folds_to_run = [0, 1] if smoke else [0, 1, 2, 3, 4]
    val_cap = 256 if smoke else None
    train_cap_smoke = 512 if smoke else None

    for task in (tasks_to_run or ["los", "readmission"]):
        frame = data[task]["frame"]
        X = data[task]["X"]
        y = data[task]["y"]
        fold_ids = data[task]["folds"]

        for model_name in models_to_run:
            if model_name == "catboost_gpu_multiq" and task != "los":
                continue
            if model_name in {"catboost_gpu_d7_1200", "tabicl_topics_e8"} and task != "readmission":
                continue

            model_oof_parts: dict[str, np.ndarray] = {}
            covered = np.zeros(len(y), dtype=int)

            for fold in folds_to_run:
                train_idx = np.flatnonzero(fold_ids != fold)
                val_idx = np.flatnonzero(fold_ids == fold)
                if val_cap is not None:
                    val_idx = patient_subset(frame, val_idx, val_cap, seed + fold)
                if train_cap_smoke is not None:
                    train_idx = patient_subset(frame, train_idx, train_cap_smoke, seed + fold + 50)
                assert_disjoint(frame.iloc[train_idx].patient_nbr, frame.iloc[val_idx].patient_nbr)

                fold_dir = out_dir / "oof" / f"{task}_{model_name}_fold{fold}"
                oof_path = fold_dir / "oof.npz"
                res_path = fold_dir / "result.json"

                cached = checkpoint_read(oof_path, val_idx)
                if cached is not None and res_path.is_file():
                    row = read_json(res_path)
                    pred = cached
                    print(f"  [RESUME] {task}/{model_name} fold {fold} loaded from checkpoint", flush=True)
                else:
                    t0 = time.monotonic()
                    print(f"  [RUN] {task}/{model_name} fold {fold} (train={len(train_idx)}, val={len(val_idx)})", flush=True)
                    try:
                        pred, n_context = _fit_predict_fold(
                            task=task,
                            model_name=model_name,
                            frame=frame,
                            X=X,
                            y=y,
                            train_idx=train_idx,
                            val_idx=val_idx,
                            fold=fold,
                            seed=seed,
                            profile=profile,
                            ckpts=ckpts,
                            fold_dir=fold_dir,
                        )
                    except Exception as model_err:
                        print(f"  [ERROR] {task}/{model_name} fold {fold} failed: {type(model_err).__name__}: {model_err}", flush=True)
                        break
                    elapsed = time.monotonic() - t0
                    checkpoint_write(oof_path, val_idx, pred)
                    metrics = (
                        regression_metrics(y[val_idx], pred["prediction"])
                        if task == "los"
                        else class_metrics(y[val_idx], pred["prediction"], pred["early"])
                    )
                    row = {
                        "task": task,
                        "model": model_name,
                        "fold": fold,
                        "n_train": int(len(train_idx)),
                        "n_context": int(n_context),
                        "n_validation": int(len(val_idx)),
                        "device": device,
                        "seconds": round(elapsed, 2),
                        **metrics,
                    }
                    write_json(res_path, row)
                    print(f"  [DONE] {task}/{model_name} fold {fold} in {elapsed:.1f}s -> {metrics}", flush=True)

                cv_rows.append(row)
                for key, arr in pred.items():
                    if key not in model_oof_parts:
                        model_oof_parts[key] = np.empty((len(y), *arr.shape[1:]), dtype=arr.dtype)
                    model_oof_parts[key][val_idx] = arr
                covered[val_idx] += 1

            if np.all(covered == 1):
                oof_store[task][model_name] = model_oof_parts

            # Persist rolling cv_results after each model completes
            if cv_rows:
                pd.DataFrame(cv_rows).to_csv(out_dir / "cv_results_gpu.csv", index=False)

    return oof_store


def _fit_predict_fold(
    task: str,
    model_name: str,
    frame: pd.DataFrame,
    X: pd.DataFrame,
    y: np.ndarray,
    train_idx: np.ndarray,
    val_idx: np.ndarray,
    fold: int,
    seed: int,
    profile: GPUProfile,
    ckpts: dict[str, Path],
    fold_dir: Path,
) -> tuple[dict[str, np.ndarray], int]:
    from sklearn.pipeline import Pipeline
    device = profile.spec.device

    if model_name == "lgbm_full":
        import lightgbm as lgb

        if task == "los":
            est = lgb.LGBMRegressor(
                objective="regression_l1",
                n_estimators=1000,
                learning_rate=0.03,
                num_leaves=31,
                min_child_samples=50,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=seed + fold,
                n_jobs=-1,
                verbose=-1,
            )
            pipe = Pipeline([("preprocess", preprocessing(X)), ("model", est)])
            pipe.fit(X.iloc[train_idx], y[train_idx])
            pred_val = np.clip(pipe.predict(X.iloc[val_idx]), 1.0, 14.0)
            return {"prediction": pred_val.astype(np.float64)}, len(train_idx)

        est = lgb.LGBMClassifier(
            objective="multiclass",
            num_class=3,
            class_weight="balanced",
            n_estimators=1000,
            learning_rate=0.03,
            num_leaves=31,
            min_child_samples=50,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=seed + fold,
            n_jobs=-1,
            verbose=-1,
        )
        pipe = Pipeline([("preprocess", preprocessing(X)), ("model", est)])
        pipe.fit(X.iloc[train_idx], y[train_idx])
        return _format_clf_probs(pipe.predict_proba(X.iloc[val_idx]), list(pipe.classes_)), len(train_idx)

    if model_name == "catboost_gpu_multiq":
        from catboost import CatBoostRegressor

        prep = preprocessing(X)
        X_tr = prep.fit_transform(X.iloc[train_idx])
        X_va = prep.transform(X.iloc[val_idx])
        kwargs = catboost_gpu_kwargs(
            profile,
            seed=seed + fold,
            loss_function="MultiQuantile:alpha=0.1,0.5,0.9",
            iterations=1000,
            depth=6,
            learning_rate=0.04,
            l2_leaf_reg=10.0,
        )
        try:
            est = CatBoostRegressor(**kwargs)
            est.fit(X_tr, y[train_idx])
        except Exception as err:
            print(f"    [INFO] MultiQuantile on {kwargs.get('task_type')} fallback to CPU ({err})", flush=True)
            for k in ("gpu_ram_part", "pinned_memory_size", "gpu_cat_features_storage"):
                kwargs.pop(k, None)
            kwargs["task_type"] = "CPU"
            kwargs["thread_count"] = profile.spec.cpu_threads
            est = CatBoostRegressor(**kwargs)
            est.fit(X_tr, y[train_idx])
        qs = np.clip(np.asarray(est.predict(X_va), dtype=np.float64), 1.0, 14.0)
        qs = np.sort(qs, axis=1)
        return {
            "prediction": qs[:, 1],
            "q10": qs[:, 0],
            "q50": qs[:, 1],
            "q90": qs[:, 2],
        }, len(train_idx)

    if model_name == "catboost_gpu_d7_1200":
        from catboost import CatBoostClassifier

        cb_opts = catboost_gpu_kwargs(
            profile,
            seed=seed + fold,
            loss_function="MultiClass",
            auto_class_weights="Balanced",
            iterations=1200,
            depth=7,
            learning_rate=0.035,
            l2_leaf_reg=12.0,
        )
        est = CatBoostClassifier(**cb_opts)
        pipe = Pipeline([("preprocess", preprocessing(X)), ("model", est)])
        pipe.fit(X.iloc[train_idx], y[train_idx])
        return _format_clf_probs(pipe.predict_proba(X.iloc[val_idx]), list(pipe.classes_)), len(train_idx)

    if model_name.startswith("tabicl"):
        import torch
        from tabicl import TabICLClassifier, TabICLRegressor

        n_est = 16 if "e16" in model_name else 8
        ctx_limit = None if ("full" in model_name or "topics" in model_name) else 32768
        ctx_idx = patient_subset(frame, train_idx, ctx_limit, seed + fold + 100)
        ckpt_key = next(k for k in ckpts if k.startswith("tabicl:") and ("regressor" if task == "los" else "classifier") in k)
        cls = TabICLRegressor if task == "los" else TabICLClassifier
        raw_opts, batch_rows = tabicl_kwargs(profile, task, n_est, str(ckpts[ckpt_key]), seed + fold)
        opts = _filter_supported_kwargs(cls, raw_opts)
        base_model = cls(**opts)
        if "topics" in model_name:
            from skrub import GapEncoder, TableVectorizer

            encoder = TableVectorizer(
                low_cardinality="passthrough",
                high_cardinality=GapEncoder(n_components=12, random_state=seed + fold),
                n_jobs=1,
            )
            model: Any = Pipeline([("string_features", encoder), ("model", base_model)])
        else:
            model = base_model
        model.fit(X.iloc[ctx_idx], y[ctx_idx])
        parts = []
        for start in range(0, len(val_idx), batch_rows):
            b_idx = val_idx[start : start + batch_rows]
            b_path = fold_dir / f"batch_{start:06d}.npz"
            b_pred = checkpoint_read(b_path, b_idx)
            if b_pred is None:
                if task == "los":
                    med = np.asarray(model.predict(X.iloc[b_idx], output_type="median"), dtype=np.float64).reshape(-1)
                    b_pred = {"prediction": np.clip(med, 1.0, 14.0)}
                    try:
                        q_raw = np.asarray(
                            model.predict(X.iloc[b_idx], output_type="quantiles", alphas=[0.1, 0.5, 0.9]),
                            dtype=np.float64,
                        )
                        if q_raw.shape == (3, len(b_idx)):
                            q_raw = q_raw.T
                        if q_raw.shape == (len(b_idx), 3):
                            q_raw = np.sort(np.clip(q_raw, 1.0, 14.0), axis=1)
                            b_pred["q10"] = q_raw[:, 0]
                            b_pred["q50"] = q_raw[:, 1]
                            b_pred["q90"] = q_raw[:, 2]
                    except Exception:
                        pass
                else:
                    probs = model.predict_proba(X.iloc[b_idx])
                    b_pred = _format_clf_probs(probs, list(model.classes_))
                checkpoint_write(b_path, b_idx, b_pred)
                print(f"    {task}/{model_name} fold {fold}: {start + len(b_idx)}/{len(val_idx)}", flush=True)
            parts.append(b_pred)
        del model
        if device == "cuda":
            torch.cuda.empty_cache()
        gc.collect()
        return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}, len(ctx_idx)

    if model_name.startswith("tabpfn"):
        import torch
        from tabpfn import TabPFNClassifier, TabPFNRegressor

        fam = "tabpfn_v2_regressor" if task == "los" else "tabpfn_v2_classifier"
        ckpt_key = next(k for k in ckpts if k.startswith(fam + ":"))
        cls = TabPFNRegressor if task == "los" else TabPFNClassifier
        raw_opts, pfn_ctx, batch_rows = tabpfn_kwargs(profile, task, 8, str(ckpts[ckpt_key]), seed + fold)
        ctx_idx = patient_subset(frame, train_idx, pfn_ctx, seed + fold + 200)
        opts = _filter_supported_kwargs(cls, raw_opts)
        model = cls(**opts)
        model.fit(X.iloc[ctx_idx], y[ctx_idx])
        parts = []
        for start in range(0, len(val_idx), batch_rows):
            b_idx = val_idx[start : start + batch_rows]
            b_path = fold_dir / f"batch_{start:06d}.npz"
            b_pred = checkpoint_read(b_path, b_idx)
            if b_pred is None:
                if task == "los":
                    med = np.asarray(model.predict(X.iloc[b_idx], output_type="median"), dtype=np.float64).reshape(-1)
                    b_pred = {"prediction": np.clip(med, 1.0, 14.0)}
                else:
                    probs = model.predict_proba(X.iloc[b_idx])
                    b_pred = _format_clf_probs(probs, list(model.classes_))
                checkpoint_write(b_path, b_idx, b_pred)
                print(f"    {task}/{model_name} fold {fold}: {start + len(b_idx)}/{len(val_idx)}", flush=True)
            parts.append(b_pred)
        del model
        if device == "cuda":
            torch.cuda.empty_cache()
        gc.collect()
        return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}, len(ctx_idx)

    raise ValueError(f"Unsupported model: {model_name}")


def _format_clf_probs(scores: np.ndarray, classes: list[str]) -> dict[str, np.ndarray]:
    scores = np.asarray(scores, dtype=np.float64)
    ordered = scores[:, [classes.index(lbl) for lbl in LABELS]]
    ordered = np.clip(ordered, 0.0, 1.0)
    row_sums = ordered.sum(axis=1, keepdims=True)
    ordered = np.divide(ordered, row_sums, out=np.full_like(ordered, 1.0 / 3.0), where=row_sums > 0)
    pred_labels = np.asarray(LABELS)[ordered.argmax(axis=1)].astype(str)
    return {"prediction": pred_labels, "early": ordered[:, 0], "probabilities": ordered}


# ---------------------------------------------------------------------------
# Stage 2: Nested Calibration, Operating Points (Recall@Top-K%), & Blending
# ---------------------------------------------------------------------------
def compute_ece(y_true_bin: np.ndarray, probs: np.ndarray, n_bins: int = 10) -> float:
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true_bin)
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (probs >= lo) & (probs < hi if hi < 1.0 else probs <= hi)
        if mask.any():
            ece += (mask.sum() / n) * abs(y_true_bin[mask].mean() - probs[mask].mean())
    return float(ece)


def recall_at_topk(y_true_bin: np.ndarray, scores: np.ndarray, frac: float) -> tuple[float, float, float]:
    k = max(1, int(round(len(y_true_bin) * frac)))
    order = np.argsort(-scores, kind="mergesort")[:k]
    tp = float(y_true_bin[order].sum())
    recall = tp / max(1.0, float(y_true_bin.sum()))
    precision = tp / k
    lift = precision / max(1e-12, float(y_true_bin.mean()))
    return recall, precision, lift


def run_calibration_and_ensemble(
    out_dir: Path,
    data: dict[str, Any],
    all_oofs: dict[str, dict[str, dict[str, np.ndarray]]],
) -> dict[str, Any]:
    from sklearn.isotonic import IsotonicRegression
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, precision_recall_curve
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    print("[Stage 2] Nested Calibration, Recall@Top-K%, and Multi-Model Blending", flush=True)
    y_clf = data["readmission"]["y"]
    y_early = (y_clf == "<30").astype(int)
    folds_clf = data["readmission"]["folds"]

    cal_rows: list[dict[str, Any]] = []
    cal_curves: dict[str, tuple[np.ndarray, np.ndarray]] = {}

    for name, oof in sorted(all_oofs["readmission"].items()):
        if "early" not in oof:
            continue
        raw_p = np.asarray(oof["early"], dtype=np.float64)
        platt_p = np.zeros_like(raw_p)
        iso_p = np.zeros_like(raw_p)
        for f in range(5):
            tr = folds_clf != f
            va = folds_clf == f
            lr = LogisticRegression(C=1e4, max_iter=500)
            lr.fit(raw_p[tr].reshape(-1, 1), y_early[tr])
            platt_p[va] = lr.predict_proba(raw_p[va].reshape(-1, 1))[:, 1]

            iso = IsotonicRegression(out_of_bounds="clip")
            iso.fit(raw_p[tr], y_early[tr])
            iso_p[va] = iso.transform(raw_p[va])

        for method, p_arr in [("raw", raw_p), ("nested_platt", platt_p), ("nested_isotonic", iso_p)]:
            row: dict[str, Any] = {
                "model": name,
                "calibration": method,
                "early_ap": float(average_precision_score(y_early, p_arr)),
                "brier_score": float(brier_score_loss(y_early, np.clip(p_arr, 0, 1))),
                "ece_10bin": compute_ece(y_early, np.clip(p_arr, 0, 1)),
            }
            for pct in (5, 10, 15, 20):
                rec, prec, lift = recall_at_topk(y_early, p_arr, pct / 100.0)
                row[f"recall_top{pct}pct"] = rec
                row[f"precision_top{pct}pct"] = prec
                row[f"lift_top{pct}pct"] = lift
            cal_rows.append(row)
        cal_curves[f"{name} (raw)"] = (y_early, raw_p)
        cal_curves[f"{name} (isotonic)"] = (y_early, iso_p)

    pd.DataFrame(cal_rows).to_csv(out_dir / "calibration_and_topk.csv", index=False)

    # Nested prior-power adjustment for foundation models trained without class weights (TabICL / TabPFN)
    for base_name in list(all_oofs["readmission"].keys()):
        if not (base_name.startswith("tabicl") or base_name.startswith("tabpfn")):
            continue
        oof = all_oofs["readmission"][base_name]
        if "probabilities" not in oof:
            continue
        probs_raw = np.asarray(oof["probabilities"], dtype=np.float64)
        adj_probs = np.zeros_like(probs_raw)
        adj_preds = np.empty(len(y_clf), dtype="<U3")
        for f in range(5):
            tr = folds_clf != f
            va = folds_clf == f
            priors = np.array([(y_clf[tr] == lbl).mean() for lbl in LABELS], dtype=np.float64)
            best_pow, best_f1 = 0.0, -1.0
            for pw in np.linspace(0.0, 1.2, 25):
                w = priors ** (-pw)
                sc = probs_raw[tr] * w
                f1_val = f1_score(y_clf[tr], np.asarray(LABELS)[sc.argmax(axis=1)], labels=LABELS, average="macro")
                if f1_val > best_f1:
                    best_f1, best_pow = f1_val, float(pw)
            sc_va = probs_raw[va] * (priors ** (-best_pow))
            sc_va /= sc_va.sum(axis=1, keepdims=True)
            adj_probs[va] = sc_va
            adj_preds[va] = np.asarray(LABELS)[sc_va.argmax(axis=1)]
        all_oofs["readmission"][f"{base_name}_prior_adj"] = {
            "prediction": adj_preds,
            "early": adj_probs[:, 0],
            "probabilities": adj_probs,
        }

    # Nested Multi-Model Ensemble (Readmission & LOS)
    ens_rows: list[dict[str, Any]] = []
    # Readmission probability ensemble among diverse balanced/prior-aligned models
    prob_models = sorted(
        k for k, v in all_oofs["readmission"].items()
        if "probabilities" in v and k != "dummy_prior" and not (k.startswith(("tabicl", "tabpfn")) and not k.endswith("_prior_adj"))
    )
    if len(prob_models) >= 2:
        blend_probs = np.zeros((len(y_clf), 3), dtype=np.float64)
        blend_preds_f1 = np.empty(len(y_clf), dtype="<U3")
        fold_weights = []
        # Simplex grid (step 0.1) for up to 4 models
        weight_grid = _simplex_grid(len(prob_models), step=0.1)
        for f in range(5):
            tr = folds_clf != f
            va = folds_clf == f
            best_w = weight_grid[0]
            best_score = -1.0
            for w in weight_grid:
                p_tr = sum(wi * all_oofs["readmission"][m]["probabilities"][tr] for wi, m in zip(w, prob_models))
                m_ap = average_precision_score(y_early[tr], p_tr[:, 0])
                m_f1 = f1_score(y_clf[tr], np.asarray(LABELS)[p_tr.argmax(axis=1)], labels=LABELS, average="macro")
                combo = 0.5 * m_f1 + 0.5 * m_ap
                if combo > best_score:
                    best_score = combo
                    best_w = w
            fold_weights.append({m: float(wi) for m, wi in zip(prob_models, best_w)})
            p_va = sum(wi * all_oofs["readmission"][m]["probabilities"][va] for wi, m in zip(best_w, prob_models))
            blend_probs[va] = p_va
            blend_preds_f1[va] = np.asarray(LABELS)[p_va.argmax(axis=1)]

        fold_metrics = [
            class_metrics(y_clf[folds_clf == f], blend_preds_f1[folds_clf == f], blend_probs[folds_clf == f, 0])
            for f in range(5)
        ]
        early_rec = float(((blend_preds_f1 == "<30") & (y_clf == "<30")).sum() / max(1, (y_clf == "<30").sum()))
        early_prec = float(((blend_preds_f1 == "<30") & (y_clf == "<30")).sum() / max(1, (blend_preds_f1 == "<30").sum()))
        ens_rows.append({
            "task": "readmission",
            "ensemble_members": "+".join(prob_models),
            "macro_f1_mean": float(np.mean([m["macro_f1"] for m in fold_metrics])),
            "macro_f1_std": float(np.std([m["macro_f1"] for m in fold_metrics], ddof=1)),
            "early_ap_mean": float(np.mean([m["early_ap"] for m in fold_metrics])),
            "early_ap_std": float(np.std([m["early_ap"] for m in fold_metrics], ddof=1)),
            "early_recall_oof": early_rec,
            "early_precision_oof": early_prec,
            "brier_isotonic": float(brier_score_loss(y_early, np.clip(blend_probs[:, 0], 0, 1))),
            "mean_weights": json.dumps({m: round(float(np.mean([fw[m] for fw in fold_weights])), 3) for m in prob_models}),
        })
        all_oofs["readmission"]["nested_ensemble"] = {
            "prediction": blend_preds_f1,
            "early": blend_probs[:, 0],
            "probabilities": blend_probs,
        }

    # LOS nested blend
    y_los = data["los"]["y"]
    folds_los = data["los"]["folds"]
    los_models = sorted(k for k in all_oofs["los"] if k != "dummy_median")
    if len(los_models) >= 2:
        blend_los = np.zeros(len(y_los), dtype=np.float64)
        weight_grid = _simplex_grid(len(los_models), step=0.1)
        los_fold_weights = []
        for f in range(5):
            tr = folds_los != f
            va = folds_los == f
            best_w = weight_grid[0]
            best_mae = float("inf")
            for w in weight_grid:
                p_tr = np.clip(sum(wi * all_oofs["los"][m]["prediction"][tr] for wi, m in zip(w, los_models)), 1.0, 14.0)
                mae = float(np.abs(y_los[tr] - p_tr).mean())
                if mae < best_mae:
                    best_mae = mae
                    best_w = w
            los_fold_weights.append({m: float(wi) for m, wi in zip(los_models, best_w)})
            blend_los[va] = np.clip(sum(wi * all_oofs["los"][m]["prediction"][va] for wi, m in zip(best_w, los_models)), 1.0, 14.0)
        f_mets = [regression_metrics(y_los[folds_los == f], blend_los[folds_los == f]) for f in range(5)]
        ens_rows.append({
            "task": "los",
            "ensemble_members": "+".join(los_models),
            "mae_mean": float(np.mean([m["mae"] for m in f_mets])),
            "mae_std": float(np.std([m["mae"] for m in f_mets], ddof=1)),
            "rmse_mean": float(np.mean([m["rmse"] for m in f_mets])),
            "rmse_std": float(np.std([m["rmse"] for m in f_mets], ddof=1)),
            "mean_weights": json.dumps({m: round(float(np.mean([fw[m] for fw in los_fold_weights])), 3) for m in los_models}),
        })
        all_oofs["los"]["nested_ensemble"] = {"prediction": blend_los}

    if ens_rows:
        pd.DataFrame(ens_rows).to_csv(out_dir / "ensemble_oof_summary.csv", index=False)

    # Plot Calibration Curve & Operating Points (PR / Recall@Top-K)
    fig, ax = plt.subplots(figsize=(6.5, 5.2))
    ax.plot([0, 1], [0, 1], "k--", label="Perfect calibration")
    bins = np.linspace(0, 1, 11)
    for lbl, (yt, pp) in list(cal_curves.items())[:6]:
        xs, ys = [], []
        for lo, hi in zip(bins[:-1], bins[1:]):
            m = (pp >= lo) & (pp < hi if hi < 1 else pp <= hi)
            if m.sum() >= 20:
                xs.append(pp[m].mean())
                ys.append(yt[m].mean())
        if xs:
            ax.plot(xs, ys, marker="o", label=lbl)
    ax.set_xlabel("Predicted <30 Score / Probability")
    ax.set_ylabel("Observed <30 Fraction")
    ax.set_title("Calibration Curve (<30 Readmission, 5-Fold Nested OOF)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "calibration_curve.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 5.2))
    for name, oof in sorted(all_oofs["readmission"].items()):
        if "early" not in oof or name == "dummy_prior":
            continue
        prec, rec, _ = precision_recall_curve(y_early, oof["early"])
        ap = average_precision_score(y_early, oof["early"])
        ax.plot(rec, prec, label=f"{name} (AP={ap:.4f})")
    ax.axhline(y_early.mean(), color="gray", linestyle="--", label=f"Prevalence ({y_early.mean():.4f})")
    ax.set_xlabel("Recall (<30)")
    ax.set_ylabel("Precision (<30)")
    ax.set_title("Precision-Recall Operating Curve (5-Fold OOF)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "operating_points.png", dpi=150)
    plt.close(fig)

    return {"calibration_rows": len(cal_rows), "ensemble_rows": ens_rows}


def _simplex_grid(k: int, step: float = 0.1) -> list[tuple[float, ...]]:
    n_steps = int(round(1.0 / step))
    if k == 2:
        return [(i * step, (n_steps - i) * step) for i in range(n_steps + 1)]
    if k == 3:
        return [
            (i * step, j * step, (n_steps - i - j) * step)
            for i in range(n_steps + 1)
            for j in range(n_steps - i + 1)
        ]
    # For >=4 models, use coarse step 0.2 plus uniform & single-model corners
    coarse = 5
    grid: list[tuple[float, ...]] = []
    def _rec(rem: int, depth: int, cur: list[int]) -> None:
        if depth == k - 1:
            grid.append(tuple((c / coarse) for c in cur + [rem]))
            return
        for v in range(rem + 1):
            _rec(rem - v, depth + 1, cur + [v])
    _rec(coarse, 0, [])
    return grid


# ---------------------------------------------------------------------------
# Stage 3: Nested Split Conformalized Quantile Regression (80% PI) for LOS
# ---------------------------------------------------------------------------
def run_los_conformal(out_dir: Path, data: dict[str, Any], all_oofs: dict[str, dict[str, dict[str, np.ndarray]]]) -> list[dict[str, Any]]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    print("[Stage 3] Conformalized Quantile Regression (80% Prediction Intervals) for LOS", flush=True)
    y_los = data["los"]["y"]
    folds = data["los"]["folds"]
    rows: list[dict[str, Any]] = []
    plot_data: list[tuple[str, np.ndarray, np.ndarray, np.ndarray]] = []

    for name, oof in sorted(all_oofs["los"].items()):
        if not {"q10", "q50", "q90"}.issubset(oof.keys()):
            continue
        q10 = np.asarray(oof["q10"], dtype=np.float64)
        q50 = np.asarray(oof["q50"], dtype=np.float64)
        q90 = np.asarray(oof["q90"], dtype=np.float64)
        lo_cqr = np.zeros_like(q10)
        hi_cqr = np.zeros_like(q90)
        alpha = 0.20  # target 80% coverage

        for f in range(5):
            tr = folds != f
            va = folds == f
            scores_tr = np.maximum(q10[tr] - y_los[tr], y_los[tr] - q90[tr])
            n_tr = len(scores_tr)
            level = min(1.0, np.ceil((1.0 - alpha) * (n_tr + 1)) / n_tr)
            q_hat = float(np.quantile(scores_tr, level, method="higher"))
            lo_cqr[va] = np.clip(q10[va] - q_hat, 1.0, 14.0)
            hi_cqr[va] = np.clip(q90[va] + q_hat, 1.0, 14.0)

        for variant, lo, hi in [("raw_quantile_80", q10, q90), ("conformal_cqr_80", lo_cqr, hi_cqr)]:
            covered = (y_los >= lo) & (y_los <= hi)
            rows.append({
                "model": name,
                "interval_method": variant,
                "los_group": "ALL",
                "n": int(len(y_los)),
                "median_mae": float(np.abs(y_los - q50).mean()),
                "empirical_coverage": float(covered.mean()),
                "mean_interval_width_days": float((hi - lo).mean()),
            })
            for grp, g_lo, g_hi in [("1-3", 1, 3), ("4-7", 4, 7), ("8-14", 8, 14)]:
                m = (y_los >= g_lo) & (y_los <= g_hi)
                rows.append({
                    "model": name,
                    "interval_method": variant,
                    "los_group": grp,
                    "n": int(m.sum()),
                    "median_mae": float(np.abs(y_los[m] - q50[m]).mean()),
                    "empirical_coverage": float(covered[m].mean()),
                    "mean_interval_width_days": float((hi[m] - lo[m]).mean()),
                })
        plot_data.append((name, lo_cqr, q50, hi_cqr))

    if rows:
        pd.DataFrame(rows).to_csv(out_dir / "los_quantile_conformal.csv", index=False)

    if plot_data:
        name, lo, med, hi = plot_data[0]
        fig, ax = plt.subplots(figsize=(7.0, 4.5))
        sample_idx = np.linspace(0, len(y_los) - 1, min(80, len(y_los)), dtype=int)
        order = sample_idx[np.argsort(med[sample_idx])]
        xs = np.arange(len(order))
        ax.fill_between(xs, lo[order], hi[order], alpha=0.25, label="Conformal 80% PI")
        ax.plot(xs, med[order], color="navy", lw=1.5, label="Predicted Median LOS")
        ax.scatter(xs, y_los[order], s=14, color="crimson", alpha=0.7, label="Actual LOS")
        ax.set_xlabel("Sampled Patients (sorted by predicted median LOS)")
        ax.set_ylabel("Length of Stay (days)")
        ax.set_title(f"Conformalized 80% Prediction Intervals ({name})")
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(out_dir / "los_prediction_intervals.png", dpi=150)
        plt.close(fig)

    return rows


# ---------------------------------------------------------------------------
# Stage 4: Spec Optional Closures (Cluster Ablation, Apriori/Jaccard, TreeSHAP)
# ---------------------------------------------------------------------------
def run_spec_extras(out_dir: Path, data: dict[str, Any], seed: int = 42, smoke: bool = False) -> dict[str, Any]:
    from mlxtend.frequent_patterns import apriori, fpgrowth
    from mlxtend.preprocessing import TransactionEncoder
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.pipeline import Pipeline
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    print("[Stage 4] Spec 5.4 Cluster Ablation + Spec 4/5.2 Apriori/Jaccard + TreeSHAP", flush=True)
    summary: dict[str, Any] = {}

    # 4A. Spec 5.4: 5-fold in-fold Gower K-Medoids cluster_id ablation for Readmission
    frame_clf = data["readmission"]["frame"]
    X_clf = data["readmission"]["X"]
    y_clf = data["readmission"]["y"]
    folds_clf = data["readmission"]["folds"]
    adm_clf = admission_features(frame_clf).reset_index(drop=True)

    ablation_rows: list[dict[str, Any]] = []
    run_folds = [0, 1] if smoke else [0, 1, 2, 3, 4]
    n_trees = 20 if smoke else 200
    k_sample = 400 if smoke else 2000

    for fold in run_folds:
        tr = np.flatnonzero(folds_clf != fold)
        va = np.flatnonzero(folds_clf == fold)
        if smoke:
            tr = patient_subset(frame_clf, tr, 512, seed + fold)
            va = patient_subset(frame_clf, va, 256, seed + fold + 10)
        # Fit Gower & K-Medoids (k=3, log1p) strictly inside training fold
        metric = Gower(log_counts=True).fit(adm_clf.iloc[tr])
        rng = np.random.default_rng(seed + fold)
        samp_rel = rng.choice(len(tr), min(k_sample, len(tr)), replace=False)
        samp_df = adm_clf.iloc[tr[samp_rel]]
        dist = metric.distance(samp_df, samp_df)
        np.fill_diagonal(dist, 0.0)
        medoid_idx, _ = kmedoids(dist, k=3, seed=seed + fold, max_iter=100)
        medoids = samp_df.iloc[medoid_idx].copy()
        tr_clusters, _ = assign(metric, adm_clf.iloc[tr], medoids, batch_size=4096)
        va_clusters, _ = assign(metric, adm_clf.iloc[va], medoids, batch_size=4096)

        X_tr_base = X_clf.iloc[tr].copy()
        X_va_base = X_clf.iloc[va].copy()
        X_tr_aug = X_tr_base.assign(admission_cluster=pd.Series(tr_clusters, index=X_tr_base.index).astype(str))
        X_va_aug = X_va_base.assign(admission_cluster=pd.Series(va_clusters, index=X_va_base.index).astype(str))

        for variant, Xtr, Xva in [("without_cluster", X_tr_base, X_va_base), ("with_infold_cluster_k3", X_tr_aug, X_va_aug)]:
            pipe = Pipeline([
                ("preprocess", preprocessing(Xtr)),
                ("model", RandomForestClassifier(
                    n_estimators=n_trees, max_depth=16, min_samples_leaf=20,
                    class_weight="balanced", max_features="sqrt", n_jobs=-1, random_state=seed,
                )),
            ])
            pipe.fit(Xtr, y_clf[tr])
            probs = pipe.predict_proba(Xva)
            early = probs[:, list(pipe.classes_).index("<30")]
            pred = pipe.predict(Xva)
            ablation_rows.append({"fold": fold, "variant": variant, **class_metrics(y_clf[va], pred, early)})

    ab_df = pd.DataFrame(ablation_rows)
    ab_df.to_csv(out_dir / "cluster_feature_ablation.csv", index=False)
    summary["cluster_ablation_mean"] = (
        ab_df.groupby("variant")[["macro_f1", "early_ap"]].mean().round(6).to_dict(orient="index")
    )

    # 4B. Spec 4 & 5.2: FP-Growth vs Apriori parity + Jaccard comorbidity matrix + diag -> drug rules
    dev_los = data["los"]["frame"]
    assoc_out: dict[str, Any] = {}
    for level in ["group", "icd3"]:
        baskets, empty = transactions(dev_los, level)
        te = TransactionEncoder()
        mat = pd.DataFrame(te.fit_transform(baskets), columns=te.columns_)
        fp = fpgrowth(mat, min_support=0.02, use_colnames=True, max_len=3)
        ap = apriori(mat, min_support=0.02, use_colnames=True, max_len=3)
        fp_set = {frozenset(x) for x in fp.itemsets}
        ap_set = {frozenset(x) for x in ap.itemsets}
        assoc_out[f"{level}_fpgrowth_apriori_exact_match"] = bool(fp_set == ap_set)
        assoc_out[f"{level}_frequent_itemsets_count"] = len(fp_set)

    # Pairwise Jaccard similarity across diagnosis groups (Spec 4)
    grp_baskets, _ = transactions(dev_los, "group")
    grp_items = sorted({item for b in grp_baskets for item in b})
    presence = {g: np.array([g in b for b in grp_baskets], dtype=bool) for g in grp_items}
    jacc_rows = []
    for a, b in combinations(grp_items, 2):
        inter = int((presence[a] & presence[b]).sum())
        union = int((presence[a] | presence[b]).sum())
        j = inter / union if union else 0.0
        jacc_rows.append({"group_a": a, "group_b": b, "intersection": inter, "union": union, "jaccard_similarity": round(j, 4), "jaccard_distance": round(1.0 - j, 4)})
    jacc_rows.sort(key=lambda r: -r["jaccard_similarity"])
    assoc_out["top10_jaccard_diagnosis_pairs"] = jacc_rows[:10]

    # Extended diagnosis -> medication rules (Spec 5.2 optional)
    med_baskets = []
    for row in dev_los[["diag_1", "diag_2", "diag_3", "insulin", "metformin", "diabetesMed"]].itertuples(index=False):
        grps = {f"diag:{diagnosis_group(v)}" for v in row[:3]} - {"diag:Other", "diag:Missing"}
        if not grps:
            continue
        meds = set()
        if row[3] in {"Steady", "Up", "Down"}:
            meds.add("med:insulin_used")
        if row[4] in {"Steady", "Up", "Down"}:
            meds.add("med:metformin_used")
        if row[5] == "Yes":
            meds.add("med:diabetesMed_Yes")
        med_baskets.append(frozenset(grps | meds))
    counts_med = item_counts(med_baskets)
    te_med = TransactionEncoder()
    mat_med = pd.DataFrame(te_med.fit_transform(med_baskets), columns=te_med.columns_)
    fp_med = fpgrowth(mat_med, min_support=0.02, use_colnames=True, max_len=2)
    diag_to_med = []
    for r in fp_med.itertuples(index=False):
        if len(r.itemsets) != 2:
            continue
        items = list(r.itemsets)
        for a_item, b_item in [(items[0], items[1]), (items[1], items[0])]:
            if a_item.startswith("diag:") and b_item.startswith("med:"):
                sc = score_rule(frozenset([a_item]), frozenset([b_item]), counts_med, len(med_baskets))
                if sc["confidence"] >= 0.60 and sc["lift"] > 1.05:
                    diag_to_med.append(sc)
    diag_to_med.sort(key=lambda r: -r["lift"])
    assoc_out["diag_to_med_rules_lift_gt_1_05"] = diag_to_med[:15]
    write_json(out_dir / "association_apriori_jaccard.json", assoc_out)
    summary["apriori_parity"] = {
        "group": assoc_out["group_fpgrowth_apriori_exact_match"],
        "icd3": assoc_out["icd3_fpgrowth_apriori_exact_match"],
    }

    # 4C. Local & Global TreeSHAP on CatBoost (fold 0 validation)
    try:
        from catboost import CatBoostClassifier, Pool

        tr0 = np.flatnonzero(folds_clf != 0)
        va0 = np.flatnonzero(folds_clf == 0)
        if smoke:
            tr0 = patient_subset(frame_clf, tr0, 512, seed)
            va0 = patient_subset(frame_clf, va0, 128, seed + 1)
        prep = preprocessing(X_clf)
        X_tr0 = prep.fit_transform(X_clf.iloc[tr0])
        X_va0 = prep.transform(X_clf.iloc[va0])
        feat_names = list(prep.get_feature_names_out())

        cb = CatBoostClassifier(
            loss_function="MultiClass",
            auto_class_weights="Balanced",
            iterations=60 if smoke else 600,
            depth=7,
            learning_rate=0.05,
            l2_leaf_reg=10.0,
            random_seed=seed,
            verbose=False,
            allow_writing_files=False,
            task_type="CPU",
            thread_count=os.cpu_count() or 4,
        )
        cb.fit(X_tr0, y_clf[tr0])
        classes = list(cb.classes_)
        early_cls_idx = classes.index("<30")
        probs_va0 = cb.predict_proba(X_va0)
        preds_va0 = np.asarray(classes)[probs_va0.argmax(axis=1)]
        # Compute TreeSHAP on up to 2,000 validation rows for fast exact explanation
        shap_n = min(len(va0), 128 if smoke else 2000)
        shap_vals = cb.get_feature_importance(Pool(X_va0[:shap_n], label=y_clf[va0[:shap_n]]), type="ShapValues")
        # Shape: (n_samples, n_classes, n_features + 1)
        early_shap = shap_vals[:, early_cls_idx, :-1]
        mean_abs = np.abs(early_shap).mean(axis=0)
        top_idx = np.argsort(-mean_abs)[:20]
        shap_df = pd.DataFrame({"feature": [feat_names[i] for i in top_idx], "mean_abs_shap_early30": mean_abs[top_idx]})
        shap_df.to_csv(out_dir / "shap_global_top20.csv", index=False)

        # Pick 3 illustrative cases: TP, FP, FN for <30
        cases = {}
        y_sub = y_clf[va0[:shap_n]]
        p_sub = preds_va0[:shap_n]
        s_sub = probs_va0[:shap_n, early_cls_idx]
        for tag, mask in [
            ("true_positive_early30", (y_sub == "<30") & (p_sub == "<30")),
            ("false_positive_early30", (y_sub != "<30") & (p_sub == "<30")),
            ("false_negative_early30", (y_sub == "<30") & (p_sub != "<30")),
        ]:
            hits = np.flatnonzero(mask)
            if len(hits):
                i = int(hits[np.argmax(s_sub[hits])] if "positive" in tag else hits[np.argmin(s_sub[hits])])
                row_shap = early_shap[i]
                t8 = np.argsort(-np.abs(row_shap))[:8]
                cases[tag] = {
                    "encounter_id": int(frame_clf.iloc[va0[i]].encounter_id),
                    "true_label": str(y_sub[i]),
                    "predicted_label": str(p_sub[i]),
                    "early30_score": round(float(s_sub[i]), 4),
                    "top_contributions": [
                        {"feature": feat_names[j], "shap_value": round(float(row_shap[j]), 4)} for j in t8
                    ],
                }
        write_json(out_dir / "shap_case_studies.json", cases)

        fig, ax = plt.subplots(figsize=(7.5, 5.5))
        ax.barh(shap_df["feature"][::-1], shap_df["mean_abs_shap_early30"][::-1], color="#2a7b9b")
        ax.set_xlabel("Mean |SHAP value| for class <30")
        ax.set_title("CatBoost TreeSHAP — Top 20 Features for <30 Readmission (Fold 0)")
        ax.grid(axis="x", alpha=0.3)
        fig.tight_layout()
        fig.savefig(out_dir / "shap_summary.png", dpi=150)
        plt.close(fig)
        summary["shap_computed"] = True
    except ImportError as err:
        print(f"  [SKIP] CatBoost SHAP skipped (package unavailable: {err})", flush=True)
        summary["shap_computed"] = False

    return summary


# ---------------------------------------------------------------------------
# Stage 5: Vietnamese Summary Report & Downloadable Results Archive
# ---------------------------------------------------------------------------
def build_summary_report(out_dir: Path, data: dict[str, Any], all_oofs: dict[str, dict[str, dict[str, np.ndarray]]]) -> Path:
    lines = [
        "# Báo cáo Thực nghiệm Google Colab Ultra GPU (5-Fold Development CV)",
        "",
        f"- **Phạm vi:** Development only trên đúng 5 fold bệnh nhân đóng băng của `fd45891cfdd2` (79.655 lượt tái nhập viện, 81.613 lượt LOS). **Không dùng tập test gốc để chọn hoặc hiệu chỉnh mô hình.**",
        f"- **GPU/Device:** `{_detect_cuda()[1]}`",
        "",
        "## 1. Tổng hợp kết quả 5-Fold CV đầy đủ",
        "",
    ]
    summary_rows = []
    for task in ["readmission", "los"]:
        y = data[task]["y"]
        folds = data[task]["folds"]
        for name, oof in sorted(all_oofs[task].items()):
            f_mets = []
            for f in range(5):
                idx = folds == f
                if task == "los":
                    f_mets.append(regression_metrics(y[idx], oof["prediction"][idx]))
                else:
                    f_mets.append(class_metrics(y[idx], oof["prediction"][idx], oof["early"][idx]))
            row: dict[str, Any] = {"task": task, "model": name}
            if task == "los":
                row["mae_mean"] = round(float(np.mean([m["mae"] for m in f_mets])), 4)
                row["mae_std"] = round(float(np.std([m["mae"] for m in f_mets], ddof=1)), 4)
                row["rmse_mean"] = round(float(np.mean([m["rmse"] for m in f_mets])), 4)
            else:
                row["macro_f1_mean"] = round(float(np.mean([m["macro_f1"] for m in f_mets])), 4)
                row["macro_f1_std"] = round(float(np.std([m["macro_f1"] for m in f_mets], ddof=1)), 4)
                row["early_ap_mean"] = round(float(np.mean([m["early_ap"] for m in f_mets])), 4)
                preds = oof["prediction"]
                row["early_recall_oof"] = round(float(((preds == "<30") & (y == "<30")).sum() / max(1, (y == "<30").sum())), 4)
                row["early_precision_oof"] = round(float(((preds == "<30") & (y == "<30")).sum() / max(1, (preds == "<30").sum())), 4)
            summary_rows.append(row)

    sum_df = pd.DataFrame(summary_rows)
    sum_df.to_csv(out_dir / "cv_summary_all.csv", index=False)
    lines.append(markdown_table(sum_df))
    lines.append("")

    for section, fname in [
        ("## 2. Hiệu chỉnh xác suất & Recall@Top-K% (<30)", "calibration_and_topk.csv"),
        ("## 3. Tổ hợp đa mô hình (Nested 5-Fold Ensemble)", "ensemble_oof_summary.csv"),
        ("## 4. Khoảng dự báo 80% Conformal Quantile cho LOS", "los_quantile_conformal.csv"),
        ("## 4B. Mondrian Conformal 80% theo tầng dự báo LOS", "los_mondrian_conformal.csv"),
        ("## 5. Ablation nhãn cụm trong fold (Đặc tả Mục 5.4)", "cluster_feature_ablation.csv"),
        ("## 6. Top 20 đặc trưng TreeSHAP lớp <30", "shap_global_top20.csv"),
    ]:
        p = out_dir / fname
        if p.is_file() and p.stat().st_size > 4:
            try:
                df_part = pd.read_csv(p)
            except pd.errors.EmptyDataError:
                continue
            if not df_part.empty:
                lines.append(section)
                lines.append("")
                lines.append(markdown_table(df_part))
                lines.append("")

    report_path = out_dir / "SUMMARY_REPORT.md"
    report_path.write_text("\n".join(lines), encoding="utf-8")

    # Package lightweight results archive (CSV, JSON, MD, PNG — excluding huge HF checkpoints)
    res_zip = out_dir / "colab_ultra_results.zip"
    with zipfile.ZipFile(res_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for ext in ("*.md", "*.csv", "*.json", "*.png"):
            for item in sorted(out_dir.glob(ext)):
                zf.write(item, arcname=item.name)
    print(f"[Stage 5] Wrote {report_path} and {res_zip} ({res_zip.stat().st_size / 1024:.1f} KB)", flush=True)
    return report_path


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--base-run", default="fd45891cfdd2")
    parser.add_argument("--deployed-exp", default="452996191a04")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_ROOT / "reports/extensions/colab_ultra")
    parser.add_argument(
        "--models",
        default="tabicl_full_e8,tabpfn_ctx10k_e8,catboost_gpu_multiq,catboost_gpu_d7_1200,lgbm_full",
        help="Comma-separated list of GPU/full models to run in Stage 1",
    )
    parser.add_argument("--tasks", default="los,readmission", help="Comma-separated tasks for Stage 1")
    parser.add_argument("--stages", default="models,calibration,conformal,spec_extras,report")
    parser.add_argument("--smoke", action="store_true", help="Fast local smoke verification on tiny subset")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    stages = {s.strip() for s in args.stages.split(",") if s.strip()}
    models_to_run = [m.strip() for m in args.models.split(",") if m.strip()]
    tasks_to_run = [t.strip() for t in args.tasks.split(",") if t.strip()]

    data = load_frozen_development(args.root, args.base_run)
    all_oofs = load_reference_oof(args.root, args.base_run, args.deployed_exp, data)

    if "models" in stages and models_to_run:
        new_oofs = run_gpu_models(args.root, args.output_dir, data, models_to_run, tasks_to_run=tasks_to_run, smoke=args.smoke)
        for task in ("los", "readmission"):
            all_oofs[task].update(new_oofs[task])

    if "calibration" in stages:
        run_calibration_and_ensemble(args.output_dir, data, all_oofs)

    if "conformal" in stages:
        run_los_conformal(args.output_dir, data, all_oofs)

    if "spec_extras" in stages:
        run_spec_extras(args.output_dir, data, smoke=args.smoke)

    if "report" in stages:
        build_summary_report(args.output_dir, data, all_oofs)


if __name__ == "__main__":
    main()
