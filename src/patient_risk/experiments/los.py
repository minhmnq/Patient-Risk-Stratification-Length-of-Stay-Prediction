"""Development-only LOS refinement using the original patient folds."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from patient_risk.data import ADMISSION, admission_features, assert_disjoint, load_data
from patient_risk.evaluation import los_groups, patient_bootstrap, regression_metrics
from patient_risk.io import digest, read_json, write_json
from patient_risk.models import preprocessing


def extension_candidates(config, features):
    estimators = {"dummy": DummyRegressor(strategy="median")}
    for candidate in config["candidates"]:
        options = candidate.copy()
        name = options.pop("name")
        if not re.fullmatch(r"[a-z][a-z0-9_]+", name) or name in estimators:
            raise ValueError("Invalid/duplicate candidate name")
        estimators[name] = HistGradientBoostingRegressor(
            loss="absolute_error", early_stopping=False, random_state=config["seed"], **options)
    return {name: Pipeline([("preprocess", preprocessing(features)), ("model", estimator)])
            for name, estimator in estimators.items()}


def development_data(root, base):
    """Only development targets reach model fitting and scoring."""
    manifest = read_json(base / "manifest.json")
    raw = root / "data" / "raw" / "diabetic_data.csv"
    if digest(raw) != manifest["source_sha256"]:
        raise ValueError("Source differs from initial experiment")
    for name, expected in manifest["code_sha256"].items():
        if digest(root / "src" / "patient_risk" / name) != expected:
            raise ValueError(f"Original training source changed: {name}")
    for name, version in manifest["versions"].items():
        if importlib.metadata.version(name) != version:
            raise ValueError(f"Library changed: {name}")
    assignment = pd.read_csv(base / "patient_split.csv")
    if not assignment.patient_nbr.is_unique or not assignment.split.isin(["development", "test"]).all():
        raise ValueError("Invalid original split")
    development_ids = assignment.loc[assignment.split == "development", "patient_nbr"]
    test_ids = assignment.loc[assignment.split == "test", "patient_nbr"]
    assert_disjoint(development_ids, test_ids)
    frame = load_data(raw)
    if set(frame.patient_nbr) != set(assignment.patient_nbr):
        raise ValueError("Patient split does not cover source")
    frame = frame[frame.patient_nbr.isin(development_ids)].reset_index(drop=True)
    folds = pd.read_csv(base / "regression" / "fold_assignment.csv")
    if not np.array_equal(frame.encounter_id, folds.encounter_id) or not np.array_equal(frame.patient_nbr, folds.patient_nbr):
        raise ValueError("Original validation order differs")
    if not folds.groupby("patient_nbr").fold.nunique().eq(1).all():
        raise ValueError("Patient crosses validation folds")
    x = admission_features(frame)
    if list(x) != ADMISSION:
        raise ValueError("LOS feature allowlist changed")
    return frame, x, folds.fold.to_numpy()


def run_extension(root: Path, base_id: str, config: dict) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", base_id):
        raise ValueError("Invalid initial run ID")
    base = root / "reports" / "runs" / base_id
    frame, x, fold_ids = development_data(root, base)
    y = frame.time_in_hospital.to_numpy()
    identity = {"base_run": base_id, "base_manifest_sha256": digest(base / "manifest.json"),
        "folds_sha256": digest(base / "regression" / "fold_assignment.csv"),
        "experiment_code_sha256": digest(Path(__file__)), "config": config,
        "development_rows": len(frame), "development_patients": int(frame.patient_nbr.nunique()),
        "features": list(x), "scope": "development grouped CV only; original test already viewed; no new test evaluation"}
    extension_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:12]
    output = root / "reports" / "extensions" / "los" / extension_id
    artifacts = root / "artifacts" / "los_extensions" / extension_id
    output.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)
    write_json(output / "manifest.json", {"extension_id": extension_id, **identity})
    print(f"LOS extension {extension_id}: development only, {len(frame)} encounters", flush=True)
    write_json(output / "status.json", {"state": "running"})
    models = extension_candidates(config, x)
    rows, predictions = [], {}
    with threadpool_limits(limits=config["threads"]):
        for name, model in models.items():
            prediction = np.full(len(frame), np.nan)
            for fold in sorted(np.unique(fold_ids)):
                training, validation = np.flatnonzero(fold_ids != fold), np.flatnonzero(fold_ids == fold)
                assert_disjoint(frame.iloc[training].patient_nbr, frame.iloc[validation].patient_nbr)
                checkpoint = artifacts / f"{name}_{fold}.npz"
                metadata = artifacts / f"{name}_{fold}.json"
                if checkpoint.exists() and metadata.exists():
                    with np.load(checkpoint, allow_pickle=False) as saved:
                        if not np.array_equal(saved["indices"], validation):
                            raise ValueError("Checkpoint fold changed")
                        values = saved["prediction"]
                    row = read_json(metadata)
                else:
                    started = time.monotonic()
                    fitted = clone(model).fit(x.iloc[training], y[training])
                    values = np.clip(fitted.predict(x.iloc[validation]), 1, 14)
                    row = {"model": name, "fold": int(fold), "n_train": len(training),
                        "n_validation": len(validation), "patient_overlap": 0,
                        "seconds": time.monotonic() - started, **regression_metrics(y[validation], values)}
                    np.savez_compressed(checkpoint, indices=validation, prediction=values)
                    write_json(metadata, row)
                if name == "dummy":
                    with np.load(base / "regression" / f"cv_dummy_{fold}.npz", allow_pickle=False) as original:
                        if not np.array_equal(original["indices"], validation) or not np.allclose(original["prediction"], values):
                            raise ValueError("Extension baseline differs from original fold baseline")
                prediction[validation] = values
                rows.append(row)
                print(f"{name} fold {fold+1}: MAE={row['mae']:.5f}, RMSE={row['rmse']:.5f}", flush=True)
            if not np.isfinite(prediction).all():
                raise ValueError("Incomplete OOF prediction coverage")
            predictions[name] = prediction
        results = pd.DataFrame(rows)
        results.to_csv(output / "cv_results.csv", index=False)
        summary = results.groupby("model")[["mae", "rmse"]].agg(["mean", "std"])
        summary.columns = ["_".join(col) for col in summary.columns]
        summary = summary.reset_index().sort_values(["mae_mean", "model"], kind="stable")
        summary.to_csv(output / "cv_summary.csv", index=False)
        selected = str(summary.iloc[0].model)
        model_path = artifacts / "selected_model.joblib"
        print(f"Refitting {selected} on development only", flush=True)
        joblib.dump(clone(models[selected]).fit(x, y), model_path)
    write_json(output / "selection.json", {"model": selected, "criterion": "mean grouped-CV MAE",
        "model_file": str(model_path.relative_to(root).as_posix()), "model_sha256": digest(model_path),
        "selection_scope": "development only", "test_evaluated": False})
    pooled, grouped = [], []
    for name, prediction in predictions.items():
        pooled.append({"model": name, **regression_metrics(y, prediction)})
        grouped.extend({"model": name, **row} for row in los_groups(y, prediction))
    pd.DataFrame(pooled).to_csv(output / "oof_metrics.csv", index=False)
    pd.DataFrame(grouped).to_csv(output / "oof_los_groups.csv", index=False)
    intervals = patient_bootstrap(y, predictions[selected], frame.patient_nbr, predictions["dummy"],
                                 "regression", config["bootstrap_repeats"], config["seed"])
    intervals["scope"] = "Exploratory OOF interval after model selection on these folds; ignores model-selection uncertainty and fold-training dependence; not independent confirmation"
    write_json(output / "exploratory_oof_intervals.json", intervals)
    original = pd.read_csv(base / "regression" / "cv_summary.csv").assign(phase="initial study")
    pd.concat([original, summary.assign(phase="development extension")], ignore_index=True).to_csv(output / "comparison.csv", index=False)
    os.environ.setdefault("MPLCONFIGDIR", str(root / ".delivery-cache" / "matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.barh(summary.model.iloc[::-1], summary.mae_mean.iloc[::-1], xerr=summary.mae_std.iloc[::-1], color="#237b9f")
    ax.set(xlabel="Development grouped-CV MAE (days), mean ± SD", title="LOS: absolute-error objective, development only")
    fig.tight_layout()
    fig.savefig(output / "cv_mae.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    from patient_risk.reporting import markdown_table
    baseline_mae = float(summary.loc[summary.model == "dummy", "mae_mean"].iloc[0])
    chosen_mae = float(summary.iloc[0].mae_mean)
    report = f'''# Mở rộng LOS trên development

Extension `{extension_id}`, dựa trên run `{base_id}`. Cấu hình được ghi trước khi chạy trong manifest. Dùng lại đúng fold bệnh nhân và tám biến nhập viện. Không tính lại chỉ số test, không cập nhật kết quả test của lượt đầu.

## Động cơ và cách thực hiện

Ridge/Random Forest của lượt đầu tối ưu sai số bình phương và chưa vượt trung vị về MAE. Lượt này so sánh dummy với ba cấu hình HistGradientBoostingRegressor dùng `loss="absolute_error"`. Tắt early stopping để không tạo tập validation ngẫu nhiên theo dòng bên trong phần học. Encoder và imputer vẫn học riêng trong mỗi fold. Số vòng, độ phức tạp, seed và số luồng được cố định bằng cấu hình.

## Kết quả 5-fold CV theo bệnh nhân

{markdown_table(summary)}

![MAE trên development](cv_mae.png)

Mô hình chọn: **{selected}**. MAE trung bình giảm **{baseline_mae-chosen_mae:.5f} ngày** (**{(baseline_mae-chosen_mae)/baseline_mae*100:.2f}%**) so với baseline trên cùng fold. Đây là điểm CV dùng để chọn cấu hình, không phải bằng chứng kiểm chứng độc lập. Nếu mức cải thiện nhỏ, cần trình bày đúng quy mô thay vì chỉ nói mô hình mới tốt hơn.

## Sai số OOF theo LOS thực tế

{markdown_table(pd.DataFrame(grouped))}

Khoảng bootstrap OOF trong `exploratory_oof_intervals.json` mang tính thăm dò: lấy mẫu theo bệnh nhân nhưng không bao gồm độ bất định của việc chọn mô hình và phụ thuộc giữa các mô hình học theo fold. Không dùng nó để tuyên bố hiệu quả trên bệnh nhân mới đã được xác nhận.

## Trạng thái kiểm chứng và sử dụng

Test gốc đã được xem ở lượt đầu; lượt mở rộng này chỉ báo cáo development. Không tạo thêm một phép chia ngẫu nhiên rồi gọi nó là kiểm chứng độc lập. Mô hình đã được học lại trên development để demo kỹ thuật, lưu riêng và được kiểm tra checksum khi nạp. Kết quả gốc trong báo cáo ban đầu giữ nguyên. Chỉ số MAE tính trước làm tròn và dự báo được chặn 1–14 ngày.

Nguồn phương pháp: [HistGradientBoostingRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html).
'''
    (output / "REPORT.md").write_text(report, encoding="utf-8")
    write_json(output / "status.json", {"state": "complete", "selected_model": selected, "test_evaluated": False})
    (root / "reports" / "extensions" / "LOS_LATEST.txt").write_text(extension_id + "\n", encoding="utf-8")
    print(f"Extension complete: {output}", flush=True)
    return output


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-run", required=True)
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    config = read_json(args.config or root / "configs" / "los_extension.json")
    run_extension(root, args.base_run, config)


if __name__ == "__main__":
    main()
