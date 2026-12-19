"""Export the verified fitted models to a self-contained static web application.

No fitting or patient CSV is included in the published artifact. The export is
checked against the Python service by check_shared_web.mjs before publication.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
from html import escape
import json
from pathlib import Path
import shutil
import struct
import tempfile

import numpy as np
import pandas as pd

from patient_risk.serving.app import DemoService, json_clean
from patient_risk.data import COUNTS, EXCLUDED_DISCHARGES, PRIOR


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")), encoding="utf-8")


def export_model(pipeline, folder, name):
    prep = pipeline.named_steps["preprocess"]
    number, category = prep.named_transformers_["number"], prep.named_transformers_["category"]
    spec = {"numeric": prep.transformers_[0][2], "categorical": prep.transformers_[1][2],
            "medians": number.named_steps["impute"].statistics_.tolist(),
            "categories": [x.tolist() for x in category.named_steps["onehot"].categories_],
            "features": list(pipeline.feature_names_in_)}
    model = pipeline.named_steps["model"]
    payload = bytearray()
    if hasattr(model, "constant_"):
        spec.update(kind="constant", constant=float(model.constant_.ravel()[0]))
        return spec
    roots = []
    if hasattr(model, "_predictors"):
        spec.update(kind="hist_gradient_boosting", stride=32,
                    baseline=float(model._baseline_prediction.ravel()[0]))
        for iteration in model._predictors:
            assert len(iteration) == 1, "Only scalar LOS regression is supported"
            tree = iteration[0].nodes
            assert not tree["is_categorical"].any(), "Expected one-hot encoded numeric splits"
            roots.append(len(payload) // spec["stride"])
            for node in tree:
                payload.extend(struct.pack("<iIIIdd", -1 if node["is_leaf"] else int(node["feature_idx"]),
                    int(node["left"]), int(node["right"]), int(node["missing_go_to_left"]),
                    float(node["num_threshold"]), float(node["value"])))
    elif type(model).__name__ in {"CatBoostRegressor", "CatBoostClassifier"}:
        with tempfile.TemporaryDirectory(dir=folder.parent) as temporary:
            exported = Path(temporary) / "catboost.json"
            model.save_model(str(exported), format="json")
            tree_model = json.loads(exported.read_text(encoding="utf-8"))
        if tree_model["features_info"].get("categorical_features"):
            raise ValueError("Shared CatBoost export requires the fitted numeric/one-hot pipeline")
        classes = model.classes_.tolist() if type(model).__name__ == "CatBoostClassifier" else []
        spec.update(kind="catboost", classes=classes, outputs=len(classes) or 1,
                    scale=float(tree_model["scale_and_bias"][0]), bias=tree_model["scale_and_bias"][1], trees=[])
        for tree in tree_model["oblivious_trees"]:
            splits = tree.get("splits") or []
            if any(split["split_type"] != "FloatFeature" for split in splits):
                raise ValueError("Unsupported CatBoost split; never silently approximate CTR/categorical splits")
            leaves = tree["leaf_values"]
            if len(leaves) != (2**len(splits))*spec["outputs"]:
                raise ValueError("Unexpected CatBoost leaf dimensions")
            spec["trees"].append({"features": [split["float_feature_index"] for split in splits],
                "borders": [split["border"] for split in splits], "offset": len(payload)//8})
            payload.extend(np.asarray(leaves, dtype="<f8").tobytes())
    else:
        assert type(model).__name__ == "RandomForestClassifier"
        spec.update(kind="random_forest", stride=48, classes=model.classes_.tolist())
        assert len(spec["classes"]) == 3
        for estimator in model.estimators_:
            tree = estimator.tree_
            roots.append(len(payload) // spec["stride"])
            for index in range(tree.node_count):
                value = tree.value[index, 0]
                value = value / value.sum()
                payload.extend(struct.pack("<iIIIdddd", int(tree.feature[index]),
                    max(0, int(tree.children_left[index])), max(0, int(tree.children_right[index])),
                    0, float(tree.threshold[index]), *value.tolist()))
    compressed = gzip.compress(bytes(payload), mtime=0)
    filename = f"{name}.bin.gz"
    (folder / filename).write_bytes(compressed)
    spec.update(roots=roots, file=filename, bytes=len(compressed),
                sha256=hashlib.sha256(compressed).hexdigest())
    return spec


def build(root: Path, checkout: Path, experiment_id=None):
    checkout.mkdir(parents=True, exist_ok=True)
    public = checkout / "public"
    public.mkdir(exist_ok=True)
    (checkout / ".openai").mkdir(exist_ok=True)
    shutil.copyfile(root / "deploy/shared/hosting.json", checkout / ".openai/hosting.json")
    (checkout / ".gitignore").write_text("dist/\nnode_modules/\n", encoding="utf-8")
    (checkout / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    service = DemoService(root, "fd45891cfdd2", "489de08c27f3")
    if experiment_id:
        from patient_risk.serving.promoted import apply_promoted_models
        loaded = apply_promoted_models(service, root, experiment_id)
        print("Verified model upgrades:", loaded, flush=True)
    spec = {"format": 1, "metadata": service.metadata(), "counts": COUNTS, "prior": PRIOR,
            "excluded_discharges": sorted(EXCLUDED_DISCHARGES),
            "models": {name: export_model(model, public, name) for name, model in service.models.items()},
            "cluster": {"specs": service.clustering["metric"].specs,
                        "log_counts": service.clustering["metric"].log_counts,
                        "medoids": json_clean(service.clustering["medoids"].to_dict("records")),
                        "profiles": json_clean(service.profiles[service.profiles.split == "development"].to_dict("records"))},
            "rules": {level: json_clean(table.to_dict("records")) for level, table in service.rule_tables.items()}}
    write_json(public / "models.json", spec)
    # Browser inference uses the same UI; the Python UI and endpoints remain usable.
    assets = root / "src/patient_risk/serving/web"
    html = (assets / "index.html").read_text(encoding="utf-8")
    html = html.replace('<script src="/app.js" defer></script>',
        '<script>window.PATIENT_RISK_SHARED=true;</script><script src="/app.js" defer></script>')
    html = html.replace('href="/final-report"', 'href="/final-report.html"')
    html = html.replace('href="/slides"', 'href="/slides.html"')
    html = html.replace('href="/report"', 'href="/report.html"')
    html = html.replace("Đang kết nối mô hình…", "Đang tải ứng dụng…")
    html = html.replace("Kết quả được tính từ mô hình Python đã lưu.",
                        "Kết quả được tính từ mô hình đã học, ngay trong trình duyệt của bạn.")
    html = html.replace("Hồ sơ được xử lý cục bộ trên máy chủ demo và không lưu trữ.",
        "Hồ sơ và CSV được xử lý ngay trong trình duyệt, không gửi lên máy chủ và không lưu lại.")
    html = html.replace("Hồ sơ được xử lý trên máy chủ chạy demo và không được lưu thành hồ sơ.",
        "Hồ sơ và CSV được xử lý ngay trong trình duyệt, không gửi lên máy chủ và không lưu lại.")
    (public / "index.html").write_text(html, encoding="utf-8")
    js = (assets / "app.js").read_text(encoding="utf-8")
    js = js.replace("async function api(path, body) {", "async function api(path, body) {\n"
                    "  if(window.PATIENT_RISK_SHARED) return (await import('/client.mjs')).api(path,body);")
    js = js.replace("const response=await fetch('/api/template?task='+task);if(!response.ok)throw new Error('Không tải được mẫu CSV.');download(await response.text(),",
                    "const template=await (await import('/client.mjs')).template(task);download(template,")
    js = js.replace("Mô hình chưa sẵn sàng. Kiểm tra cửa sổ chạy ứng dụng.", "Ứng dụng chưa tải xong. Vui lòng tải lại trang.")
    js = js.replace("Mô hình đã nạp · sẵn sàng", "Sẵn sàng · xử lý trên trình duyệt")
    error_line = next(line for line in js.splitlines() if "target.textContent=(local?" in line)
    js = js.replace(error_line, "    target.textContent='Chưa tải được ứng dụng. Kiểm tra kết nối mạng rồi tải lại trang. Chi tiết: '+error.message;")
    js = js.replace("Chưa kết nối được máy chủ", "Chưa tải được ứng dụng")
    (public / "app.js").write_text(js, encoding="utf-8")
    shutil.copyfile(assets / "styles.css", public / "styles.css")
    for source in (root / "src/patient_risk/serving/shared").glob("*.mjs"):
        shutil.copyfile(source, public / source.name)
    report = (root / "reports/delivery/fd45891cfdd2/index.html").read_text(encoding="utf-8")
    if experiment_id:
        promotion = json.loads((root / f"reports/extensions/pretrained/{experiment_id}/promotion.json").read_text(encoding="utf-8"))
        rows = []
        for task, selected in promotion["tasks"].items():
            if not selected.get("approved"):
                continue
            label = "LOS · MAE (ngày)" if task == "los" else "Tái nhập viện · Macro-F1"
            rows.append(f"<tr><td>{label}</td><td>{escape(selected['model'])}</td>"
                        f"<td>{selected['current_cv_mean']:.4f}</td><td>{selected['candidate_cv_mean']:.4f}</td></tr>")
        banner = ('<section style="margin:24px;padding:24px;border:2px solid #237b9f;border-radius:12px">'
            '<h2>Cập nhật mô hình đang dùng trên web</h2>'
            f'<p>Lượt mở rộng <code>{experiment_id}</code>, CV 5 fold theo bệnh nhân trên development.</p>'
            '<table><thead><tr><th>Bài toán / chỉ số</th><th>Mô hình hiện tại</th><th>CV trước</th><th>CV mới</th></tr></thead><tbody>'
            + ''.join(rows) + '</tbody></table>'
            '<p>Các bảng test phía dưới thuộc lượt nghiên cứu ban đầu. Các mô hình mới chưa có kiểm chứng test độc lập mới; điểm lớp chưa phải xác suất lâm sàng đã hiệu chỉnh.</p></section>')
        report = report.replace('<body>', '<body>'+banner, 1)
    (public / "report.html").write_text(report, encoding="utf-8")
    final_report_src = root / "reports/FINAL_REPORT.html"
    if final_report_src.is_file():
        shutil.copyfile(final_report_src, public / "final-report.html")
    slides_src = root / "reports/DEFENSE_SLIDES.html"
    if slides_src.is_file():
        shutil.copyfile(slides_src, public / "slides.html")
    (checkout / "build.mjs").write_text(
        "import {cpSync,mkdirSync} from 'node:fs';\n"
        "mkdirSync('dist',{recursive:true});cpSync('public','dist',{recursive:true});\n", encoding="utf-8")
    total = sum(p.stat().st_size for p in public.iterdir())
    print(f"Exported 3 verified models; public assets {total / 1024**2:.2f} MiB; no training CSV.")
    print(f"Site checkout: {checkout}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, default=Path(".delivery-cache/patient-risk-site"))
    parser.add_argument("--experiment", help="Explicit completed benchmark with approved, fitted upgrades")
    args = parser.parse_args()
    build(Path(__file__).resolve().parents[1], args.checkout.resolve(), args.experiment)
