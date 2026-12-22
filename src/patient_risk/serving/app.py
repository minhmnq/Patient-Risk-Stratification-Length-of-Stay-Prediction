"""Local functional demo: saved-model inference, clustering, batch CSV and rule lookup."""
from __future__ import annotations

import argparse
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import sys
import threading
from urllib.parse import parse_qs, urlsplit

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from patient_risk.data import ADMISSION, DRUGS, diagnosis_group
from patient_risk.io import digest, read_json
from patient_risk.serving.explorer import explorer_stats
from patient_risk.serving.predict import DISCHARGE_RAW, model_location, validate_input

MAX_ROWS = 1000
MAX_BODY = 2 * 1024 * 1024


def json_clean(value):
    """Convert dataframe scalar types/missing values into strict JSON values."""
    return json.loads(pd.Series([value], dtype=object).to_json(orient="values", force_ascii=False))[0]


def origin_allowed(origin, port, public_origin=None):
    """Allow the local UI and one explicitly configured HTTPS sharing origin."""
    allowed = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
    if public_origin:
        parsed = urlsplit(public_origin)
        if (parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password
                and not parsed.path and not parsed.query and not parsed.fragment):
            allowed.add(public_origin)
    return origin is None or origin in allowed


class DemoService:
    def __init__(self, root: Path, base_run: str, los_extension: str):
        self.root, self.base_run, self.los_extension = root, base_run, los_extension
        self.lock = threading.RLock()
        self.models, self.model_metadata = {}, {}
        for key, task, extension in [("los_initial", "los", None), ("los_extension", "los", los_extension),
                                     ("readmission", "readmission", None)]:
            path, metadata = model_location(root, base_run, task, extension)
            self.models[key] = joblib.load(path)
            self.model_metadata[key] = metadata
        base = root / "reports" / "runs" / base_run
        summary = root / "reports" / "delivery" / base_run
        source_hashes = read_json(summary / "delivery_manifest.json")["source_artifact_sha256"]
        cluster_path = base / "clustering" / "log1p_model.joblib"
        if digest(cluster_path) != source_hashes["clustering/log1p_model.joblib"]:
            raise ValueError("Saved clustering model checksum mismatch")
        self.clustering = joblib.load(cluster_path)
        self.profiles = pd.read_csv(base / "clustering" / "log1p_profiles.csv")
        self.mapping = read_json(summary / "administrative_mapping.json")
        self.rule_tables = {level: pd.read_csv(base / "association" / f"{level}_test_rules.csv",
            dtype={"antecedent": str, "consequent": str}) for level in ["icd3", "group"]}
        self.examples = {task: pd.read_csv(root / "examples" / name, dtype=str,
                                          keep_default_na=False).to_dict("records")
                         for task, name in [("los", "admission.csv"), ("readmission", "discharge.csv")]}
        pack_path = root / "reports" / "extensions" / "colab_ultra" / "serving_calibration_pack.json"
        self.calibration_pack = read_json(pack_path) if pack_path.is_file() else {}
        self.reference_stats = self._build_reference_stats()

    def _build_reference_stats(self) -> dict | None:
        root = getattr(self, "root", None)
        if root is None:
            return None
        deliv = root / "reports" / "delivery" / self.base_run
        ext = root / "reports" / "extensions" / "colab_ultra"
        stats: dict = {"explorer": explorer_stats(root, self.base_run)}
        try:
            cf_path = deliv / "cohort_flow.csv"
            if cf_path.is_file():
                stats["cohort_flow"] = json_clean(pd.read_csv(cf_path).to_dict("records"))

            if hasattr(self, "profiles") and isinstance(self.profiles, pd.DataFrame):
                dev_prof = self.profiles[self.profiles.split == "development"].sort_values("cluster")
                cols = [c for c in [
                    "cluster", "encounters", "patients", "eligible_readmission_encounters",
                    "early_events", "early_rate", "age_mode", "gender_mode",
                    "admission_type_id_mode", "admission_source_id_mode",
                    "number_outpatient_mean", "number_emergency_mean", "number_inpatient_mean",
                ] if c in dev_prof.columns]
                stats["cluster_profiles"] = json_clean(dev_prof[cols].to_dict("records"))

            cv_path = ext / "cv_summary_all.csv"
            if cv_path.is_file():
                cv_df = pd.read_csv(cv_path)
                readm_keep = [
                    "dummy_prior", "rf_balanced_base", "catboost_cpu_deployed",
                    "lgbm_full", "catboost_gpu_d7_1200", "tabicl_topics_e8_prior_adj",
                    "tabicl_full_e8_prior_adj", "nested_ensemble",
                ]
                rm = cv_df[(cv_df.task == "readmission") & (cv_df.model.isin(readm_keep))][
                    ["model", "macro_f1_mean", "macro_f1_std", "early_ap_mean", "early_recall_oof", "early_precision_oof"]
                ].sort_values("macro_f1_mean", ascending=False)
                stats["readmission_models"] = json_clean(rm.to_dict("records"))

                lm = cv_df[cv_df.task == "los"][["model", "mae_mean", "mae_std", "rmse_mean"]].copy()
                hgb_summary = root / "reports" / "extensions" / "los" / self.los_extension / "cv_summary.csv"
                if hgb_summary.is_file():
                    hdf = pd.read_csv(hgb_summary)
                    hrow = hdf[hdf.model == "hgb_absolute_15"]
                    if not hrow.empty:
                        lm = pd.concat([lm, pd.DataFrame([{
                            "model": "hgb_extension_489de08c27f3",
                            "mae_mean": round(float(hrow.iloc[0]["mae_mean"]), 4),
                            "mae_std": round(float(hrow.iloc[0]["mae_std"]), 4),
                            "rmse_mean": round(float(hrow.iloc[0]["rmse_mean"]), 4),
                        }])], ignore_index=True)
                lm = lm.sort_values("mae_mean")
                stats["los_models"] = json_clean(lm.to_dict("records"))

            mond_path = ext / "los_mondrian_conformal.csv"
            if mond_path.is_file():
                mdf = pd.read_csv(mond_path)
                act = mdf[(mdf.model == "catboost_cpu_deployed") & (mdf.method == "mondrian_conformal_80") & (mdf.slice_type == "actual_los")]
                tot = float(act["n"].sum()) if not act.empty else 1.0
                stats["los_distribution"] = [
                    {"group": str(r["slice"]), "n": int(r["n"]), "share": round(float(r["n"]) / tot, 4)}
                    for _, r in act.iterrows()
                ]
                m_cmp = mdf[
                    (mdf.slice == "elevated_gt4_1")
                    & (mdf.model.isin(["hgb_extension_489de08c27f3", "catboost_cpu_deployed", "lgbm_full", "tabicl_full_e8"]))
                ][["model", "method", "n", "empirical_coverage", "mean_width_days"]]
                stats["mondrian_elevated"] = json_clean(m_cmp.to_dict("records"))

            fair_path = ext / "subgroup_fairness_calibration.csv"
            if fair_path.is_file():
                fdf = pd.read_csv(fair_path)
                sub_f = fdf[fdf.model == "nested_ensemble_cb_tabicl"][
                    ["subgroup_feature", "subgroup", "encounters", "patients", "early_prevalence", "early_ap", "calibrated_ece"]
                ]
                stats["subgroups"] = json_clean(sub_f.to_dict("records"))

            shap_path = ext / "shap_global_top20.csv"
            if shap_path.is_file():
                sdf = pd.read_csv(shap_path).head(10)
                stats["shap_top10"] = json_clean(sdf.to_dict("records"))

            assoc_path = ext / "association_apriori_jaccard.json"
            if assoc_path.is_file():
                ad = read_json(assoc_path)
                stats["jaccard_pairs"] = ad.get("top10_jaccard_diagnosis_pairs", [])[:8]
        except Exception:
            return stats or None
        return stats or None

    def _readmission_cal_entry(self):
        pack = getattr(self, "calibration_pack", None) or {}
        cal_map = pack.get("readmission_calibration", {})
        model_name = str(self.model_metadata.get("readmission", {}).get("model", ""))
        if model_name == "random_forest_balanced":
            return cal_map.get("rf_balanced_base")
        if model_name.startswith("catboost"):
            return cal_map.get("catboost_cpu_deployed")
        return None

    def _los_conformal_entry(self, key: str):
        pack = getattr(self, "calibration_pack", None) or {}
        los_map = pack.get("los_conformal_80", {})
        model_name = str(self.model_metadata.get(key, {}).get("model", ""))
        if model_name == "dummy":
            return los_map.get("dummy_median")
        if model_name.startswith("hgb_"):
            return los_map.get("hgb_extension_489de08c27f3")
        if model_name.startswith("catboost"):
            return los_map.get("catboost_cpu_deployed")
        return None

    @staticmethod
    def _platt_transform(raw_scores: np.ndarray, platt: dict) -> np.ndarray:
        z = float(platt["coef"]) * np.asarray(raw_scores, dtype=np.float64) + float(platt["intercept"])
        return 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))

    @staticmethod
    def _assign_risk_tier(prob: float, cutoffs: dict) -> str:
        if prob >= float(cutoffs["top_5pct_prob"]):
            return "Top 5% — Nguy cơ rất cao"
        if prob >= float(cutoffs["top_10pct_prob"]):
            return "Top 10% — Nguy cơ cao"
        if prob >= float(cutoffs["top_20pct_prob"]):
            return "Top 20% — Trung bình cao"
        return "Cơ bản (80% còn lại)"

    @staticmethod
    def _select_los_bounds(conf: dict, pred_val: float) -> tuple[float, float, float]:
        strata = conf.get("strata") or []
        for s in strata:
            max_p = s.get("max_pred")
            min_p = s.get("min_pred")
            if min_p is None and max_p is not None and pred_val < float(max_p):
                return float(s["residual_q10"]), float(s["residual_q90"]), float(s["oof_empirical_coverage"])
            if min_p is not None and max_p is not None and float(min_p) <= pred_val <= float(max_p):
                return float(s["residual_q10"]), float(s["residual_q90"]), float(s["oof_empirical_coverage"])
            if min_p is not None and max_p is None and pred_val > float(min_p):
                return float(s["residual_q10"]), float(s["residual_q90"]), float(s["oof_empirical_coverage"])
        return float(conf["residual_q10"]), float(conf["residual_q90"]), float(conf["oof_empirical_coverage"])

    def _local_readmission_explanation(self, fitted, features: pd.DataFrame, cal_entry: dict | None) -> dict | None:
        """Fast single-patient feature impact for <30 readmission (1e-10 parity between Python and JS Web Worker)."""
        if len(features) != 1:
            return None
        feature_labels = {
            "number_inpatient": "Lượt nội trú năm trước",
            "discharge_disposition_id": "Hình thức xuất viện",
            "time_in_hospital": "Số ngày nằm viện đợt này",
            "number_emergency": "Lượt cấp cứu năm trước",
            "number_outpatient": "Lượt ngoại trú năm trước",
            "number_diagnoses": "Tổng số chẩn đoán",
            "num_medications": "Số thuốc trong đợt",
            "num_lab_procedures": "Số xét nghiệm",
            "num_procedures": "Số thủ thuật",
            "age": "Nhóm tuổi",
            "diag_1_group": "Nhóm bệnh chẩn đoán chính",
            "diag_2_group": "Nhóm bệnh chẩn đoán 2",
            "diag_3_group": "Nhóm bệnh chẩn đoán 3",
            "medical_specialty": "Chuyên khoa tiếp nhận",
            "insulin": "Điều trị Insulin",
            "diabetesMed": "Dùng thuốc đái tháo đường",
            "change": "Thay đổi thuốc đái tháo đường",
            "A1Cresult": "Kết quả HbA1c",
            "max_glu_serum": "Glucose huyết thanh",
            "admission_type_id": "Loại nhập viện",
            "admission_source_id": "Nguồn tiếp nhận",
            "metformin": "Điều trị Metformin",
        }
        ref_items = [
            ("number_inpatient", 0),
            ("discharge_disposition_id", "1"),
            ("time_in_hospital", 4),
            ("number_emergency", 0),
            ("number_outpatient", 0),
            ("number_diagnoses", 7),
            ("num_medications", 15),
            ("num_lab_procedures", 43),
            ("num_procedures", 1),
            ("age", 6),
            ("diag_1_group", "Circulatory"),
            ("diag_2_group", "Circulatory"),
            ("diag_3_group", "Diabetes"),
            ("medical_specialty", "Missing"),
            ("insulin", "No"),
            ("diabetesMed", "Yes"),
            ("change", "No"),
            ("A1Cresult", "None"),
            ("max_glu_serum", "None"),
            ("admission_type_id", "1"),
            ("admission_source_id", "7"),
        ]
        try:
            classes = list(fitted.classes_)
            if "<30" not in classes:
                return None
            early_idx = classes.index("<30")
            candidate_items = [(col, ref) for col, ref in ref_items if col in features.columns]
            if not candidate_items:
                return None
            base_score = float(fitted.predict_proba(features)[0, early_idx])
            base_prob = float(self._platt_transform(np.array([base_score]), cal_entry["platt"])[0]) if cal_entry else base_score
            rows = []
            active_cols: list[tuple[int, str]] = []
            for order_idx, (col, ref) in enumerate(candidate_items):
                cur = features.iloc[0][col]
                cur_norm = "Missing" if (pd.isna(cur) or str(cur) == "Missing") else (int(cur) if col == "age" or isinstance(ref, int) else str(cur))
                if str(cur_norm) == str(ref):
                    continue
                mod = features.iloc[0].copy()
                mod[col] = np.nan if ref == "Missing" else ref
                rows.append(mod)
                active_cols.append((order_idx, col))
            method_label = (
                "Độ nhạy cục bộ trên xác suất hiệu chỉnh (so với hồ sơ tham chiếu)"
                if cal_entry
                else "Độ nhạy cục bộ trên điểm thô <30"
            )
            if not rows:
                return {"method": method_label, "unit": "prob_delta", "factors": []}
            pert_df = pd.DataFrame(rows, columns=features.columns)
            pert_scores = fitted.predict_proba(pert_df)[:, early_idx]
            pert_probs = self._platt_transform(pert_scores, cal_entry["platt"]) if cal_entry else pert_scores
            deltas = [
                (order_idx, col, float(base_prob - float(p_ref)))
                for (order_idx, col), p_ref in zip(active_cols, pert_probs)
            ]
            deltas.sort(key=lambda item: (-abs(item[2]), item[0]))
            factors = []
            for _, col, imp in deltas:
                if abs(imp) < 1e-6:
                    continue
                raw_val = features.iloc[0][col]
                if pd.isna(raw_val):
                    disp_val = "Missing"
                elif col == "age":
                    a = int(raw_val) * 10
                    disp_val = f"[{a}-{a+10})"
                else:
                    disp_val = str(json_clean(raw_val))
                factors.append({
                    "feature": col,
                    "label": feature_labels.get(col, col),
                    "value": disp_val,
                    "impact": float(imp),
                    "direction": "increase" if imp > 0 else "decrease",
                })
                if len(factors) == 6:
                    break
            return {"method": method_label, "unit": "prob_delta", "factors": factors}
        except Exception:
            return None

    def metadata(self):
        pack = getattr(self, "calibration_pack", None) or {}
        root = getattr(self, "root", None)
        reports = {"delivery": "/report"}
        if root is not None:
            if (root / "reports" / "FINAL_REPORT.html").is_file():
                reports["final"] = "/final-report"
            if (root / "reports" / "DEFENSE_SLIDES.html").is_file():
                reports["slides"] = "/slides"
        calibration = {
            "scope": pack.get("scope"),
            "readmission": self._readmission_cal_entry(),
            "los": {
                "initial": self._los_conformal_entry("los_initial"),
                "extension": self._los_conformal_entry("los_extension"),
            },
        }
        return {"base_run": self.base_run, "los_extension": self.los_extension,
            "examples": self.examples, "mapping": self.mapping, "drugs": DRUGS,
            "admission_features": ADMISSION, "discharge_features": DISCHARGE_RAW,
            "max_batch_rows": MAX_ROWS, "models": self.model_metadata,
            "calibration": calibration, "reports": reports,
            "reference_stats": getattr(self, "reference_stats", None)}

    def predict(self, task, records, model="extension"):
        if task not in {"los", "readmission"}:
            raise ValueError("Chọn chức năng los hoặc readmission.")
        if not isinstance(records, list) or not records or len(records) > MAX_ROWS or not all(isinstance(r, dict) for r in records):
            raise ValueError(f"Cần từ 1 đến {MAX_ROWS} hồ sơ hợp lệ.")
        frame = pd.DataFrame(records).replace({"?": np.nan, "": np.nan})
        features = validate_input(frame, task)
        if task == "los" and model not in {"initial", "extension"}:
            raise ValueError("Mô hình LOS không hợp lệ.")
        key = f"los_{model}" if task == "los" else "readmission"
        fitted = self.models[key]
        if list(fitted.feature_names_in_) != list(features):
            raise ValueError("Danh sách biến khác với mô hình đã học.")
        output = pd.DataFrame({"input_row": np.arange(1, len(frame)+1)})
        for column in ["encounter_id", "patient_nbr"]:
            if column in frame:
                output[column] = frame[column].where(frame[column].notna(), "").astype(str)
        local_explanation = None
        with self.lock, threadpool_limits(limits=4):
            if task == "los":
                values = np.clip(fitted.predict(features), 1, 14)
                if not np.isfinite(values).all():
                    raise ValueError("Mô hình không trả được số ngày hợp lệ.")
                output["predicted_days"] = values
                conf = self._los_conformal_entry(key)
                if conf is not None:
                    lows, highs, covs = [], [], []
                    for v in values:
                        q10, q90, cov = self._select_los_bounds(conf, float(v))
                        lows.append(float(np.clip(float(v) + q10, 1.0, 14.0)))
                        highs.append(float(np.clip(float(v) + q90, 1.0, 14.0)))
                        covs.append(cov)
                    output["interval_low_80"] = lows
                    output["interval_high_80"] = highs
                    output["interval_coverage_oof"] = covs
            else:
                scores = fitted.predict_proba(features)
                if not np.isfinite(scores).all() or not np.allclose(scores.sum(axis=1), 1):
                    raise ValueError("Điểm mô hình không hợp lệ.")
                output["predicted_readmission"] = fitted.classes_[scores.argmax(axis=1)]
                for label, name in [("<30", "score_lt30"), (">30", "score_gt30"), ("NO", "score_no")]:
                    output[name] = scores[:, list(fitted.classes_).index(label)]
                cal_entry = self._readmission_cal_entry()
                if cal_entry is not None:
                    cal_probs = self._platt_transform(output["score_lt30"].to_numpy(), cal_entry["platt"])
                    output["calibrated_prob_lt30"] = cal_probs
                    output["risk_tier"] = [self._assign_risk_tier(float(p), cal_entry["tier_cutoffs"]) for p in cal_probs]
                if len(records) == 1:
                    local_explanation = self._local_readmission_explanation(fitted, features, cal_entry)
        payload = {"task": task, "model": self.model_metadata[key], "rows": len(output),
                "predictions": json.loads(output.to_json(orient="records", force_ascii=False, double_precision=15)),
                "csv": output.to_csv(index=False)}
        if local_explanation is not None:
            payload["local_explanation"] = local_explanation
        return payload

    def batch(self, task, text, model="extension"):
        if not isinstance(text, str) or len(text.encode("utf-8")) > MAX_BODY:
            raise ValueError("Tệp CSV quá lớn hoặc không hợp lệ.")
        text = text.lstrip("\ufeff")
        header = next(csv.reader(io.StringIO(text)), [])
        if not header or any(not column.strip() for column in header) or len(header) != len(set(header)):
            raise ValueError("CSV phải có tiêu đề cột duy nhất, không để trống.")
        frame = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
        return self.predict(task, frame.to_dict("records"), model)

    def cluster(self, record):
        if not isinstance(record, dict):
            raise ValueError("Hồ sơ phải là một đối tượng dữ liệu.")
        frame = pd.DataFrame([record]).replace({"?": np.nan, "": np.nan})
        features = validate_input(frame, "los")
        model = self.clustering
        distances = model["metric"].distance(features, model["medoids"])[0]
        if not np.isfinite(distances).all():
            raise ValueError("Hồ sơ thiếu thông tin để so sánh với medoid.")
        cluster = int(distances.argmin())
        profile = self.profiles[(self.profiles.split == "development") & (self.profiles.cluster == cluster)].iloc[0].to_dict()
        medoid = model["medoids"].iloc[cluster].to_dict()
        age = int(medoid["age"]) * 10
        medoid["age"] = f"[{age}-{age+10})"
        return {"cluster": cluster, "distance": float(distances[cluster]), "distances": distances.tolist(),
                "profile": json_clean(profile), "representative": json_clean(medoid),
                "interpretation": "Nhóm hồ sơ tương tự, chưa xác lập tầng rủi ro. Tỷ lệ của cụm là thống kê lịch sử, không phải rủi ro cá nhân."}

    def rules(self, codes, level="icd3"):
        if level not in self.rule_tables or not isinstance(codes, list) or len(codes) > 3:
            raise ValueError("Dùng tối đa ba mã chẩn đoán và cấp icd3/group.")
        cleaned = [str(code).strip() for code in codes if str(code).strip()]
        mapping = [{"code": code, "group": diagnosis_group(code)} for code in cleaned]
        basket = ({str(code).split(".")[0].zfill(3) for code in cleaned if code[0].isdigit()}
                  if level == "icd3" else {row["group"] for row in mapping} - {"Other", "Missing"})
        matches = []
        for row in self.rule_tables[level].to_dict("records"):
            if set(row["antecedent"].split("|")).issubset(basket):
                row["already_recorded"] = set(row["consequent"].split("|")).issubset(basket)
                matches.append(row)
        return {"mapping": mapping, "basket": sorted(basket), "rules": json_clean(matches),
                "total_frozen_rules": len(self.rule_tables[level]), "level": level}


