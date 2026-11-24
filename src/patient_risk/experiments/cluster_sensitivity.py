"""Fixed-k admission clustering sensitivity and descriptive patient-bootstrap rates."""
from __future__ import annotations

import argparse
import hashlib
from itertools import combinations
import json
import os
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_score

from patient_risk.clustering import Gower, assign, kmedoids
from patient_risk.data import ADMISSION, load_data, readmission_mask
from patient_risk.experiments.los import development_data
from patient_risk.io import digest, read_json, write_json


def bootstrap_rates(patients, clusters, events, k, seed=42, repeats=500):
    """Resample whole patients jointly across clusters; encounter-weighted risks."""
    patients, clusters, events = np.asarray(patients), np.asarray(clusters), np.asarray(events)
    if not isinstance(k, (int, np.integer)) or k < 1 or not isinstance(repeats, (int, np.integer)) or repeats < 1:
        raise ValueError("k and repeats must be positive integers")
    if not (len(patients) == len(clusters) == len(events)) or len(patients) == 0:
        raise ValueError("Expected equally sized, nonempty cohort arrays")
    if not np.isin(events, [0, 1]).all() or not np.isin(clusters, np.arange(k)).all():
        raise ValueError("Invalid events or cluster indices")
    events, clusters = events.astype(int), clusters.astype(int)
    unique, inverse = np.unique(patients, return_inverse=True)
    denominators = np.zeros((len(unique), k), dtype=np.int64)
    numerators = np.zeros_like(denominators)
    np.add.at(denominators, (inverse, clusters), 1)
    np.add.at(numerators, (inverse, clusters), events)
    d, n = denominators.sum(axis=0), numerators.sum(axis=0)
    rates = np.divide(n, d, out=np.full(k, np.nan), where=d > 0)
    rng = np.random.default_rng(seed)
    sampled = np.full((repeats, k), np.nan)
    for repeat in range(repeats):
        weights = np.bincount(rng.integers(len(unique), size=len(unique)), minlength=len(unique))
        dd, nn = weights @ denominators, weights @ numerators
        sampled[repeat] = np.divide(nn, dd, out=np.full(k, np.nan), where=dd > 0)
    rows, contrasts = [], []
    for cluster in range(k):
        values = sampled[:, cluster]
        values = values[np.isfinite(values)]
        ci = np.quantile(values, [.025, .975]) if len(values) else [np.nan, np.nan]
        rows.append({"cluster": cluster, "eligible_encounters": int(d[cluster]), "events": int(n[cluster]),
            "patients_in_cluster": int((denominators[:, cluster] > 0).sum()),
            "risk": float(rates[cluster]), "lower_95": float(ci[0]), "upper_95": float(ci[1]),
            "bootstrap_repeats_used": len(values)})
    for a, b in combinations(range(k), 2):
        difference = sampled[:, a] - sampled[:, b]
        difference = difference[np.isfinite(difference)]
        ci = np.quantile(difference, [.025, .975]) if len(difference) else [np.nan, np.nan]
        contrasts.append({"cluster_a": a, "cluster_b": b, "risk_difference_a_minus_b": float(rates[a]-rates[b]),
            "lower_95": float(ci[0]), "upper_95": float(ci[1]), "bootstrap_repeats_used": len(difference)})
    return pd.DataFrame(rows), pd.DataFrame(contrasts)


def rate_tables(frame, labels, k, config):
    eligible = readmission_mask(frame).to_numpy()
    return bootstrap_rates(frame.patient_nbr.to_numpy()[eligible], np.asarray(labels)[eligible],
        (frame.readmitted.to_numpy()[eligible] == "<30").astype(int), k,
        config["seed"], config["bootstrap_repeats"])


