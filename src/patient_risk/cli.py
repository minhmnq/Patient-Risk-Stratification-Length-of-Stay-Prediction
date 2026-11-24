from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .association import develop_rules, evaluate_rules
from .clustering import develop_clusters, profile_clusters
from .data import (admission_features, assert_disjoint, discharge_features, download, load_data,
                   read_id_mapping, readmission_mask, split_patients)
from .io import digest, read_json, write_json
from .models import develop_models, evaluate_models


def prepare(df, assignment, raw, output):
    assignment.to_csv(output / "patient_split.csv", index=False)
    pd.DataFrame({"feature": df.columns, "missing_count": df.isna().sum().values,
                  "missing_fraction": df.isna().mean().values}).to_csv(output / "missingness.csv", index=False)
    mapping = read_id_mapping(raw / "IDS_mapping.csv")
    write_json(output / "administrative_mapping.json", mapping)
    flow = []
    for split in ["all", "development", "test"]:
        subset = df if split == "all" else df[df.patient_nbr.isin(assignment.loc[assignment.split == split, "patient_nbr"])]
        for cohort, selected in [("LOS_and_clustering", subset), ("readmission", subset[readmission_mask(subset)])]:
            flow.append({"split": split, "cohort": cohort, "encounters": len(selected),
                         "patients": selected.patient_nbr.nunique(),
                         **{f"label_{label}": int((selected.readmitted == label).sum()) for label in ["<30", ">30", "NO"]}})
    pd.DataFrame(flow).to_csv(output / "cohort_flow.csv", index=False)
    write_json(output / "quality.json", {"encounters": len(df), "patients": df.patient_nbr.nunique(),
        "columns": len(df.columns), "duplicate_encounters": int(df.encounter_id.duplicated().sum()),
        "constant_columns": [c for c in df if df[c].nunique(dropna=False) <= 1],
        "lab_None_counts": {c: int((df[c] == "None").sum()) for c in ["A1Cresult", "max_glu_serum"]},
        "development_test_patient_overlap": 0})
    write_json(output / "feature_contract.json", {"admission": list(admission_features(df)),
               "discharge": list(discharge_features(df)), "ids_not_features": ["encounter_id", "patient_nbr"],
               "clustering_missing": "Missing values omitted pairwise; explicit Unknown/Invalid is a category"})


def outliers(development, test, output):
    ratios = development.num_lab_procedures / development.time_in_hospital
    q1, q3 = ratios.quantile([.25, .75])
    lower, upper = q1 - 1.5 * (q3-q1), q3 + 1.5 * (q3-q1)
    flagged = (ratios < lower) | (ratios > upper)
    test_ratios = test.num_lab_procedures / test.time_in_hospital
    examples = development.loc[flagged, ["encounter_id", "time_in_hospital", "num_lab_procedures"]].copy()
    examples["labs_per_day"] = ratios.loc[flagged]
    examples["decision"] = "Keep: unusual value alone is not a verified data error"
    examples.sort_values("labs_per_day", ascending=False).head(20).to_csv(output / "outlier_examples.csv", index=False)
    write_json(output / "outliers.json", {"q1": q1, "q3": q3, "lower": lower, "upper": upper,
               "development_flagged": int(flagged.sum()),
               "test_flagged": int(((test_ratios < lower) | (test_ratios > upper)).sum()),
               "encounters_removed": 0})


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Patient-grouped UCI experiments with restartable checkpoints")
    parser.add_argument("stage", choices=["download", "prepare", "develop", "evaluate", "report", "all"])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    raw = root / "data" / "raw"
    if args.stage == "download":
        download(raw)
        print(f"Verified data: {raw}")
        return
    config = read_json(args.config or root / "configs" / "experiment.json")
    if not (raw / "diabetic_data.csv").exists():
        raise FileNotFoundError("Run patient-risk download first")
    df = load_data(raw / "diabetic_data.csv")
    versions = {name: importlib.metadata.version(name) for name in ["numpy", "pandas", "scipy", "scikit-learn", "mlxtend", "matplotlib", "joblib"]}
    code_hashes = {p.name: digest(p) for p in sorted(Path(__file__).parent.glob("*.py"))}
    identity = {"config": config, "source_sha256": digest(raw / "diabetic_data.csv"),
                "code_sha256": code_hashes, "versions": versions, "python": platform.python_version()}
    run_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:12]
    output = root / "reports" / "runs" / run_id
    output.mkdir(parents=True, exist_ok=True)
    (root / "reports" / "LATEST.txt").write_text(run_id + "\n", encoding="utf-8")
    if not (output / "manifest.json").exists():
        revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True)
        write_json(output / "manifest.json", {**identity, "run_id": run_id,
            "git_revision": revision.stdout.strip(), "created_utc": datetime.now(timezone.utc).isoformat(),
            "note": "Uncommitted source is identified by per-file content hashes"})
    assignment = split_patients(df, config["seed"], config["test_size"])
    development = df[df.patient_nbr.isin(assignment.loc[assignment.split == "development", "patient_nbr"])].copy()
    test = df[df.patient_nbr.isin(assignment.loc[assignment.split == "test", "patient_nbr"])].copy()
    assert_disjoint(development.patient_nbr, test.patient_nbr)
    prepare(df, assignment, raw, output)
    print(f"Run {run_id}: development={len(development)}, test={len(test)}, output={output}", flush=True)
    write_json(output / "status.json", {"stage": args.stage, "state": "running"})
    try:
        if args.stage in ("develop", "all"):
            for task in ("classification", "regression"):
                develop_models(development, config, output, task)
            develop_clusters(development, config, output)
            develop_rules(development, config, output)
            # All model/cluster/rule choices exist before any final test metrics are computed.
            frozen = {str(p.relative_to(output)): digest(p) for p in output.rglob("*selection.json")}
            for p in (output / "association").glob("*_frozen_rules.json"):
                frozen[str(p.relative_to(output))] = digest(p)
            for task in ("classification", "regression"):
                p = output / task / "final_models.json"
                frozen[str(p.relative_to(output))] = digest(p)
            write_json(output / "frozen_development.json", frozen)
        if args.stage in ("evaluate", "all"):
            frozen = read_json(output / "frozen_development.json")
            for name, expected in frozen.items():
                if digest(output / name) != expected:
                    raise ValueError(f"Frozen development choice modified: {name}")
            for task in ("classification", "regression"):
                evaluate_models(test, config, output, task)
            profile_clusters(development, test, config, output)
            evaluate_rules(test, config, output)
            outliers(development, test, output)
        if args.stage in ("report", "all"):
            os.environ.setdefault("MPLCONFIGDIR", str(output / "matplotlib-cache"))
            from .reporting import build_report
            build_report(df, config, output)
        write_json(output / "status.json", {"stage": args.stage, "state": "complete"})
        print(f"Completed {args.stage}: {output}", flush=True)
    except Exception as error:
        write_json(output / "status.json", {"stage": args.stage, "state": "failed", "error": repr(error)})
        raise


if __name__ == "__main__":
    main()
