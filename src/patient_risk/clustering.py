from __future__ import annotations

from itertools import combinations
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, silhouette_score

from .data import PRIOR, admission_features, readmission_mask
from .io import read_json, write_json


class Gower:
    """Admission-only Gower. Missing pairs omitted; unknown strings are nominal levels."""
    def __init__(self, log_counts=False):
        self.log_counts = log_counts

    def fit(self, frame):
        self.specs = []
        for column in frame:
            if frame[column].nunique(dropna=True) <= 1:
                continue
            if column == "age" or column in PRIOR:
                values = frame[column].to_numpy(dtype=float)
                if self.log_counts and column in PRIOR:
                    values = np.log1p(values)
                low, high = (0.0, 9.0) if column == "age" else (np.nanmin(values), np.nanmax(values))
                if high > low:
                    self.specs.append((column, "numeric", float(low), float(high)))
            else:
                self.specs.append((column, "nominal", None, None))
        return self

    def distance(self, left, right):
        total = np.zeros((len(left), len(right)), dtype=np.float64)
        weights = np.zeros_like(total)
        for column, kind, low, high in self.specs:
            valid = left[column].notna().to_numpy()[:, None] & right[column].notna().to_numpy()[None, :]
            if kind == "numeric":
                a, b = left[column].to_numpy(dtype=float), right[column].to_numpy(dtype=float)
                if self.log_counts and column in PRIOR:
                    a, b = np.log1p(a), np.log1p(b)
                a, b = np.clip((a - low) / (high - low), 0, 1), np.clip((b - low) / (high - low), 0, 1)
                distance = np.abs(a[:, None] - b[None, :])
            else:
                a = left[column].astype(object).fillna("__missing__").to_numpy(dtype=str)
                b = right[column].astype(object).fillna("__missing__").to_numpy(dtype=str)
                distance = (a[:, None] != b[None, :]).astype(float)
            total += np.where(valid, distance, 0)
            weights += valid
        return np.divide(total, weights, out=np.full_like(total, np.nan), where=weights > 0)


def kmedoids(distance, k, seed, max_iter=100):
    """Alternating assignment/within-cluster medoid updates (not PAM swaps)."""
    distance = np.asarray(distance)
    n = len(distance)
    if distance.shape != (n, n) or not np.isfinite(distance).all():
        raise ValueError("K-Medoids needs a finite square distance matrix")
    if not 1 <= k <= n or not np.allclose(distance, distance.T) or not np.allclose(np.diag(distance), 0):
        raise ValueError("Invalid distance matrix or k")
    rng = np.random.default_rng(seed)
    medoids = [int(rng.integers(n))]
    for _ in range(1, k):
        weights = distance[:, medoids].min(axis=1) ** 2
        weights[medoids] = 0
        available = np.setdiff1d(np.arange(n), medoids)
        chosen = rng.choice(n, p=weights / weights.sum()) if weights.sum() else rng.choice(available)
        medoids.append(int(chosen))
    medoids = np.array(medoids)
    for iteration in range(max_iter):
        labels = distance[:, medoids].argmin(axis=1)
        labels[medoids] = np.arange(k)  # Resolve zero-distance duplicate ties without empty training clusters.
        new = medoids.copy()
        for cluster in range(k):
            members = np.flatnonzero(labels == cluster)
            costs = distance[np.ix_(members, members)].sum(axis=1)
            current_cost = distance[medoids[cluster], members].sum()
            if costs.min() < current_cost - 1e-12:
                new[cluster] = members[costs.argmin()]
        if np.array_equal(new, medoids):
            break
        medoids = new
    return medoids, {"iterations": iteration + 1,
                     "objective": float(distance[:, medoids].min(axis=1).mean())}


def assign(metric, frame, medoids, batch_size):
    labels = []
    costs = []
    for start in range(0, len(frame), batch_size):
        distances = metric.distance(frame.iloc[start:start + batch_size], medoids)
        if not np.isfinite(distances).all():
            raise ValueError("Admission pair lacks comparable information")
        labels.append(distances.argmin(axis=1))
        costs.append(distances.min(axis=1))
    return np.concatenate(labels), float(np.concatenate(costs).mean())