class DemoHTTPServer(ThreadingHTTPServer):
    daemon_threads = True


def make_handler(service, lab_models=None, base_handler=BaseHTTPRequestHandler):
    assets = Path(__file__).with_name("web")

    class Handler(base_handler):
        def log_message(self, format, *args):
            # Route/status only; never log patient form contents.
            print(f"{self.address_string()} {format % args}", flush=True)

        def send_bytes(self, status, content, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def send_json(self, status, value):
            self.send_bytes(status, json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8"),
                            "application/json; charset=utf-8")

        def do_GET(self):
            if service is None:
                return super().do_GET()
            parsed = urlsplit(self.path)
            if parsed.path in {"/", "/index.html", "/styles.css", "/app.js"}:
                name = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
                path = assets / name
                mime = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}[path.suffix]
                return self.send_bytes(200, path.read_bytes(), mime+"; charset=utf-8")
            if parsed.path == "/api/health":
                return self.send_json(200, {"ready": True, "base_run": service.base_run, "models_loaded": list(service.models)})
            if parsed.path == "/api/metadata":
                metadata = service.metadata()
                if lab_models is not None:
                    metadata["lab_live"] = True
                return self.send_json(200, metadata)
            if parsed.path == "/api/template":
                task = parse_qs(parsed.query).get("task", ["los"])[0]
                if task not in service.examples:
                    return self.send_json(400, {"error": "Loại mẫu CSV không hợp lệ."})
                text = pd.DataFrame(service.examples[task]).to_csv(index=False)
                return self.send_bytes(200, text.encode("utf-8-sig"), "text/csv; charset=utf-8")
            if parsed.path == "/report":
                path = service.root / "reports" / "delivery" / service.base_run / "index.html"
                if path.exists():
                    return self.send_bytes(200, path.read_bytes(), "text/html; charset=utf-8")
            if parsed.path == "/final-report":
                path = service.root / "reports" / "FINAL_REPORT.html"
                if path.exists():
                    return self.send_bytes(200, path.read_bytes(), "text/html; charset=utf-8")
            if parsed.path == "/slides":
                path = service.root / "reports" / "DEFENSE_SLIDES.html"
                if path.exists():
                    return self.send_bytes(200, path.read_bytes(), "text/html; charset=utf-8")
            return self.send_json(404, {"error": "Không tìm thấy trang hoặc chức năng này."})

        def do_POST(self):
            origin = self.headers.get("Origin")
            public_origin = None
            origin_file = getattr(self.server, "public_origin_file", None)
            if origin_file and origin_file.is_file():
                try:
                    public_origin = read_json(origin_file).get("public_origin")
                except (ValueError, OSError):
                    pass
            if not origin_allowed(origin, self.server.server_port, public_origin):
                return self.send_json(403, {"error": "Yêu cầu không đến từ địa chỉ ứng dụng được phép."})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > MAX_BODY:
                    return self.send_json(413, {"error": "Yêu cầu phải nhỏ hơn 2 MB."})
                if not self.headers.get("Content-Type", "").startswith("application/json"):
                    return self.send_json(415, {"error": "Dữ liệu gửi phải là JSON."})
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("Yêu cầu phải là một đối tượng JSON.")
                route = urlsplit(self.path).path
                if route == "/api/lab/case" and lab_models is not None:
                    result = lab_models.case(body.get("index"))
                elif route == "/api/lab" and lab_models is not None:
                    result = lab_models.run(body.get("task"), body.get("records"),
                                            body.get("explain") is True, body.get("view"))
                elif service is None:
                    return self.send_json(404, {"error": "Chức năng không tồn tại."})
                elif route == "/api/predict":
                    result = service.predict(body.get("task"), [body.get("record")], body.get("model", "extension"))
                elif route == "/api/batch":
                    result = service.batch(body.get("task"), body.get("csv"), body.get("model", "extension"))
                elif route == "/api/cluster":
                    result = service.cluster(body.get("record"))
                elif route == "/api/rules":
                    result = service.rules(body.get("codes", []), body.get("level", "icd3"))
                else:
                    return self.send_json(404, {"error": "Chức năng không tồn tại."})
                return self.send_json(200, result)
            except (ValueError, KeyError, TypeError, pd.errors.ParserError) as error:
                return self.send_json(400, {"error": str(error)})
            except Exception:
                return self.send_json(500, {"error": "Không xử lý được yêu cầu. Kiểm tra cửa sổ chạy ứng dụng."})

    return Handler


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--base-run", default="fd45891cfdd2")
    parser.add_argument("--los-extension", default="489de08c27f3")
    parser.add_argument("--experiment", help="Completed benchmark with approved, fitted model upgrades; requires the pretrained environment")
    parser.add_argument("--public-origin-file", type=Path, help="Explicit HTTPS sharing origin written by the tunnel launcher")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    print("Loading verified local models...", flush=True)
    service = DemoService(root, args.base_run, args.los_extension)
    if args.experiment:
        from patient_risk.serving.promoted import apply_promoted_models
        apply_promoted_models(service, root, args.experiment)
    lab_models = None
    if args.experiment and not args.public_origin_file and (root / "artifacts/model_lab/WEIGHTS_INDEX.json").is_file():
        from patient_risk.serving.lab import LabModels
        candidate = LabModels(root)
        if candidate.matches_web(service.model_metadata):
            lab_models = candidate
    server = DemoHTTPServer(("127.0.0.1", args.port), make_handler(service, lab_models))
    server.public_origin_file = args.public_origin_file.resolve() if args.public_origin_file else None
    print(f"Patient Risk demo ready: http://127.0.0.1:{server.server_port}", flush=True)
    print("Keep this window open. Press Ctrl+C to stop. No model retraining is performed.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
