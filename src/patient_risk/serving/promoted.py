"""Explicitly load verified development-model upgrades for export/demo checks."""
from __future__ import annotations

import importlib.metadata
from pathlib import Path
import re

import joblib

from patient_risk.io import digest, read_json


def apply_promoted_models(service, root: Path, experiment_id: str):
    if not re.fullmatch(r"[a-f0-9]{12}", experiment_id):
        raise ValueError("Invalid benchmark experiment ID")
    output = root / "reports/extensions/pretrained" / experiment_id
    promotion = read_json(output / "promotion.json")
    if promotion["experiment_id"] != experiment_id:
        raise ValueError("Promotion belongs to a different experiment")
    if set(promotion["tasks"]) != {"los", "readmission"}:
        raise ValueError("Promotion analysis is incomplete")
    if read_json(output / "status.json")["state"] != "complete":
        raise ValueError("Incomplete benchmark cannot be served")
    manifest = read_json(output / "manifest.json")
    if (manifest["base_run"] != service.base_run or manifest["config"].get("validation_limit") is not None
            or set(manifest["config"]["folds"]) != set(range(5))):
        raise ValueError("Promoted model requires the same base run and full five-fold validation")
    if promotion["rules_sha256"] != digest(root / "configs/pretrained_promotion.json"):
        raise ValueError("Promotion rules changed since evaluation")
    loaded = []
    for task, selected in promotion["tasks"].items():
        if not selected.get("approved"):
            continue
        if task not in {"los", "readmission"}:
            raise ValueError("Unknown promoted task")
        expected = root / f"artifacts/pretrained/{experiment_id}/{task}_selected_model.joblib"
        if selected.get("model_file") != expected.relative_to(root).as_posix():
            raise ValueError("Unexpected promoted model path")
        if not expected.is_file() or digest(expected) != selected["model_sha256"]:
            raise ValueError("Promoted model checksum differs")
        packages = ["numpy", "pandas", "scikit-learn", "catboost"]
        if selected.get("pretrained"):
            packages += ["torch", "tabicl", "tabpfn"]
            if selected.get("candidate", {}).get("string_encoding"):
                packages += ["skrub"]
        for package in packages:
            if importlib.metadata.version(package) != selected["versions"][package]:
                raise ValueError(f"Promoted model environment differs: {package}")
        key = "los_extension" if task == "los" else "readmission"
        fitted = joblib.load(expected)
        if list(fitted.feature_names_in_) != list(service.models[key].feature_names_in_):
            raise ValueError("Promoted model changed the allowed feature list")
        service.models[key] = fitted
        if task == "los":
            service.los_extension = experiment_id
        service.model_metadata[key] = {"base_run": service.base_run, "extension_id": experiment_id,
            "model": selected["model"], "model_sha256": selected["model_sha256"],
            "scope": promotion["scope"], "evaluation_note":
            "Mô hình được chọn bằng CV theo bệnh nhân trên development; chưa có kiểm chứng test độc lập mới."}
        loaded.append(task)
    if not loaded:
        raise ValueError("No approved, fitted model upgrade is available")
    return loaded
