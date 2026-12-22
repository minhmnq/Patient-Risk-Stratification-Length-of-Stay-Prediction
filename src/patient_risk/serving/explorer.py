"""Aggregate data for both the Python demo and the offline web export."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path


def _distributions(source: Path, delivery: Path) -> dict:
    if not source.is_file():
        return {}
    manifest = json.loads((delivery / "manifest.json").read_bytes())
    with source.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["source_sha256"]:
            return {}

    fields = ("age", "gender", "race", "admission_type_id", "time_in_hospital",
              "A1Cresult", "max_glu_serum", "diabetesMed")
    counts = {field: Counter() for field in fields}
    visits = Counter()
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        columns = next(reader)
        patient = columns.index("patient_nbr")
        counters = [(columns.index(key), counts[key]) for key in fields]
        for row in reader:
            visits[row[patient]] += 1
            for index, counter in counters:
                counter[row[index]] += 1
    # Same upper group as fig1_source_distributions in generate_report_figures.py.
    counts["visits_per_patient"] = Counter(str(n) if n < 16 else "16+" for n in visits.values())
    return counts


def _rows(path, text=()):
    def convert(key, value):
        if key in text or key.endswith("_mode"):
            return value
        return int(value) if value.isdecimal() else float(value)

    with path.open(encoding="utf-8-sig", newline="") as stream:
        return [{key: convert(key, value) for key, value in row.items()} for row in csv.DictReader(stream)]


def _lab_artifact(root, name):
    path = root / "artifacts/model_lab" / name
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        return {}


def _cluster_lab(root, delivery):
    base = delivery / "clustering"
    sensitivity = delivery / "cluster_sensitivity"
    config = json.loads((delivery / "manifest.json").read_bytes())["config"]["clustering"]
    profiles = _lab_artifact(root, f"profiles_{delivery.name}.json")
    aggregate = _lab_artifact(root, f"cluster_flows_{delivery.name}.json")
    variants = {}
    for variant in config["variants"]:
        selected = json.loads((base / f"{variant}_selection.json").read_bytes())
        scores = _rows(base / f"{variant}_summary.csv")
        rows = _rows(base / f"{variant}_profiles.csv", {"variant", "split"})
        for score in scores:
            if score["k"] == selected["k"]:
                score["profile"] = {"seed": selected["seed"], "published": True,
                                    "rows": [r for r in rows if r["split"] == "development"]}
                score["rates"] = {}
                for split in ("development", "test"):
                    path = sensitivity / f"original_{variant}_{split}_rates.csv"
                    score["rates"][split] = _rows(path) if path.is_file() else [
                        {"cluster": r["cluster"], "events": r["early_events"],
                         "eligible_encounters": r["eligible_readmission_encounters"], "risk": r["early_rate"]}
                        for r in rows if r["split"] == split]
            else:
                score["profile"] = profiles.get(variant, {}).get(str(score["k"]))
        variants[variant] = {"scores": scores, "selected": selected["k"],
                             "fallback": selected["fallback_no_stable_solution"],
                             "fields": [r[0] for r in selected["gower_ranges"]]}

    if (sensitivity / "summary.csv").is_file():
        cfg = json.loads((sensitivity / "manifest.json").read_bytes())["config"]
        nmi_path = sensitivity / "feature_associations.csv"
        associations = _rows(nmi_path, {"variant", "feature"}) if nmi_path.is_file() else []
        for row in _rows(sensitivity / "summary.csv", {"variant"}):
            name = row["variant"]
            nmi = {r["feature"]: r["normalized_mutual_information"] for r in associations
                   if r["variant"] == name}
            if name == "full":
                for score in variants["log1p"]["scores"]:
                    if score["k"] == row["k"]:
                        score["nmi"] = nmi
                continue
            row["nmi"] = nmi
            rates_path = sensitivity / f"{name}_development_rates.csv"
            if rates_path.is_file():
                row["rates"] = {"development": _rows(rates_path)}
            row["ari_mean"] = row.pop("ari_between_seeds")
            row["min_cluster_fraction"] = row.pop("minimum_cluster_fraction")
            row["profile"] = profiles.get(name, {}).get(str(row["k"]))
            variants[name] = {"scores": [row], "fields": cfg["variants"][name],
                              "evaluation_size": cfg["evaluation_size"], "seeds": cfg["seeds"]}
    for name, variant in variants.items():
        for score in variant["scores"]:
            profile = score.get("profile")
            table = aggregate.get("variants", {}).get(name, {}).get(str(score["k"]))
            if not profile or not table or profile["seed"] != table["seed"]:
                continue
            totals = Counter()
            for _, _, cluster, count in table["flows"]:
                totals[cluster] += count
            if totals == {r["cluster"]: r["encounters"] for r in profile["rows"]}:
                profile["flows"] = table["flows"]
                for row in profile["rows"]:
                    row["mode_counts"] = table["mode_counts"][row["cluster"]]
    return {"variants": variants, "config": config,
            "excluded_discharges": aggregate.get("excluded_discharges", [])}


def _association_lab(delivery):
    base = delivery / "association"
    levels = {}
    for level in ("icd3", "group"):
        summary = json.loads((base / f"{level}_development_summary.json").read_bytes())
        test = json.loads((base / f"{level}_test_summary.json").read_bytes())
        labels = {"antecedent", "consequent"}
        candidates = _rows(base / f"{level}_candidates.csv", labels)
        frozen = _rows(base / f"{level}_test_rules.csv", labels)
        if len(candidates) != summary["candidate_rules"] or len(frozen) != test["frozen_rules_evaluated"]:
            raise ValueError("Incomplete association report")
        levels[level] = {"summary": summary, "candidates": candidates,
                         "test_total": test["eligible_transactions"], "frozen": frozen}
    if (base / "group_itemsets.csv").is_file():
        levels["group"]["counts"] = {r["items"]: r["support_count"]
                                    for r in _rows(base / "group_itemsets.csv", {"items"}) if r["length"] == 1}
    return levels


def explorer_stats(root: Path, base_run: str) -> dict | None:
    delivery = root / "reports" / "delivery" / base_run
    try:
        quality = json.loads((delivery / "quality.json").read_bytes())
        outliers = json.loads((delivery / "outliers.json").read_bytes())
        with (delivery / "missingness_by_cohort.csv").open(encoding="utf-8-sig", newline="") as stream:
            missing = {}
            for row in csv.DictReader(stream):
                if row["cohort"] == "admission":
                    missing.setdefault(row["split"], {})[row["feature"]] = int(row["missing_count"])
    except (OSError, ValueError, KeyError, csv.Error):
        return None

    try:
        distributions = _distributions(root / "data/raw/diabetic_data.csv", delivery)
    except (OSError, ValueError, KeyError, IndexError, csv.Error):
        distributions = {}
    result = {"quality": quality, "outliers": outliers, "missing": missing, "distributions": distributions}
    try:
        result["clustering"] = _cluster_lab(root, delivery)
    except (OSError, ValueError, KeyError, csv.Error):
        result["clustering"] = None
    try:
        result["association"] = _association_lab(delivery)
    except (OSError, ValueError, KeyError, csv.Error):
        result["association"] = None
    result["evaluation"] = _lab_artifact(root, f"cases_{delivery.name}.json") or None
    ultra = root / "reports/extensions/colab_ultra"
    try:
        cases = json.loads((ultra / "shap_case_studies.json").read_bytes())
        result["shap"] = {
            "global": _rows(ultra / "shap_global_top20.csv", {"feature"}),
            "cases": {key: {field: row[field] for field in (
                "true_label", "predicted_label", "early30_score", "top_contributions")}
                for key, row in cases.items()},
        }
    except (OSError, ValueError, KeyError, csv.Error):
        result["shap"] = None
    try:
        info = json.loads((delivery / "permutation_metadata.json").read_bytes())
        result["permutation"] = {
            "rows": _rows(delivery / "permutation_importance.csv", {"feature"}),
            **{k: info[k] for k in ("model", "validation_fold", "sample_encounters", "repeats")},
        }
    except (OSError, ValueError, KeyError, csv.Error):
        result["permutation"] = None
    pairs = ultra / "association_apriori_jaccard.json"
    if pairs.is_file():
        try:
            result["jaccard"] = json.loads(pairs.read_bytes())["top10_jaccard_diagnosis_pairs"]
        except (OSError, ValueError, KeyError):
            pass
    return result
