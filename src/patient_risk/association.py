from __future__ import annotations

from collections import Counter
from itertools import combinations
from pathlib import Path

import pandas as pd
from mlxtend.frequent_patterns import fpgrowth
from mlxtend.preprocessing import TransactionEncoder

from .data import diagnosis_group
from .io import read_json, write_json

RULE_COLUMNS = ["antecedent", "consequent", "support_count", "support", "confidence", "lift"]


def transactions(frame, level):
    output, empty = [], 0
    for row in frame[["diag_1", "diag_2", "diag_3"]].itertuples(index=False, name=None):
        if level == "group":
            basket = {diagnosis_group(v) for v in row} - {"Other", "Missing"}
        elif level == "icd3":
            basket = {str(v).split(".")[0].zfill(3) for v in row
                      if pd.notna(v) and str(v) and str(v)[0].isdigit()}
        else:
            raise ValueError(f"Unknown transaction level: {level}")
        if basket:
            output.append(frozenset(basket))
        else:
            empty += 1
    return output, empty


def item_counts(baskets):
    counts = Counter()
    for basket in baskets:
        for length in range(1, len(basket) + 1):
            for subset in combinations(sorted(basket), length):
                counts[frozenset(subset)] += 1
    return counts


def score_rule(a, b, counts, total):
    union, left, right = counts[a | b], counts[a], counts[b]
    return {"antecedent": "|".join(sorted(a)), "consequent": "|".join(sorted(b)),
            "support_count": union, "support": union / total if total else None,
            "confidence": union / left if left else None,
            "lift": union * total / (left * right) if left and right else None}


def develop_rules(development, config, output: Path):
    folder = output / "association"
    folder.mkdir(parents=True, exist_ok=True)
    c = config["association"]
    for level in c["levels"]:
        baskets, empty = transactions(development, level)
        counts = item_counts(baskets)
        if baskets:
            encoder = TransactionEncoder()
            matrix = pd.DataFrame(encoder.fit_transform(baskets), columns=encoder.columns_)
            frequent = fpgrowth(matrix, min_support=c["min_support"], use_colnames=True, max_len=3)
        else:
            frequent = pd.DataFrame(columns=["support", "itemsets"])
        records, candidates = [], []
        for row in frequent.itertuples(index=False):
            items = row.itemsets
            count = counts[items]
            if abs(row.support - count / len(baskets)) > 1e-12:
                raise ValueError("FP-Growth support disagrees with independent exact counts")
            records.append({"items": "|".join(sorted(items)), "length": len(items),
                            "support_count": count, "support": row.support})
            for length in range(1, len(items)):
                for a in combinations(sorted(items), length):
                    a = frozenset(a)
                    candidates.append(score_rule(a, items-a, counts, len(baskets)))
        pd.DataFrame(records, columns=["items", "length", "support_count", "support"]).to_csv(
            folder / f"{level}_itemsets.csv", index=False)
        pd.DataFrame(candidates, columns=RULE_COLUMNS).to_csv(folder / f"{level}_candidates.csv", index=False)
        rules = [r for r in candidates if r["confidence"] >= c["min_confidence"] and r["lift"] > c["min_lift"]]
        write_json(folder / f"{level}_frozen_rules.json", rules)
        pd.DataFrame(rules, columns=RULE_COLUMNS).to_csv(folder / f"{level}_development_rules.csv", index=False)
        write_json(folder / f"{level}_development_summary.json", {
            "eligible_transactions": len(baskets), "empty_transactions": empty,
            "basket_sizes": dict(Counter(map(len, baskets))),
            "frequent_by_length": dict(Counter(r["length"] for r in records)),
            "candidate_rules": len(candidates), "passing_rules": len(rules),
            "passes_confidence": sum(r["confidence"] >= c["min_confidence"] for r in candidates),
            "passes_lift": sum(r["lift"] > c["min_lift"] for r in candidates),
            "thresholds": c,
        })
        print(f"association/{level}: {len(baskets)} transactions, {len(candidates)} candidates, {len(rules)} passing", flush=True)


def evaluate_rules(test, config, output: Path):
    folder = output / "association"
    for level in config["association"]["levels"]:
        rules = read_json(folder / f"{level}_frozen_rules.json")
        baskets, empty = transactions(test, level)
        counts = item_counts(baskets)
        results = [score_rule(frozenset(r["antecedent"].split("|")), frozenset(r["consequent"].split("|")),
                              counts, len(baskets)) for r in rules]
        pd.DataFrame(results, columns=RULE_COLUMNS).to_csv(folder / f"{level}_test_rules.csv", index=False)
        write_json(folder / f"{level}_test_summary.json", {"eligible_transactions": len(baskets),
            "empty_transactions": empty, "frozen_rules_evaluated": len(rules),
            "basket_sizes": dict(Counter(map(len, baskets))), "test_rules_mined": False})