def develop_clusters(development, config, output: Path):
    folder = output / "clustering"
    folder.mkdir(parents=True, exist_ok=True)
    c = config["clustering"]
    frame = admission_features(development).reset_index(drop=True)
    evaluation_indices = np.random.default_rng(config["seed"] + 1000).choice(
        len(frame), min(c["evaluation_size"], len(frame)), replace=False)
    evaluation = frame.iloc[evaluation_indices]
    development.iloc[evaluation_indices][["encounter_id", "patient_nbr"]].to_csv(
        folder / "evaluation_sample.csv", index=False)
    for variant in c["variants"]:
        if (folder / f"{variant}_selection.json").exists():
            continue
        metric = Gower(log_counts=variant == "log1p").fit(frame)
        evaluation_distance = metric.distance(evaluation, evaluation)
        np.fill_diagonal(evaluation_distance, 0)
        rows, solutions, labels_by_k = [], {}, {}
        for seed in c["seeds"]:
            indices = np.random.default_rng(seed).choice(len(frame), min(c["sample_size"], len(frame)), replace=False)
            sample = frame.iloc[indices]
            distance = metric.distance(sample, sample)
            np.fill_diagonal(distance, 0)
            for k in c["k_values"]:
                medoid_indices, details = kmedoids(distance, k, seed, c["max_iter"])
                medoids = sample.iloc[medoid_indices].copy()
                labels, cost = assign(metric, evaluation, medoids, c["batch_size"])
                sizes = np.bincount(labels, minlength=k)
                silhouette = float(silhouette_score(evaluation_distance, labels, metric="precomputed")) if 1 < len(np.unique(labels)) < len(labels) else -1.0
                row = {"variant": variant, "k": k, "seed": seed, "silhouette": silhouette,
                       "min_cluster_fraction": float(sizes.min() / len(labels)), "evaluation_cost": cost, **details}
                rows.append(row)
                labels_by_k.setdefault(k, []).append(labels)
                solutions[(k, seed)] = (medoids, indices[medoid_indices])
                print(f"clustering: {row}", flush=True)
        results = pd.DataFrame(rows)
        results.to_csv(folder / f"{variant}_search.csv", index=False)
        selection_rows = []
        for k, labels_list in labels_by_k.items():
            subset = results[results.k == k]
            ari = [adjusted_rand_score(a, b) for a, b in combinations(labels_list, 2)]
            selection_rows.append({"k": k, "silhouette_mean": float(subset.silhouette.mean()),
                "silhouette_std": float(subset.silhouette.std(ddof=1)), "ari_mean": float(np.mean(ari)),
                "min_cluster_fraction": float(subset.min_cluster_fraction.min())})
        summary = pd.DataFrame(selection_rows)
        acceptable = summary[(summary.ari_mean >= c["minimum_mean_ari"]) &
                             (summary.min_cluster_fraction >= c["minimum_cluster_fraction"])]
        fallback = acceptable.empty
        eligible = summary if fallback else acceptable
        selected_k = int(eligible.sort_values(["silhouette_mean", "k"], ascending=[False, True]).iloc[0].k)
        summary.to_csv(folder / f"{variant}_summary.csv", index=False)
        labels_list = labels_by_k[selected_k]
        stability = [np.mean([adjusted_rand_score(a, b) for j, b in enumerate(labels_list) if i != j])
                     for i, a in enumerate(labels_list)]
        selected_seed = c["seeds"][int(np.argmax(stability))]
        medoids, medoid_positions = solutions[(selected_k, selected_seed)]
        joblib.dump({"metric": metric, "medoids": medoids}, folder / f"{variant}_model.joblib")
        development.iloc[medoid_positions][["encounter_id", "patient_nbr", *frame.columns]].to_csv(
            folder / f"{variant}_medoids.csv", index=False)
        write_json(folder / f"{variant}_selection.json", {"k": selected_k, "seed": selected_seed,
                   "fallback_no_stable_solution": fallback,
                   "selection": "mean silhouette among stable, non-tiny solutions; representative seed by ARI",
                   "gower_ranges": metric.specs, "no_outcomes_used": True})


def profile_clusters(development, test, config, output: Path):
    folder = output / "clustering"
    for variant in config["clustering"]["variants"]:
        model = joblib.load(folder / f"{variant}_model.joblib")
        rows, rates = [], {}
        for split, frame in [("development", development), ("test", test)]:
            labels, cost = assign(model["metric"], admission_features(frame), model["medoids"],
                                  config["clustering"]["batch_size"])
            assigned = frame.copy()
            assigned["cluster"] = labels
            assigned[["encounter_id", "patient_nbr", "cluster"]].to_csv(
                folder / f"{variant}_{split}_assignments.csv.gz", index=False, compression="gzip")
            rates[split] = {}
            for cluster in range(len(model["medoids"])):
                subset = assigned[assigned.cluster == cluster]
                eligible = subset[readmission_mask(subset)]
                events = int((eligible.readmitted == "<30").sum())
                rate = events / len(eligible) if len(eligible) else None
                rates[split][cluster] = rate
                row = {"variant": variant, "split": split, "cluster": cluster,
                       "encounters": len(subset), "patients": subset.patient_nbr.nunique(),
                       "eligible_readmission_encounters": len(eligible), "early_events": events,
                       "early_rate": rate, "mean_assignment_cost_all_clusters": cost}
                for col in ["age", "gender", "race", "admission_type_id", "admission_source_id"]:
                    modes = subset[col].mode()
                    row[col + "_mode"] = str(modes.iloc[0]) if len(modes) else None
                for col in PRIOR:
                    row[col + "_mean"] = float(subset[col].mean()) if len(subset) else None
                rows.append(row)
            # Full categorical distribution to avoid hiding variation behind modal profiles.
            profiles = []
            for col in ["age", "gender", "race", "admission_type_id", "admission_source_id"]:
                table = assigned.groupby(["cluster", col], dropna=False).size().reset_index(name="n")
                table["fraction"] = table.n / table.groupby("cluster").n.transform("sum")
                for record in table.to_dict("records"):
                    profiles.append({"cluster": record["cluster"], "feature": col,
                                     "level": str(record[col]), "n": record["n"], "fraction": record["fraction"]})
            pd.DataFrame(profiles).to_csv(folder / f"{variant}_{split}_categorical_profiles.csv", index=False)
        pd.DataFrame(rows).to_csv(folder / f"{variant}_profiles.csv", index=False)
        valid = all(value is not None for side in rates.values() for value in side.values())
        order = {split: sorted(side, key=lambda key: (side[key], key)) for split, side in rates.items()} if valid else {}
        write_json(folder / f"{variant}_risk_order.json", {"orders": order,
            "same_order": bool(valid and order["development"] == order["test"]),
            "interpretation": "Descriptive ranking only; matching order does not establish clinical utility."})
