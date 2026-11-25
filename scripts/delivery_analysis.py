"""Read frozen experiment outputs; add diagnostics without model selection on test."""
from __future__ import annotations

import importlib.metadata
import re
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.inspection import permutation_importance
from sklearn.metrics import f1_score

from patient_risk.data import assert_disjoint, load_data
from patient_risk.evaluation import class_metrics, regression_metrics
from patient_risk.experiments.provenance import verified_base_manifest
from patient_risk.io import digest, read_json, write_json
from patient_risk.models import candidates, task_data


def verify_run(root: Path, run_id: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", run_id):
        raise ValueError("Expected a 12-character hexadecimal experiment ID")
    run = root / "reports" / "runs" / run_id
    manifest = read_json(run / "manifest.json")
    if read_json(run / "status.json")["state"] != "complete":
        raise ValueError("Experiment must be complete before delivery")
    if digest(root / "data" / "raw" / "diabetic_data.csv") != manifest["source_sha256"]:
        raise ValueError("Source CSV differs from frozen experiment")
    for name, expected in manifest["code_sha256"].items():
        if digest(root / "src" / "patient_risk" / name) != expected:
            raise ValueError(f"Training source changed since experiment: {name}")
    for name, expected in manifest["versions"].items():
        if importlib.metadata.version(name) != expected:
            raise ValueError(f"Library changed since experiment: {name}")
    for name, expected in read_json(run / "frozen_development.json").items():
        if digest(run / name) != expected:
            raise ValueError(f"Development selection modified: {name}")
    for task in ("classification", "regression"):
        read_json(run / task / "test_complete.json")
    return run


def resolve_extension(folder: Path, run: Path, destination: Path, snapshot: str,
                      requested: str | None) -> Path | None:
    """Attach a completed extension to its original study or a reproducible rebuild."""
    snapshot_manifest = destination / snapshot / "manifest.json"
    if requested is None:
        if not snapshot_manifest.is_file():
            return None
        requested = read_json(snapshot_manifest)["extension_id"]
    if not re.fullmatch(r"[a-f0-9]{12}", requested):
        raise ValueError("Invalid extension ID")
    source = folder / requested
    metadata = read_json(source / "manifest.json")
    if read_json(source / "status.json")["state"] != "complete":
        raise ValueError(f"Incomplete extension: {requested}")
    reference = verified_base_manifest(run, destination, requested, metadata)
    if reference == destination / "manifest.json":
        # Keep original bytes when copy_summary replaces the published manifest.
        archived = destination / "provenance" / f"{metadata['base_manifest_sha256']}.json"
        archived.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(reference, archived)
    return source


def copy_summary(run: Path, destination: Path) -> None:
    """Copy aggregate results, not encounter-level predictions or fitted binaries."""
    for source in run.rglob("*"):
        if not source.is_file():
            continue
        relative = source.relative_to(run)
        if "matplotlib-cache" in relative.parts:
            continue
        if source.suffix not in {".json", ".csv", ".md", ".png"}:
            continue
        if source.name in {"patient_split.csv", "fold_assignment.csv", "evaluation_sample.csv"}:
            continue
        if source.name.startswith("cv_") and source.stem[-1:].isdigit():
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def load_oof(folder: Path, name: str, frame: pd.DataFrame, task: str) -> pd.DataFrame:
    folds = pd.read_csv(folder / "fold_assignment.csv")
    if not np.array_equal(folds.encounter_id, frame.encounter_id):
        raise ValueError("OOF row order differs from cohort")
    if (folds.groupby("patient_nbr").fold.nunique() != 1).any():
        raise ValueError("A patient occurs in multiple validation folds")
    coverage = np.zeros(len(frame), dtype=int)
    prediction = np.empty(len(frame), dtype=object if task == "classification" else float)
    early = np.full(len(frame), np.nan)
    for fold in sorted(folds.fold.unique()):
        with np.load(folder / f"cv_{name}_{fold}.npz", allow_pickle=False) as saved:
            indices = saved["indices"]
            if not np.array_equal(np.sort(indices), np.flatnonzero(folds.fold.to_numpy() == fold)):
                raise ValueError("Checkpoint indices do not match validation fold")
            np.add.at(coverage, indices, 1)
            prediction[indices] = saved["prediction"]
            if task == "classification":
                early[indices] = saved["early"]
    if not np.all(coverage == 1):
        raise ValueError("Each development encounter must have exactly one OOF prediction")
    output = frame[["encounter_id", "patient_nbr"]].copy()
    output["actual"] = frame.readmitted if task == "classification" else frame.time_in_hospital
    output["predicted"] = prediction
    output["fold"] = folds.fold.to_numpy()
    if task == "classification":
        if not np.isfinite(early).all():
            raise ValueError("Missing OOF early-readmission score")
        output["p_<30"] = early
    return output


def subgroup_labels(frame: pd.DataFrame) -> dict[str, pd.Series]:
    lower_age = frame.age.str.extract(r"\[(\d+)-", expand=False).astype(int)
    return {
        "age": pd.cut(lower_age, [-1, 39, 59, 79, 99], labels=["0-39", "40-59", "60-79", "80-99"]).astype(str),
        "gender": frame.gender.fillna("Missing"),
        "race": frame.race.fillna("Missing"),
        "admission_type": frame.admission_type_id,
        "prior_inpatient": pd.cut(frame.number_inpatient, [-1, 0, 1, np.inf], labels=["0", "1", "2+"]).astype(str),
    }


def aligned_predictions(path: Path, frame: pd.DataFrame) -> pd.DataFrame:
    saved = pd.read_csv(path, keep_default_na=False)
    joined = frame[["encounter_id", "patient_nbr"]].merge(saved, on=["encounter_id", "patient_nbr"],
                                                        how="left", validate="one_to_one")
    if len(joined) != len(saved) or joined.isna().any().any():
        raise ValueError("Test prediction coverage does not match cohort")
    return joined


def subgroup_metrics(frame, predictions, baseline, task, model):
    rows = []
    features = subgroup_labels(frame)
    if task == "regression":
        features["actual_los"] = pd.cut(frame.time_in_hospital, [0, 3, 7, 14], labels=["1-3", "4-7", "8-14"]).astype(str)
    for feature, levels in features.items():
        for level in sorted(levels.unique()):
            mask = (levels == level).to_numpy()
            p, b = predictions.loc[mask], baseline.loc[mask]
            row = {"model": model, "feature": feature, "group": level, "encounters": int(mask.sum()),
                   "patients": int(frame.loc[mask, "patient_nbr"].nunique()),
                   "small_group": bool(mask.sum() < 100)}
            if task == "classification":
                events = p.actual == "<30"
                early_prediction = p.predicted == "<30"
                tp = int((events & early_prediction).sum())
                # AP is undefined when this subgroup contains no early event.
                metrics = class_metrics(p.actual, p.predicted, p["p_<30"]) if events.any() else {
                    "macro_f1": float(f1_score(p.actual, p.predicted, labels=["<30", ">30", "NO"], average="macro", zero_division=0)),
                    "early_ap": None, "early_prevalence": 0.0}
                row.update(metrics)
                row.update({"early_events": int(events.sum()),
                    "early_precision": tp / int(early_prediction.sum()) if early_prediction.any() else None,
                    "early_recall": tp / int(events.sum()) if events.any() else None})
            else:
                metrics = regression_metrics(p.actual.astype(float), p.predicted.astype(float))
                base = regression_metrics(b.actual.astype(float), b.predicted.astype(float))
                row.update(metrics)
                row.update({"baseline_mae": base["mae"], "mae_minus_baseline": metrics["mae"] - base["mae"]})
            rows.append(row)
    return rows


def diagnostics(root: Path, run: Path, destination: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = load_data(root / "data" / "raw" / "diabetic_data.csv")
    assignment = pd.read_csv(run / "patient_split.csv")
    if not assignment.patient_nbr.is_unique or set(assignment.patient_nbr) != set(df.patient_nbr):
        raise ValueError("Invalid patient assignment")
    dev_ids = assignment.loc[assignment.split == "development", "patient_nbr"]
    test_ids = assignment.loc[assignment.split == "test", "patient_nbr"]
    assert_disjoint(dev_ids, test_ids)
    development, test = df[df.patient_nbr.isin(dev_ids)], df[df.patient_nbr.isin(test_ids)]
    metrics, class_rows, regression_rows = [], [], []
    for task in ("classification", "regression"):
        dev_frame, _, _ = task_data(development, task)
        test_frame, _, _ = task_data(test, task)
        baseline = aligned_predictions(run / task / "test_dummy_predictions.csv.gz", test_frame)
        for name in read_json(run / task / "final_models.json"):
            oof = load_oof(run / task, name, dev_frame, task)
            scores = class_metrics(oof.actual, oof.predicted, oof["p_<30"]) if task == "classification" else regression_metrics(oof.actual, oof.predicted.astype(float))
            metrics.append({"task": task, "model": name, "encounters": len(oof), **scores})
            predictions = aligned_predictions(run / task / f"test_{name}_predictions.csv.gz", test_frame)
            actual = test_frame.readmitted if task == "classification" else test_frame.time_in_hospital
            if not np.array_equal(predictions.actual.astype(str), actual.astype(str)):
                raise ValueError("Saved target differs from source target")
            rows = subgroup_metrics(test_frame, predictions, baseline, task, name)
            (class_rows if task == "classification" else regression_rows).extend(rows)
    pd.DataFrame(metrics).to_csv(destination / "oof_pooled_metrics.csv", index=False)
    pd.DataFrame(class_rows).to_csv(destination / "classification_subgroups.csv", index=False)
    pd.DataFrame(regression_rows).to_csv(destination / "regression_subgroups.csv", index=False)
    return df, development


def explain_on_development(development, run: Path, destination: Path) -> None:
    """One validation fold, fixed seed/sample/repeats. Never use final test for explanation fitting."""
    checkpoint = destination / "permutation_metadata.json"
    script_hash = digest(Path(__file__))
    if checkpoint.exists() and read_json(checkpoint).get("analysis_code_sha256") == script_hash:
        print("Reusing completed development permutation importance", flush=True)
        return
    config = read_json(run / "manifest.json")["config"]
    frame, x, y = task_data(development, "classification")
    assignment = pd.read_csv(run / "classification" / "fold_assignment.csv")
    if not np.array_equal(assignment.encounter_id, frame.encounter_id):
        raise ValueError("Unexpected development order")
    train = np.flatnonzero(assignment.fold.to_numpy() != 0)
    validation = np.flatnonzero(assignment.fold.to_numpy() == 0)
    assert_disjoint(frame.iloc[train].patient_nbr, frame.iloc[validation].patient_nbr)
    sample = np.random.default_rng(config["seed"]).choice(validation, min(4000, len(validation)), replace=False)
    selected = read_json(run / "classification" / "selection.json")["model"]
    print(f"Refitting selected {selected} on development folds 1..4 for explanation only", flush=True)
    model = clone(candidates("classification", config, x)[selected]).fit(x.iloc[train], y[train])
    results = permutation_importance(model, x.iloc[sample], y[sample], scoring="f1_macro",
                                    n_repeats=3, random_state=config["seed"], n_jobs=1)
    table = pd.DataFrame({"feature": x.columns, "f1_decrease_mean": results.importances_mean,
                          "f1_decrease_std": results.importances_std})
    table.sort_values("f1_decrease_mean", ascending=False).to_csv(destination / "permutation_importance.csv", index=False)
    write_json(checkpoint, {"analysis_code_sha256": script_hash, "model": selected,
        "validation_fold": 0, "training_encounters": len(train), "sample_encounters": len(sample),
        "validation_encounter_id_sha256": __import__("hashlib").sha256(frame.iloc[sample].encounter_id.to_numpy().tobytes()).hexdigest(),
        "repeats": 3, "seed": config["seed"], "scoring": "f1_macro",
        "scope": "development validation only; descriptive after CV selection; not an independent performance estimate",
        "interpretation": "Decrease in Macro-F1 when permuting one original feature; correlated features can mask each other; SD is not a confidence interval"})


def plot_diagnostics(destination: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    importance = pd.read_csv(destination / "permutation_importance.csv").head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(importance.feature, importance.f1_decrease_mean, xerr=importance.f1_decrease_std, color="#237b9f")
    ax.set(xlabel="Decrease in validation Macro-F1 (mean ± SD, 3 shuffles)", title="Development-only permutation importance")
    fig.tight_layout()
    fig.savefig(destination / "figures" / "permutation_importance.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    selected = read_json(destination / "classification" / "selection.json")["model"]
    table = pd.read_csv(destination / "classification_subgroups.csv", dtype={"group": str})
    table = table[(table.model == selected) & (table.feature == "prior_inpatient")]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(table.group, table.early_recall, color="#237b9f", label="Recall <30")
    for i, row in enumerate(table.itertuples()):
        ax.text(i, row.early_recall, f"n={row.encounters:,}\nevents={row.early_events:,}", ha="center", va="bottom")
    ax.set(xlabel="Inpatient visits in the previous year", ylabel="Recall", ylim=(0, 1), title="Frozen model: test early recall by prior inpatient use")
    fig.tight_layout()
    fig.savefig(destination / "figures" / "early_recall_subgroups.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
