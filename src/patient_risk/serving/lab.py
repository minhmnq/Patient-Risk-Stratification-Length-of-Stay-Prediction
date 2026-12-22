"""Local, read-only multi-model inference for the Model Lab."""
import threading

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from patient_risk.data import ADMISSION, LABELS
from patient_risk.io import digest, read_json
from patient_risk.serving.predict import DISCHARGE_RAW, validate_input


def _input_field(encoded, columns):
    column = encoded.split("__", 1)[-1]
    return max((k for k in columns if column == k or column.startswith(k + "_")), key=len)


class LabModels:
    def __init__(self, root):
        self.root = root
        self.index = read_json(root / "artifacts/model_lab/WEIGHTS_INDEX.json")
        self.cache = {}
        self.lock = threading.Lock()
        self.records = None

    def case(self, index):
        if self.records is None:
            self.records = read_json(self.root / "artifacts/model_lab/private/trace_records.json")
        if type(index) is not int or not 0 <= index < len(self.records):
            raise ValueError("Lượt khám không hợp lệ.")
        record = self.records[index]
        return {field: record[field] for field in DISCHARGE_RAW}

    def matches_web(self, models):
        site = self.index["site/metadata"]
        path = self.root / site["path"]
        if digest(path) != site["sha256"]:
            return False
        published = read_json(path)["metadata"]["models"]
        return all(models.get(task, {}).get("model_sha256") == published[task]["model_sha256"]
                   for task in ("readmission", "los_extension"))

    def _load(self, key):
        if key not in self.cache:
            entry = self.index[key]
            path = self.root / entry["path"]
            if digest(path) != entry["sha256"]:
                raise ValueError("Sai checksum mô hình " + key)
            self.cache[key] = joblib.load(path)
        return self.cache[key]

    def run(self, task, records, explain=False, view=None):
        if task not in ("los", "readmission") or not isinstance(records, list) or not 1 <= len(records) <= 2:
            raise ValueError("Cần một hoặc hai hồ sơ cùng bài toán.")
        cls = task == "readmission"
        if view not in (None, "dt", "rf") or (view and explain) or (view == "dt" and not cls):
            raise ValueError("Chế độ xem không hỗ trợ cho bài toán này.")
        forest = "random_forest_balanced" if cls else "random_forest"
        selected = {"dt": "decision_tree", "rf": forest}.get(view)
        fields = DISCHARGE_RAW if cls else ADMISSION
        if any(not isinstance(row, dict) or set(row) != set(fields) for row in records):
            raise ValueError("Hồ sơ không khớp thời điểm dự đoán.")
        x = validate_input(pd.DataFrame(records).replace({"?": np.nan, "": np.nan}), task)
        prefix = "pipeline/classification/" if cls else "pipeline/regression/"
        result = {}
        with self.lock, threadpool_limits(limits=2):
            for key in self.index:
                if not key.startswith(prefix):
                    continue
                name = key.split("/")[-1]
                if selected and name != selected:
                    continue
                if explain and not name.startswith("catboost_"):
                    continue
                pipe = self._load(key)
                if list(pipe.feature_names_in_) != list(x):
                    raise ValueError("Sai thứ tự thuộc tính " + name)
                if explain:
                    return self._tree_shap(pipe, x.tail(1), cls, name)
                if selected:
                    return self._inspect(pipe, x.tail(1), cls, view)
                if cls:
                    order = [list(pipe.classes_).index(label) for label in LABELS]
                    probs = pipe.predict_proba(x)[:, order]
                    result[name] = [{"value": float(p[0]), "label": LABELS[p.argmax()]} for p in probs]
                else:
                    result[name] = [{"value": float(v)} for v in np.clip(pipe.predict(x), 1, 14)]
                if name == forest:
                    result[name][-1]["trees"] = len(pipe[-1].estimators_)
        if not result:
            raise ValueError("Chưa có mô hình cho bài toán này.")
        return result

    @staticmethod
    def _inspect(pipe, x, cls, view):
        prep, model = pipe[:-1], pipe[-1]
        matrix = prep.transform(x)
        if not cls:
            days = np.array([tree.predict(matrix)[0] for tree in model.estimators_])
            return {"days": days.round(6).tolist(), "mean": float(days.mean())}
        labels = model.classes_.tolist()
        if view == "rf":
            # Tree columns are encoded indices in the parent forest's class order.
            scores = np.array([tree.predict_proba(matrix)[0] for tree in model.estimators_])
            return {"labels": labels, "scores": scores.round(6).tolist(),
                    "winners": scores.argmax(axis=1).tolist(), "mean": scores.mean(axis=0).tolist()}
        tree = model.tree_
        features = prep.get_feature_names_out()
        visited = set(model.decision_path(matrix).indices)
        path = []
        node = 0
        while tree.children_left[node] != tree.children_right[node]:
            index = tree.feature[node]
            encoded = features[index]
            field = _input_field(encoded, x.columns)
            left = tree.children_left[node] in visited
            path.append({"node": int(node), "field": field,
                         "category": encoded.split("__", 1)[1][len(field) + 1:],
                         "value": float(matrix[0, index]), "threshold": float(tree.threshold[node]),
                         "left": left})
            node = tree.children_left[node] if left else tree.children_right[node]
        return {"labels": labels, "path": path, "leaf": int(node),
                "scores": model.predict_proba(matrix)[0].tolist()}

    @staticmethod
    def _tree_shap(pipe, x, cls, name):
        from catboost import Pool

        prep, model = pipe.steps[0][1], pipe.steps[-1][1]
        matrix = prep.transform(x)
        values = model.get_feature_importance(Pool(matrix), type="ShapValues", thread_count=2)[0]
        raw = model.predict(matrix, prediction_type="RawFormulaVal", thread_count=2)[0]
        if cls:
            idx = list(model.classes_).index("<30")
            values, raw = values[idx], raw[idx]
        if not np.isclose(values.sum(), raw, atol=1e-7, rtol=0):
            raise ValueError("Tổng SHAP không khớp đầu ra CatBoost.")
        by_field, importance = {}, {}
        weights = model.get_feature_importance(type="PredictionValuesChange", thread_count=2)
        for encoded, value, weight in zip(prep.get_feature_names_out(), values[:-1], weights, strict=True):
            field = _input_field(encoded, x.columns)
            by_field[field] = by_field.get(field, 0.0) + float(value)
            importance[field] = importance.get(field, 0.0) + float(weight)
        return {"model": name, "base": float(values[-1]), "raw": float(raw),
                "groups": {k: str(x.iloc[0][k]) for k in x if k.endswith("_group")},
                "impacts": by_field, "importance": importance}