def sensitivity(root: Path, base_id: str, config: dict):
    import re
    if not re.fullmatch(r"[a-f0-9]{12}", base_id):
        raise ValueError("Invalid initial run ID")
    if config["k"] != 3 or len(config["seeds"]) < 2:
        raise ValueError("Sensitivity protocol fixes k=3 and requires at least two seeds")
    if "full" not in config["variants"] or config["variants"]["full"] != ADMISSION:
        raise ValueError("Protocol requires the original full admission feature reference")
    for name, columns in config["variants"].items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or len(columns) != len(set(columns)):
            raise ValueError("Invalid variant definition")
        if not set(columns).issubset(ADMISSION) or not columns:
            raise ValueError("Only admission features are allowed")
    base = root / "reports" / "runs" / base_id
    frame, x, _ = development_data(root, base)
    identity = {"base_run": base_id, "base_manifest_sha256": digest(base / "manifest.json"),
        "code_sha256": digest(Path(__file__)), "development_loader_sha256": digest(Path(__file__).with_name("los.py")),
        "config": config, "development_encounters": len(frame), "development_patients": int(frame.patient_nbr.nunique()),
        "scope": "fixed k and feature ablations on development; descriptive intervals for original frozen test clusters"}
    extension_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:12]
    output = root / "reports" / "extensions" / "clustering" / extension_id
    artifacts = root / "artifacts" / "cluster_sensitivity" / extension_id
    output.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)
    write_json(output / "manifest.json", {"extension_id": extension_id, **identity})
    write_json(output / "status.json", {"state": "running"})
    evaluation_indices = np.random.default_rng(config["seed"]+1000).choice(len(x), min(config["evaluation_size"], len(x)), replace=False)
    rows, summary, models, evaluation_labels = [], [], {}, {}
    k = config["k"]
    print(f"Clustering sensitivity {extension_id}: {len(frame)} development encounters", flush=True)
    # All assignments/representative seeds are fixed without accessing readmission outcomes.
    for variant, columns in config["variants"].items():
        metric = Gower(log_counts=True).fit(x[columns])
        evaluation = x.iloc[evaluation_indices][columns]
        eval_distance = metric.distance(evaluation, evaluation)
        np.fill_diagonal(eval_distance, 0)
        labels_list, medoids_list = [], []
        for seed in config["seeds"]:
            indices = np.random.default_rng(seed).choice(len(x), min(config["sample_size"], len(x)), replace=False)
            sample = x.iloc[indices][columns]
            distance = metric.distance(sample, sample)
            np.fill_diagonal(distance, 0)
            medoid_indices, details = kmedoids(distance, k, seed, config["max_iter"])
            medoids = sample.iloc[medoid_indices].copy()
            labels, cost = assign(metric, evaluation, medoids, config["batch_size"])
            silhouette = float(silhouette_score(eval_distance, labels, metric="precomputed")) if len(np.unique(labels)) > 1 else -1.
            sizes = np.bincount(labels, minlength=k)
            row = {"variant": variant, "seed": seed, "k": k, "silhouette": silhouette,
                "minimum_cluster_fraction": float(sizes.min()/len(labels)), "evaluation_cost": cost, **details}
            rows.append(row)
            labels_list.append(labels)
            medoids_list.append(medoids)
            print(row, flush=True)
        pairwise = [adjusted_rand_score(a, b) for a, b in combinations(labels_list, 2)]
        stability = [np.mean([adjusted_rand_score(a, b) for j, b in enumerate(labels_list) if i != j]) for i, a in enumerate(labels_list)]
        representative = int(np.argmax(stability))
        medoids = medoids_list[representative]
        selected_seed = config["seeds"][representative]
        models[variant] = {"metric": metric, "medoids": medoids, "features": columns}
        evaluation_labels[variant] = labels_list[representative]
        joblib.dump(models[variant], artifacts / f"{variant}.joblib")
        subset = pd.DataFrame(rows).query("variant == @variant")
        summary.append({"variant": variant, "features": len(columns), "k": k, "selected_seed": selected_seed,
            "silhouette_mean": float(subset.silhouette.mean()), "silhouette_std": float(subset.silhouette.std()),
            "ari_between_seeds": float(np.mean(pairwise)), "minimum_cluster_fraction": float(subset.minimum_cluster_fraction.min())})
    pd.DataFrame(rows).to_csv(output / "search.csv", index=False)
    write_json(output / "frozen_unsupervised.json", {"features": config["variants"], "k": k,
        "selected_seeds": {row["variant"]: row["selected_seed"] for row in summary},
        "models_sha256": {name: digest(artifacts / f"{name}.joblib") for name in models},
        "outcomes_used_for_choice": False, "test_used_for_choice": False})
    association_rows = []
    for row in summary:
        variant = row["variant"]
        row["ari_vs_full"] = float(adjusted_rand_score(evaluation_labels["full"], evaluation_labels[variant]))
        model = models[variant]
        labels, _ = assign(model["metric"], x[model["features"]], model["medoids"], config["batch_size"])
        for column in ["gender", "race", "admission_type_id", "admission_source_id"]:
            association_rows.append({"variant": variant, "feature": column,
                "normalized_mutual_information": float(normalized_mutual_info_score(frame[column].fillna("Missing").astype(str), labels))})
        rates, contrasts = rate_tables(frame, labels, k, config)
        rates.to_csv(output / f"{variant}_development_rates.csv", index=False)
        contrasts.to_csv(output / f"{variant}_development_contrasts.csv", index=False)
    pd.DataFrame(summary).to_csv(output / "summary.csv", index=False)
    pd.DataFrame(association_rows).to_csv(output / "feature_associations.csv", index=False)
    # Check the unchanged full-feature configuration against the initial k=3 search.
    original = pd.read_csv(base / "clustering" / "log1p_search.csv").query("k == 3").sort_values("seed")
    current = pd.DataFrame(rows).query("variant == 'full'").sort_values("seed")
    if len(current) == len(original) and config["sample_size"] == 2000 and config["evaluation_size"] == 2000:
        if not np.allclose(current.silhouette, original.silhouette, atol=1e-12):
            raise ValueError("Full-feature replication differs from original clustering search")
    # Add uncertainty to original already-fixed profiles; no new model/test selection.
    source = load_data(root / "data" / "raw" / "diabetic_data.csv")
    evidence = read_json(root / "reports" / "delivery" / base_id / "delivery_manifest.json")["source_artifact_sha256"]
    for variant in ["raw", "log1p"]:
        original_k = read_json(base / "clustering" / f"{variant}_selection.json")["k"]
        for split in ["development", "test"]:
            path = base / "clustering" / f"{variant}_{split}_assignments.csv.gz"
            if digest(path) != evidence[f"clustering/{path.name}"]:
                raise ValueError("Original cluster assignments have changed")
            assignments = pd.read_csv(path)
            assigned = assignments.merge(source, on=["encounter_id", "patient_nbr"], validate="one_to_one")
            if len(assigned) != len(assignments):
                raise ValueError("Cluster assignment coverage mismatch")
            rates, contrasts = rate_tables(assigned, assigned.cluster.to_numpy(), original_k, config)
            rates.to_csv(output / f"original_{variant}_{split}_rates.csv", index=False)
            contrasts.to_csv(output / f"original_{variant}_{split}_contrasts.csv", index=False)
    os.environ.setdefault("MPLCONFIGDIR", str(root / ".delivery-cache" / "matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    stable = pd.DataFrame(summary)
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.barh(stable.variant.iloc[::-1], stable.ari_between_seeds.iloc[::-1], color="#237b9f")
    ax.set(xlabel="Mean ARI between seeds", xlim=(0, 1), title="Fixed k=3: development cluster stability")
    fig.tight_layout()
    fig.savefig(output / "stability.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    risks = pd.read_csv(output / "original_log1p_test_rates.csv")
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.errorbar(risks.cluster, 100*risks.risk, yerr=[100*(risks.risk-risks.lower_95), 100*(risks.upper_95-risks.risk)],
                fmt="o", capsize=5, color="#237b9f")
    ax.set(xticks=risks.cluster, xlabel="Original frozen log1p cluster", ylabel="Early readmission (%)",
           title="Test risk: pointwise patient-bootstrap 95% intervals")
    fig.tight_layout()
    fig.savefig(output / "original_test_risks.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    from patient_risk.reporting import markdown_table
    report = f'''# Độ nhạy phân cụm và bất định của tỷ lệ tái nhập viện

Extension `{extension_id}`, dựa trên run `{base_id}`. Các thí nghiệm bỏ biến chỉ dùng development; k=3, mẫu 2.000 và ba seed được cố định trước. Các seed và mẫu dùng cùng quy tắc với lượt đầu, biến đếm dùng log1p.

## Cấu trúc khi bỏ biến

{markdown_table(pd.DataFrame(summary))}

![Độ ổn định](stability.png)

ARI giữa các seed cho biết độ ổn định khi thay mẫu và khởi tạo. ARI so với full đo mức thay đổi phân nhóm khi bỏ biến. Không so sánh Silhouette giữa các tập biến như cùng một thước đo chất lượng vì chính không gian khoảng cách đã thay đổi. Seed đại diện chọn bằng ARI, không dùng kết cục. Lượt full được đối chiếu tái lập với tìm kiếm k=3 ban đầu.

## Liên hệ giữa cụm và biến mô tả

{markdown_table(pd.DataFrame(association_rows))}

Normalized mutual information (NMI) đo liên hệ giữa nhãn cụm và biến, không kiểm định quan hệ nhân quả hoặc tính công bằng. Bỏ một biến khỏi đầu vào không đảm bảo mất mọi liên hệ vì các biến khác có thể tương quan với nó. Không lựa chọn biến thể theo tỷ lệ tái nhập viện.

## Khoảng tin cậy cho các cụm gốc đã cố định

{markdown_table(risks)}

![Tỷ lệ trên test](original_test_risks.png)

Chênh lệch từng cặp trên test, theo thứ tự cluster_a trừ cluster_b:

{markdown_table(pd.read_csv(output / "original_log1p_test_contrasts.csv"))}

Lấy mẫu lại toàn bộ bệnh nhân, giữ các lượt và các cụm của người đó với cùng trọng số. Chỉ số vẫn tính theo lượt đủ điều kiện tái nhập viện. Dùng {config['bootstrap_repeats']} lần bootstrap, khoảng percentile 95%. Đây là khoảng theo từng tỷ lệ/từng cặp, chưa hiệu chỉnh nhiều so sánh và không bao gồm bất định do học lại medoid. Không dùng việc khoảng chênh lệch chứa 0 để kết luận hai rủi ro tương đương.

Các bảng mới bổ sung bất định cho phân nhóm test đã được xem trong lượt đầu; không phải đánh giá test độc lập mới. Các biến thể bỏ biến không được áp lên test trong thực nghiệm này. Cụm có thể ổn định về cấu trúc nhưng chưa tạo phân tầng rủi ro có ích; kết luận phải dựa vào quy mô chênh lệch và bất định, không chỉ Silhouette hoặc ARI.
'''
    (output / "REPORT.md").write_text(report, encoding="utf-8")
    write_json(output / "status.json", {"state": "complete", "new_cluster_test_evaluation": False,
        "original_fixed_test_profiles_bootstrapped": True})
    (root / "reports" / "extensions" / "CLUSTER_LATEST.txt").write_text(extension_id+"\n", encoding="utf-8")
    print(f"Sensitivity complete: {output}", flush=True)
    return output


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-run", required=True)
    parser.add_argument("--config", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    sensitivity(root, args.base_run, read_json(args.config or root / "configs" / "cluster_sensitivity.json"))


if __name__ == "__main__":
    main()
