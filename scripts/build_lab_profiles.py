"""Reproduce published K-Medoids searches and export aggregate development profiles only."""
import hashlib
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, silhouette_score

from patient_risk.clustering import Gower, assign, kmedoids
from patient_risk.data import ADMISSION, EXCLUDED_DISCHARGES, PRIOR, admission_features, split_patients
from patient_risk.io import digest, read_json, write_json


def profiles(frame, columns, labels, k):
    result = []
    for cluster in range(k):
        group = frame.loc[labels == cluster]
        row = {"cluster": cluster, "encounters": len(group), "patients": group.patient_nbr.nunique()}
        for field in columns:
            if field in PRIOR:
                row[field + "_mean"] = float(group[field].mean())
            else:
                modes = group[field].mode()
                row[field + "_mode"] = str(modes.iloc[0]) if len(modes) else None
        result.append(row)
    return result


def flow_table(frame, labels, rows, seed):
    counts = frame.groupby(["gender", "admission_type_id", labels], dropna=False).size()
    flows = [[sex, admission, int(cluster), int(n)] for (sex, admission, cluster), n in counts.items()]
    modes = []
    for row in rows:
        cluster = row["cluster"]
        if sum(n for _, _, c, n in flows if c == cluster) != row["encounters"]:
            raise ValueError("Flow totals differ from cluster profile")
        group = frame.loc[labels == cluster]
        modes.append({key: int(group[key[:-5]].eq(value).sum())
                      for key, value in row.items() if key.endswith("_mode") and value is not None})
    return {"seed": seed, "flows": flows, "mode_counts": modes}


def reproduce(frame, variant, columns, cfg, search, summary, flows):
    x = admission_features(frame)[columns]
    metric = Gower(log_counts=variant != "raw").fit(x)
    evaluation = x.iloc[np.random.default_rng(cfg["seed"] + 1000).choice(
        len(x), cfg["evaluation_size"], replace=False)]
    distances = metric.distance(evaluation, evaluation)
    np.fill_diagonal(distances, 0)
    solutions = {k: [] for k in summary.index}
    for seed in cfg["seeds"]:
        sample = x.iloc[np.random.default_rng(seed).choice(len(x), cfg["sample_size"], replace=False)]
        matrix = metric.distance(sample, sample)
        np.fill_diagonal(matrix, 0)
        for k, trials in solutions.items():
            ids, _ = kmedoids(matrix, k, seed, cfg["max_iter"])
            centers = sample.iloc[ids]
            labels, cost = assign(metric, evaluation, centers, cfg["batch_size"])
            score = silhouette_score(distances, labels, metric="precomputed")
            original = search.loc[(k, seed)]
            np.testing.assert_allclose([score, cost], [original.silhouette, original.evaluation_cost],
                                       rtol=0, atol=1e-12)
            trials.append((seed, labels, centers))
    output = {}
    flows[variant] = {}
    for k, trials in solutions.items():
        stability = np.zeros(len(trials))
        for a, b in combinations(range(len(trials)), 2):
            ari = adjusted_rand_score(trials[a][1], trials[b][1])
            stability[[a, b]] += ari / (len(trials) - 1)
        np.testing.assert_allclose(stability.mean(), summary.loc[k, "ari_mean"], rtol=0, atol=1e-12)
        seed, _, medoids = trials[np.argmax(stability)]
        labels, _ = assign(metric, x, medoids, cfg["batch_size"])
        output[str(k)] = {"seed": seed, "rows": profiles(frame, columns, labels, k)}
        flows[variant][str(k)] = flow_table(frame, labels, output[str(k)]["rows"], seed)
        print(variant, k, seed, "verified", flush=True)
    return output


def main():
    root = Path(__file__).resolve().parents[1]
    run = "fd45891cfdd2"
    delivery = root / "reports/delivery" / run
    base = delivery / "clustering"
    sensitivity = delivery / "cluster_sensitivity"
    manifest = read_json(delivery / "manifest.json")
    cfg = manifest["config"]
    raw = root / "data/raw/diabetic_data.csv"
    if digest(raw) != manifest["source_sha256"]:
        raise ValueError("Unexpected source data")
    lab = root / "artifacts/model_lab"
    split_path = lab / "data/patient_split.csv"
    expected = read_json(delivery / "delivery_manifest.json")["source_artifact_sha256"]["patient_split.csv"]
    ids = pd.read_csv(raw, usecols=["patient_nbr"])
    split = (pd.read_csv(split_path) if split_path.is_file()
             else split_patients(ids, cfg["seed"], cfg["test_size"]))
    if not any(hashlib.sha256(split.to_csv(index=False, lineterminator=eol).encode()).hexdigest() == expected
               for eol in ("\n", "\r\n")):
        raise ValueError("Patient assignment differs")
    patients = split.loc[split.split == "development", "patient_nbr"]
    skip = np.flatnonzero(~ids.patient_nbr.isin(patients)) + 1
    frame = pd.read_csv(raw, skiprows=skip, usecols=["patient_nbr", *ADMISSION],
                        dtype=str, keep_default_na=False, na_values=["?"])
    frame = frame.astype({field: "int64" for field in ["patient_nbr", *PRIOR]})
    if set(frame.patient_nbr) != set(patients):
        raise ValueError("Unexpected development cohort")
    result = {}
    flows = {}
    for variant in cfg["clustering"]["variants"]:
        summary = pd.read_csv(base / f"{variant}_summary.csv", index_col="k")
        search = pd.read_csv(base / f"{variant}_search.csv").set_index(["k", "seed"])
        tables = reproduce(frame, variant, ADMISSION, dict(cfg["clustering"], seed=cfg["seed"]), search, summary, flows)
        selected = read_json(base / f"{variant}_selection.json")
        reference = pd.read_csv(base / f"{variant}_profiles.csv",
            dtype={"admission_type_id_mode": str, "admission_source_id_mode": str}).query("split == 'development'")
        original = tables.pop(str(selected["k"]))
        if selected["seed"] != original["seed"]:
            raise ValueError("Selected seed differs")
        observed = pd.DataFrame(original["rows"])
        pd.testing.assert_frame_equal(observed, reference[observed.columns].reset_index(drop=True), check_dtype=False)
        result[variant] = tables
    cfg = read_json(sensitivity / "manifest.json")["config"]
    summary = pd.read_csv(sensitivity / "summary.csv").rename(columns={"ari_between_seeds": "ari_mean"})
    search = pd.read_csv(sensitivity / "search.csv")
    for variant, columns in cfg["variants"].items():
        if variant == "full":
            continue
        rows = summary[summary.variant == variant].set_index("k")
        trials = search[search.variant == variant].set_index(["k", "seed"])
        result[variant] = reproduce(frame, variant, columns, cfg, trials, rows, flows)
        if result[variant][str(cfg["k"])]["seed"] != rows.selected_seed.item():
            raise ValueError("Sensitivity seed differs")
    path = lab / f"profiles_{run}.json"
    if not path.exists() or read_json(path) != result:
        write_json(path, result)
    write_json(lab / f"cluster_flows_{run}.json", {
        "variants": flows, "excluded_discharges": sorted(EXCLUDED_DISCHARGES)})


if __name__ == "__main__":
    main()
