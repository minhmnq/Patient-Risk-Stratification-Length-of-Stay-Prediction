"""Measured GPU Performance Benchmark: Naive Baseline vs Architecture-Tuned GPU Profile.

Follows a strict baseline-vs-optimized methodology:
  - Fixed seed, identical frozen development fold 0 data (fd45891cfdd2, zero test usage)
  - Warmup pass before timing
  - >=3 CUDA-synchronized timed repeats per variant
  - Records wall-clock median/mean/std, samples/sec, peak VRAM (MiB), and output parity
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from colab_ultra_benchmark import load_frozen_development, patient_subset
from patient_risk.experiments.gpu_profiles import (
    apply_pytorch_runtime,
    catboost_gpu_kwargs,
    detect_hardware,
    resolve_gpu_profile,
    tabicl_kwargs,
)
from patient_risk.models import preprocessing


def _sync_cuda() -> None:
    import torch

    if torch.cuda.is_available():
        torch.cuda.synchronize()


def _reset_vram() -> None:
    import torch

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()


def _peak_vram_mib() -> float:
    import torch

    if not torch.cuda.is_available():
        return 0.0
    torch.cuda.synchronize()
    return round(torch.cuda.max_memory_allocated() / (1024**2), 1)


def _set_naive_pytorch_runtime() -> None:
    import torch

    if not torch.cuda.is_available():
        return
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    if hasattr(torch, "set_float32_matmul_precision"):
        torch.set_float32_matmul_precision("highest")
    if hasattr(torch.backends.cuda, "enable_flash_sdp"):
        torch.backends.cuda.enable_flash_sdp(False)
    if hasattr(torch.backends.cuda, "enable_mem_efficient_sdp"):
        torch.backends.cuda.enable_mem_efficient_sdp(False)


def benchmark_tabicl(
    root: Path,
    data: dict[str, Any],
    profile: Any,
    repeats: int = 3,
    ctx_rows: int = 12000,
    val_rows: int = 2048,
    n_estimators: int = 4,
    seed: int = 42,
) -> list[dict[str, Any]]:
    import torch
    from tabicl import TabICLClassifier

    ckpt = root / "artifacts/colab_ultra/checkpoints_hf/tabicl/tabicl-classifier-v2-20260212.ckpt"
    if not ckpt.is_file():
        raise FileNotFoundError(f"Missing TabICL checkpoint at {ckpt}")

    frame = data["readmission"]["frame"]
    X = data["readmission"]["X"]
    y = data["readmission"]["y"]
    folds = data["readmission"]["folds"]
    tr = patient_subset(frame, np.flatnonzero(folds != 0), ctx_rows, seed)
    va = patient_subset(frame, np.flatnonzero(folds == 0), val_rows, seed + 1)
    X_tr, y_tr = X.iloc[tr], y[tr]
    X_va, y_va = X.iloc[va], (y[va] == "<30").astype(int)

    # Variant A: Naive FP32, no TF32, no Flash/MemEfficient SDPA, no AMP, no KV cache
    # Variant B: Profile-optimized (BF16 AMP, TF32, Flash+MemEfficient SDPA, kv_cache="repr")
    opt_kwargs, _ = tabicl_kwargs(profile, "readmission", n_estimators, str(ckpt), seed)
    naive_kwargs = dict(opt_kwargs)
    naive_kwargs.update({
        "use_amp": False,
        "kv_cache": False,
        "batch_size": 1,
        "use_fa3": False,
    })

    variants = [
        ("tabicl_naive_fp32_nokv", naive_kwargs, False),
        (f"tabicl_optimized_{profile.profile_id}", opt_kwargs, True),
    ]

    results: list[dict[str, Any]] = []
    baseline_probs: np.ndarray | None = None

    for label, kwargs, use_opt_runtime in variants:
        if use_opt_runtime:
            apply_pytorch_runtime(profile)
        else:
            _set_naive_pytorch_runtime()

        # Fit once (TabICL fit builds preprocessing + KV cache when kv_cache != False)
        _reset_vram()
        t_fit0 = time.perf_counter()
        model = TabICLClassifier(**kwargs)
        model.fit(X_tr, y_tr)
        _sync_cuda()
        fit_s = time.perf_counter() - t_fit0

        # Warmup pass (small slice to warm CUDA kernels/allocators)
        _ = model.predict_proba(X_va.iloc[:128])
        _sync_cuda()
        torch.cuda.reset_peak_memory_stats()

        times: list[float] = []
        last_probs: np.ndarray | None = None
        for _ in range(repeats):
            _sync_cuda()
            t0 = time.perf_counter()
            last_probs = np.asarray(model.predict_proba(X_va), dtype=np.float64)
            _sync_cuda()
            times.append(time.perf_counter() - t0)

        peak_mib = _peak_vram_mib()
        early_idx = list(model.classes_).index("<30")
        early_p = last_probs[:, early_idx]
        ap = float(average_precision_score(y_va, early_p))

        if baseline_probs is None:
            baseline_probs = early_p.copy()
            max_diff, mean_diff = 0.0, 0.0
        else:
            diff = np.abs(early_p - baseline_probs)
            max_diff = float(diff.max())
            mean_diff = float(diff.mean())

        med_s = float(statistics.median(times))
        results.append({
            "workload": "tabicl_v2_readmission_infer",
            "variant": label,
            "context_rows": len(X_tr),
            "eval_rows": len(X_va),
            "n_estimators": n_estimators,
            "fit_seconds": round(fit_s, 3),
            "median_seconds": round(med_s, 3),
            "mean_seconds": round(float(statistics.mean(times)), 3),
            "std_seconds": round(float(statistics.stdev(times)) if len(times) > 1 else 0.0, 4),
            "throughput_rows_per_sec": round(len(X_va) / max(1e-6, med_s), 1),
            "peak_vram_mib": peak_mib,
            "early_ap": round(ap, 5),
            "max_abs_prob_diff_vs_fp32": round(max_diff, 5),
            "mean_abs_prob_diff_vs_fp32": round(mean_diff, 5),
        })
        del model
        _reset_vram()

    # Compute speedup relative to naive baseline
    base_med = results[0]["median_seconds"]
    for r in results:
        r["speedup_vs_baseline"] = round(base_med / max(1e-6, r["median_seconds"]), 2)
    return results


def benchmark_catboost(
    data: dict[str, Any],
    profile: Any,
    repeats: int = 3,
    iterations: int = 400,
    seed: int = 42,
) -> list[dict[str, Any]]:
    from catboost import CatBoostClassifier

    X = data["readmission"]["X"]
    y = data["readmission"]["y"]
    folds = data["readmission"]["folds"]
    tr = np.flatnonzero(folds != 0)
    va = np.flatnonzero(folds == 0)

    prep = preprocessing(X)
    X_tr = prep.fit_transform(X.iloc[tr])
    X_va = prep.transform(X.iloc[va])
    y_tr = y[tr]
    y_va_bin = (y[va] == "<30").astype(int)

    common = {
        "loss_function": "MultiClass",
        "auto_class_weights": "Balanced",
        "iterations": iterations,
        "depth": 7,
        "learning_rate": 0.04,
        "l2_leaf_reg": 12.0,
        "random_seed": seed,
        "verbose": False,
        "allow_writing_files": False,
    }

    cpu_opts = {**common, "task_type": "CPU", "thread_count": profile.spec.cpu_threads}
    gpu_default_opts = {**common, "task_type": "GPU", "border_count": 254, "gpu_ram_part": 0.95}
    gpu_profile_opts = catboost_gpu_kwargs(
        profile,
        seed=seed,
        loss_function="MultiClass",
        auto_class_weights="Balanced",
        iterations=iterations,
        depth=7,
        learning_rate=0.04,
        l2_leaf_reg=12.0,
    )

    variants = [
        ("catboost_cpu_multicore", cpu_opts),
        ("catboost_gpu_default_b254", gpu_default_opts),
        (f"catboost_gpu_optimized_{profile.profile_id}", gpu_profile_opts),
    ]

    results: list[dict[str, Any]] = []
    for label, opts in variants:
        # Warmup short fit (30 iters) to initialize CUDA context & kernels
        warm_opts = dict(opts)
        warm_opts["iterations"] = 30
        warm_m = CatBoostClassifier(**warm_opts)
        warm_m.fit(X_tr, y_tr)
        del warm_m
        _reset_vram()

        times: list[float] = []
        last_ap = 0.0
        for _ in range(repeats):
            _sync_cuda()
            t0 = time.perf_counter()
            m = CatBoostClassifier(**opts)
            m.fit(X_tr, y_tr)
            _sync_cuda()
            times.append(time.perf_counter() - t0)
            probs = m.predict_proba(X_va)
            early_idx = list(m.classes_).index("<30")
            last_ap = float(average_precision_score(y_va_bin, probs[:, early_idx]))
            del m
            _reset_vram()

        med_s = float(statistics.median(times))
        results.append({
            "workload": "catboost_d7_readmission_train",
            "variant": label,
            "context_rows": int(len(X_tr)),
            "eval_rows": int(len(X_va)),
            "n_estimators": iterations,
            "fit_seconds": round(med_s, 3),
            "median_seconds": round(med_s, 3),
            "mean_seconds": round(float(statistics.mean(times)), 3),
            "std_seconds": round(float(statistics.stdev(times)) if len(times) > 1 else 0.0, 4),
            "throughput_rows_per_sec": round(len(X_tr) / max(1e-6, med_s), 1),
            "peak_vram_mib": None,
            "early_ap": round(last_ap, 5),
            "max_abs_prob_diff_vs_fp32": None,
            "mean_abs_prob_diff_vs_fp32": None,
        })

    base_med = results[0]["median_seconds"]
    for r in results:
        r["speedup_vs_baseline"] = round(base_med / max(1e-6, r["median_seconds"]), 2)
    return results


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "reports/extensions/colab_ultra")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()

    spec = detect_hardware()
    profile = resolve_gpu_profile(spec)
    print(f"[GPU Benchmark] Detected: {spec.name} (sm_{spec.compute_major}{spec.compute_minor}, {spec.total_vram_gb} GiB, profile={profile.profile_id})", flush=True)

    data = load_frozen_development(args.root, "fd45891cfdd2")
    rows: list[dict[str, Any]] = []
    rows.extend(benchmark_tabicl(args.root, data, profile, repeats=args.repeats))
    rows.extend(benchmark_catboost(data, profile, repeats=args.repeats))

    args.out_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.out_dir / "gpu_perf_benchmark.csv", index=False)
    payload = {
        "hardware": profile.to_dict(),
        "repeats": args.repeats,
        "benchmarks": rows,
    }
    (args.out_dir / "gpu_perf_benchmark.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2), flush=True)


if __name__ == "__main__":
    main()
