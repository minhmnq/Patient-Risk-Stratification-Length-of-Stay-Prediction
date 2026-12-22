"""Export development diagnostics and de-identified samples, without fitting or reading hold-out predictions."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from patient_risk.data import LABELS
from patient_risk.evaluation import class_details, class_metrics, los_groups, regression_metrics
from patient_risk.io import digest, read_json, write_json
from patient_risk.serving.predict import DISCHARGE_RAW, validate_input


def summarize(table, classification):
    y, pred = table.target.to_numpy(), table.prediction.to_numpy()
    if classification:
        scores = table[["score_lt30", "score_gt30", "score_no"]].to_numpy()
        np.testing.assert_allclose(scores.sum(axis=1), 1, atol=1e-8)
        np.testing.assert_array_equal(pred, np.asarray(LABELS)[scores.argmax(axis=1)])
        details = class_details(y, pred)
        if sum(map(sum, details["confusion_matrix"])) != len(y):
            raise ValueError("Unknown outcome")
        return {"labels": details["labels"], "matrix": details["confusion_matrix"],
                "pooled": class_metrics(y, pred, scores[:, 0])}
    if not table.prediction.between(1, 14).all() or not table.target.between(1, 14).all():
        raise ValueError("Invalid LOS")
    days = [{"actual": int(day), "n": len(rows), "predicted": float(rows.prediction.mean()),
             **regression_metrics(rows.target, rows.prediction)}
            for day, rows in table.groupby("target")]
    return {"days": days, "groups": los_groups(y, pred), "pooled": regression_metrics(y, pred)}


def development_profiles(root, folds, split, expected, task):
    if not folds.patient_nbr.isin(split.loc[split.split == "development", "patient_nbr"]).all():
        raise ValueError("Non-development encounter")
    raw = root / "data/raw/diabetic_data.csv"
    if digest(raw) != expected:
        raise ValueError("Unexpected source")
    ids = pd.read_csv(raw, usecols=["encounter_id"]).encounter_id
    target = "readmitted" if task == "readmission" else "time_in_hospital"
    columns = ["encounter_id", "patient_nbr", "age", "admission_type_id", "number_inpatient",
               "number_emergency", "number_outpatient", target]
    frame = pd.read_csv(raw, usecols=columns, skiprows=np.flatnonzero(~ids.isin(folds.encounter_id)) + 1)
    for field in ["encounter_id", "patient_nbr"]:
        np.testing.assert_array_equal(frame[field], folds[field])
    return frame.rename(columns={target: "actual"})


def baseline_los(target, fold, delivery):
    reference = pd.read_csv(delivery / "regression/cv_results.csv").query("model == 'dummy'")
    predicted = np.empty(len(target))
    for r in reference.itertuples():
        valid = fold == r.fold
        predicted[valid] = np.median(target[~valid])
        metrics = regression_metrics(target[valid], predicted[valid])
        np.testing.assert_allclose([metrics["mae"], metrics["rmse"]], [r.mae, r.rmse], atol=1e-10, rtol=0)
    return predicted


def case_sample(frame, predictions, web, seed, calibration=None, scores=None):
    rng = np.random.default_rng(seed)
    actual = frame.actual
    groups = {}
    result = {"n": len(frame), "web": web, "models": list(predictions)}
    if calibration:
        platt = calibration["platt"]
        prob = 1 / (1 + np.exp(-(scores[web].score_lt30 * platt["coef"] + platt["intercept"])))
        curve = calibration["operating_curve"]
        result["curve"] = [{k: r[k] for k in ("threshold", "flagged_rate", "precision", "recall")} for r in curve]
        result["labels"] = LABELS
        result["matrices"] = {}
        for name, pred in predictions.items():
            result["matrices"][name] = class_details(actual, pred)["confusion_matrix"]
            for i, truth in enumerate(LABELS):
                for j, guess in enumerate(LABELS):
                    pool = np.flatnonzero((actual == truth) & (pred == guess))
                    groups[f"{name}:{i}:{j}"] = rng.permutation(pool)[:5]
        votes = predictions.nunique(axis=1)
        groups["split"] = rng.permutation(np.flatnonzero(votes == votes.max()))[:12]
        groups["miss"] = rng.permutation(np.flatnonzero((actual == "<30") & (predictions[web] != "<30")))[:12]
        groups["correct"] = rng.permutation(np.flatnonzero(predictions.eq(actual, axis=0).all(axis=1)))[:12]
        for r in curve:
            threshold = r["threshold"]
            nearby = (prob - threshold).abs()
            groups[f"edge:{threshold}"] = [nearby[actual == "<30"].idxmin(), nearby[actual != "<30"].idxmin()]
    else:
        for name, pred in predictions.items():
            errors = (pred - actual).abs()
            groups["close:" + name] = errors.nsmallest(8).index
            groups["far:" + name] = errors.nlargest(8).index
        groups["long"] = rng.permutation(np.flatnonzero(actual.between(8, 14)))[:12]
        spread = predictions.max(axis=1) - predictions.min(axis=1)
        groups["split"] = spread.nlargest(12).index

    chosen = list(dict.fromkeys(i for indices in groups.values() for i in indices))
    position = {i: n for n, i in enumerate(chosen)}
    result["pools"] = {k: [position[i] for i in indices] for k, indices in groups.items()}
    def get_case(i):
        row = frame.loc[i]
        case = {"age": row.age, "admission": int(row.admission_type_id),
                "history": [min(int(row[k]), 2) for k in ("number_inpatient", "number_emergency", "number_outpatient")],
                "actual": row.actual if calibration else int(row.actual),
                "predictions": [p if calibration else round(float(p), 4) for p in predictions.loc[i]]}
        if calibration:
            case["probability"] = float(prob[i])
            case["scores"] = [round(float(scores[name].loc[i].max()), 7) for name in predictions]
        return case

    result["cases"] = [get_case(i) for i in chosen]
    return result, position, get_case


def link_cases(root, lab, samples, sources):
    # The two tasks use different subsets and fold assignments.
    keys = ["encounter_id", "patient_nbr"]
    tables = {task: frame.reset_index().set_index(keys)["index"]
              for task, (frame, _, _) in sources.items()}
    if any(not table.index.is_unique for table in tables.values()):
        raise ValueError("Duplicate development encounter")
    common = tables["readmission"].index.intersection(tables["los"].index)
    chosen = {}
    for task, (_, positions, _) in sources.items():
        for i in positions:
            key = tables[task].index[i]
            if key in common:
                chosen.setdefault(key, len(chosen))
    raw = root / "data/raw/diabetic_data.csv"
    ids = pd.read_csv(raw, usecols=["encounter_id"]).encounter_id
    examples = read_json(root / "reports/extensions/colab_ultra/shap_case_studies.json")
    folds = sources["readmission"][0]
    fold_zero = set(folds.loc[folds.fold == 0, "encounter_id"])
    example_ids = {r["encounter_id"] for r in examples.values()}
    if not example_ids <= fold_zero:
        raise ValueError("Unexpected SHAP case outside development fold 0")
    selected = {key[0] for key in chosen} | example_ids
    records = pd.read_csv(raw, usecols=keys + DISCHARGE_RAW, skiprows=np.flatnonzero(~ids.isin(selected)) + 1,
                          dtype=str, keep_default_na=False)
    features = validate_input(records.replace({"?": np.nan}), "readmission")
    records[keys] = records[keys].astype("int64")
    records = records.set_index(keys)
    if not records.index.is_unique:
        raise ValueError("Duplicate source encounter")
    features.index = records.index
    samples["shap_values"] = {}
    for name, case in examples.items():
        row = folds[folds.encounter_id == case["encounter_id"]].iloc[0]
        if row.actual != case["true_label"]:
            raise ValueError("SHAP outcome mismatch")
        key = (row.encounter_id, row.patient_nbr)
        values = {}
        for item in case["top_contributions"]:
            encoded = item["feature"].split("__", 1)[1]
            field = max((k for k in features if encoded == k or encoded.startswith(k + "_")), key=len)
            values[field] = str(records.at[key, field] if field in records else features.at[key, field])
        samples["shap_values"][name] = values
    pairs, profiles = [], []
    for key, trace in chosen.items():
        pair = {}
        for task, (_, positions, get_case) in sources.items():
            i = int(tables[task].at[key])
            cases = samples[task]["cases"]
            if i not in positions:
                positions[i] = len(cases)
                cases.append(get_case(i))
            pair[task] = positions[i]
            cases[positions[i]]["trace"] = trace
        pairs.append(pair)
        profiles.append(records.loc[key, DISCHARGE_RAW].to_dict())
    samples["pairs"] = pairs
    # Only the local server can return an individual, allowlisted input record.
    write_json(lab / "private/trace_records.json", profiles)
    print(len(pairs), "paired development cases")


def main():
    root = Path(__file__).resolve().parents[1]
    lab = root / "artifacts/model_lab"
    delivery = root / "reports/delivery/fd45891cfdd2"
    hashes = read_json(delivery / "delivery_manifest.json")["source_artifact_sha256"]
    audit = pd.read_csv(lab / "OOF_COMPARISON.csv")
    split_path = lab / "data/patient_split.csv"
    if digest(split_path) != hashes["patient_split.csv"]:
        raise ValueError("Unexpected split")
    split = pd.read_csv(split_path)
    manifest = read_json(delivery / "manifest.json")
    ext = root / "reports/extensions"
    promoted = read_json(ext / "pretrained/452996191a04/promotion.json")["tasks"]
    pack = read_json(ext / "colab_ultra/serving_calibration_pack.json")
    results, samples, sources = {}, {}, {}
    for task, refs in audit[audit.scope == "fold_mean"].groupby("task"):
        classification = task == "readmission"
        assignment = ("classification" if classification else "regression") + "/fold_assignment.csv"
        path = lab / "data" / assignment
        if digest(path) != hashes[assignment]:
            raise ValueError("Unexpected development folds")
        folds = pd.read_csv(path)
        if folds.groupby("patient_nbr").fold.nunique().max() != 1:
            raise ValueError("Patient overlaps folds")
        results[task] = {}
        frame = development_profiles(root, folds, split, manifest["source_sha256"], task)
        web = promoted[task]["model"]
        predictions = pd.DataFrame(index=frame.index)
        scores_by_model = {}
        for model, metrics in refs.groupby("model"):
            stem = "lgbm_" + task if model == "lgbm_full" else model
            table = pd.read_csv(lab / "private/oof" / (stem + ".csv"))
            np.testing.assert_array_equal(table.row_index, np.arange(len(folds)))
            np.testing.assert_array_equal(table.fold, folds.fold)
            np.testing.assert_array_equal(table.target, frame.actual)
            predictions[model] = table.prediction
            if classification:
                scores_by_model[model] = table[["score_lt30", "score_gt30", "score_no"]]
            scores = []
            for _, part in table.groupby("fold"):
                scores.append(class_metrics(part.target, part.prediction, part.score_lt30) if classification
                              else regression_metrics(part.target, part.prediction))
            means = pd.DataFrame(scores).mean()
            for row in metrics.itertuples():
                np.testing.assert_allclose(means[row.metric], row.local, atol=1e-10, rtol=0)
            results[task][model] = {"n": len(table), **summarize(table, classification)}
            print(task, model, len(table), "verified")
        if not classification:
            predictions["dummy"] = baseline_los(frame.actual, folds.fold, delivery)
        calibration = pack["readmission_calibration"]["catboost_cpu_deployed"] if classification else None
        sample, positions, get_case = case_sample(frame, predictions, web, manifest["config"]["seed"],
                                                calibration, scores_by_model)
        samples[task] = sample
        sources[task] = (frame.assign(fold=folds.fold), positions, get_case)
    link_cases(root, lab, samples, sources)
    path = lab / f"evaluation_{delivery.name}.json"
    if not path.exists() or read_json(path) != results:
        write_json(path, results)
    (lab / f"cases_{delivery.name}.json").write_text(
        json.dumps(samples, separators=(",", ":"), allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
