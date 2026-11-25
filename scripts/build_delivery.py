"""Build a portable review package from one completed, frozen experiment."""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

from cohort_audit import write_cohort_audit
from development_comparisons import build_comparisons
from delivery_analysis import (copy_summary, diagnostics, explain_on_development,
                               plot_diagnostics, resolve_extension, verify_run)
from patient_risk.io import digest, read_json, write_json


def write_discussion(destination: Path):
    import pandas as pd
    from patient_risk.reporting import markdown_table
    selected = read_json(destination / "classification" / "selection.json")["model"]
    importance = pd.read_csv(destination / "permutation_importance.csv")
    subgroups = pd.read_csv(destination / "classification_subgroups.csv", dtype={"group": str})
    subgroups = subgroups[(subgroups.model == selected) & subgroups.feature.isin(["age", "prior_inpatient"])]
    los = pd.read_csv(destination / "regression_subgroups.csv", dtype={"group": str})
    los = los[los.feature == "actual_los"]
    cls = pd.read_csv(destination / "classification" / "test_metrics.csv")
    reg = pd.read_csv(destination / "regression" / "test_metrics.csv")
    run_id = read_json(destination / "manifest.json")["run_id"]
    best = cls[cls.selected_by_cv].iloc[0]
    base = cls[cls.model == "dummy"].iloc[0]
    text = f'''# Phân tích bổ sung và hướng dẫn trình bày

Run gốc: `{run_id}`. Phần này sử dụng kết quả đã cố định và không chọn lại mô hình theo test. Bảng tổng hợp và biểu đồ nằm cùng thư mục, có thể đọc mà không cần huấn luyện lại.

## 1. Mạch trình bày theo CRISP-DM

**Business understanding.** Bệnh viện có hai câu hỏi ở hai thời điểm khác nhau: số ngày nằm viện lúc tiếp nhận và trạng thái tái nhập viện lúc xuất viện. Phân cụm mô tả hồ sơ đầu vào, luật kết hợp mô tả bệnh được ghi cùng lượt. Đơn vị phân tích là lượt, đơn vị chia tập là bệnh nhân.

**Data understanding.** Nguồn UCI có 101.766 lượt của 71.518 người. Phải trình bày giới hạn chọn mẫu 1–14 ngày, nhiều lượt của một người, dữ liệu thiếu và ý nghĩa `None` ở xét nghiệm. Kiểm tra hai mã định danh và từ điển mã trước khi mã hóa.

**Data preparation.** Có một bảng gán bệnh nhân development/test dùng chung, lọc cohort riêng sau đó. Đầu vào LOS chỉ gồm tám biến nhập viện. Không dùng chẩn đoán khi chưa có thời điểm ghi. Bộ biến đổi học trong phần train của từng fold.

**Modeling.** Baseline giúp xác định giá trị gia tăng. Các mô hình bắt buộc là Decision Tree/Random Forest cho phân lớp, Ridge/Random Forest cho hồi quy. Phân cụm dùng Gower + K-Medoids trên mẫu; luật dùng FP-Growth hai cấp chẩn đoán. Ngân sách tìm kiếm giới hạn để đáp ứng một tuần.

**Evaluation.** Dùng cùng 5 fold bệnh nhân trong từng bài toán; chọn bằng Macro-F1 hoặc MAE. Chốt trước khi xem test. Phân biệt trung bình fold với chỉ số OOF gộp. Khoảng tin cậy bootstrap theo bệnh nhân phản ánh phụ thuộc lượt trong cùng người ở mức chỉ số tổng thể.

**Delivery.** Mã nguồn, cấu hình, khóa phiên bản, notebook đã chạy, báo cáo, bảng, biểu đồ và checksum nằm trong gói bàn giao. Các kết quả lâm sàng chỉ là giả thuyết trên dữ liệu lịch sử.

## 2. Bằng chứng về dự báo tái nhập viện

Mô hình `{selected}` được chọn trên development. Macro-F1 test là **{best.macro_f1:.4f}**, so với **{base.macro_f1:.4f}** của dummy. AP lớp sớm là **{best.early_ap:.4f}**, mốc prevalence là **{base.early_ap:.4f}**. AP phản ánh chất lượng xếp hạng, còn precision/recall của nhãn cứng phản ánh quyết định argmax hiện tại. Không thể thay thế các chỉ số này bằng accuracy rồi kết luận nhận diện lớp hiếm tốt.

### Biến mà mô hình phụ thuộc trên development validation

Học lại đúng cấu hình đã chọn bằng bốn fold development; hoán vị biến trên mẫu tối đa 4.000 lượt của fold còn lại, ba lần lặp. Đây là mô tả sau khi chọn cấu hình bằng CV, không phải ước lượng chất lượng độc lập mới. Tập test không tham gia phép học/hoán vị này. Hoán vị ở cấp biến gốc, gồm cả các mức danh mục trước one-hot.

{markdown_table(importance.head(12))}

![Permutation importance](figures/permutation_importance.png)

Giảm F1 âm hoặc gần 0 có thể do nhiễu lấy mẫu, biến ít hữu ích với mô hình này hoặc thông tin trùng với biến khác. SD qua ba hoán vị chỉ mô tả độ dao động, không phải khoảng tin cậy. Biến quan trọng không chứng minh nguyên nhân tái nhập viện. Không dùng kết quả này để loại biến rồi chọn lại trên test.

### Phân tích lỗi theo nhóm của mô hình cố định

{markdown_table(subgroups[["feature", "group", "encounters", "patients", "early_events", "macro_f1", "early_precision", "early_recall", "small_group"]])}

![Recall theo tiền sử](figures/early_recall_subgroups.png)

Các bảng đầy đủ còn có giới tính, chủng tộc và loại nhập viện. `small_group=True` nghĩa là ít hơn 100 lượt, không phải kiểm định thống kê. Chưa có khoảng tin cậy theo nhóm và chưa điều chỉnh các khác biệt đồng thời giữa nhóm. Không kết luận công bằng hay bất công chỉ từ chênh lệch điểm này. Một người có thể có nhiều lượt, thậm chí thuộc nhiều nhóm tuổi hoặc tiền sử.

## 3. Vì sao cần báo cáo cả kết quả LOS kém baseline

{markdown_table(reg)}

{markdown_table(los[["model", "group", "encounters", "mae", "rmse", "mae_minus_baseline"]])}

Dummy dự báo trung vị phù hợp với mục tiêu MAE. Ridge và Random Forest trong lượt này tối ưu sai số bình phương, nên có thể cải thiện RMSE mà không cải thiện MAE. Tám biến nhập viện cũng thiếu thông tin mức độ nặng và diễn tiến bệnh. Đây là các giải thích hợp lý cho kết quả, chưa tách được đóng góp riêng của mỗi yếu tố.

Các nhóm LOS thực tế chỉ phục vụ phân tích lỗi, không làm đặc trưng. Không thêm số xét nghiệm hoặc thuốc cuối đợt để giảm sai số của mô hình nhập viện. Nếu mở rộng, có thể thử hồi quy trung vị trên development; test cũ đã được xem nên phải mô tả rõ lịch sử phát triển và giới hạn kiểm chứng.

## 4. Cụm ổn định không đồng nghĩa tầng rủi ro hữu ích

Biểu diễn `log1p` có ARI cao hơn qua các mẫu. Tuy nhiên tỷ lệ tái nhập viện giữa các cụm vẫn gần nhau và thứ tự không lặp lại hoàn toàn trên test. ARI đo mức nhất quán của phân nhóm, Silhouette đo hình học theo khoảng cách đã chọn, còn khả năng phân tầng rủi ro cần thêm bằng chứng kết cục. Chúng trả lời các câu hỏi khác nhau.

Đặc trưng danh nghĩa có thể tạo mức khác biệt lớn hơn các chênh lệch nhỏ của biến đếm sau min–max. Cần trình bày cả hồ sơ nhân khẩu học và hành chính của cụm để tránh đặt tên y khoa quá mức. Số bệnh nhân của các cụm có thể chồng lấp; chỉ tổng số lượt mới cộng trực tiếp được.

## 5. Ý nghĩa của kết quả luật kết hợp

Ở cấp nhóm bệnh, không có luật đạt toàn bộ ngưỡng. Ở cấp mã chi tiết, 411 → 414 lặp lại trên test. Độ chi tiết của biểu diễn có ảnh hưởng: hai mã này cùng thuộc tuần hoàn nên trở thành một phần tử khi tạo tập nhóm rộng. Support phải dùng đúng số giỏ không rỗng của từng cấp, kể cả giỏ chỉ có một phần tử.

Luật mô tả các mã được ghi cùng lượt trong ba trường công bố. Dữ liệu không chứa toàn bộ bệnh đi kèm và không chứng minh trình tự bệnh hoặc nhân quả. Cần đọc lift cùng support count; lift cao đơn lẻ không đủ để suy ra ý nghĩa lâm sàng.

## 6. Gợi ý bố cục thuyết trình

1. Câu hỏi nghiên cứu và hai thời điểm dự báo.
2. Nguồn dữ liệu, thiếu dữ liệu, lượt lặp và chia theo người.
3. Tiền xử lý, danh sách biến và các biện pháp chống rò rỉ.
4. Gower/K-Medoids và kết quả độ ổn định.
5. FP-Growth: không có luật cấp nhóm và luật chi tiết được kiểm chứng.
6. Phân lớp: baseline, CV, test, confusion matrix, precision/recall/AP.
7. LOS: MAE/RMSE, baseline thắng và lỗi ở lượt dài.
8. Biến quan trọng, các nhóm dễ sai và giới hạn.
9. Kết luận có bằng chứng và cách chạy lại.

## 7. Nguồn phương pháp

- [UCI Diabetes 130-US Hospitals](https://doi.org/10.24432/C5230J).
- [Strack và cộng sự](https://pmc.ncbi.nlm.nih.gov/articles/PMC3996476/).
- [scikit-learn: grouped cross-validation](https://scikit-learn.org/stable/modules/cross_validation.html).
- [scikit-learn: permutation importance](https://scikit-learn.org/stable/modules/permutation_importance.html).
- [mlxtend: FP-Growth](https://rasbt.github.io/mlxtend/user_guide/frequent_patterns/fpgrowth/).
'''
    comparisons = pd.read_csv(destination / "development_comparisons.csv")
    text += "\n## Đối chứng bổ sung trên năm fold phát triển\n\n"
    text += "Cây quyết định dùng cùng các lượt để so trọng số lớp. Với cả cây và Ridge, `separate` giữ ba số lượt tiền sử, còn `sum` thay chúng bằng tổng.\n\n"
    text += markdown_table(comparisons.loc[comparisons.task.eq("classification"),
        ["class_weight", "prior_features", "macro_f1_mean", "macro_f1_std", "early_ap_mean"]])
    text += "\n\n" + markdown_table(comparisons.loc[comparisons.task.eq("regression"),
        ["model", "prior_features", "mae_mean", "mae_std", "rmse_mean"]]) + "\n\n"
    text += "Xem [kết quả từng fold](development_comparison_folds.csv), [số người và số lượt theo điều kiện lọc](cohort_audit.csv) và [tỷ lệ thiếu theo từng mẫu số](missingness_by_cohort.csv).\n"
    (destination / "DISCUSSION.md").write_text(text, encoding="utf-8")
    if (destination / "los_extension" / "manifest.json").exists():
        extension_summary = pd.read_csv(destination / "los_extension" / "cv_summary.csv")
        appendix = f'''

## 8. Phần phát triển tiếp: LOS tối ưu MAE

{markdown_table(extension_summary)}

Phần này được thực hiện sau lượt test gốc, chỉ dùng development và đúng các fold đã lưu. Cải thiện MAE đi cùng RMSE cao hơn; chưa có điểm test cho mô hình mở rộng. Xem [báo cáo riêng](los_extension/REPORT.md). Mô hình gốc và kết quả kiểm chứng ban đầu không được thay thế bằng kết quả CV mới.
'''
        with (destination / "DISCUSSION.md").open("a", encoding="utf-8") as stream:
            stream.write(appendix)


def package(root: Path, destination: Path, run_id: str):
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    target = dist / f"patient-risk-{run_id}.zip"
    paths = [root / name for name in ["README.md", "đặc tả.md", "pyproject.toml", ".gitignore",
              "requirements-lock.txt", "requirements-notebooks-lock.txt", "requirements-pretrained-lock.txt"]]
    paths.extend((root / "reports").glob("*.md"))
    paths.extend(root.glob("start_demo.cmd"))
    for directory in ["src", "configs", "scripts", "tests", "docs", "examples", "deploy/shared", "tasks"]:
        paths.extend(p for p in (root / directory).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    paths.extend((root / "notebooks").glob("*.ipynb"))
    # README and the standalone notebooks cite both the current and historical studies.
    for directory in [destination.parent, root / "reports/extensions", root / "reports/demo"]:
        paths.extend(p for p in directory.rglob("*") if p.is_file()
                     and p.suffix in {".csv", ".html", ".json", ".md", ".png", ".txt"})
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(paths)):
            archive.write(path, path.relative_to(root).as_posix())
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise ValueError("Archive CRC verification failed")
        for name in archive.namelist():
            if name.startswith("/") or ".." in Path(name).parts or name.startswith((".venv/", ".git/")):
                raise ValueError("Unexpected archive member")
    (target.with_suffix(".zip.sha256")).write_text(digest(target) + "  " + target.name + "\n", encoding="ascii")
    return target


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--execute-notebooks", action="store_true")
    parser.add_argument("--tables-only", action="store_true",
                        help="Write cohort and paired CV tables to the full run without packaging notebooks")
    parser.add_argument("--los-extension", help="Include a development-only LOS refinement in the review package")
    parser.add_argument("--cluster-extension", help="Include fixed-k clustering sensitivity and descriptive intervals")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    run = verify_run(root, args.run_id)
    if args.tables_only:
        from patient_risk.data import load_data
        data = load_data(root / "data" / "raw" / "diabetic_data.csv")
        write_cohort_audit(data, run, run)
        build_comparisons(root, run, run)
        print(f"Completed cohort and development comparison tables: {run}", flush=True)
        return
    destination = root / "reports" / "delivery" / args.run_id
    destination.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(root / ".delivery-cache" / "matplotlib"))
    print("Verified frozen experiment. Copying aggregate evidence.", flush=True)
    extensions = root / "reports" / "extensions"
    extension = resolve_extension(extensions / "los", run, destination, "los_extension", args.los_extension)
    cluster = resolve_extension(extensions / "clustering", run, destination, "cluster_sensitivity",
                                args.cluster_extension)
    copy_summary(run, destination)
    extension_id = extension.name if extension else None
    if extension:
        copy_summary(extension, destination / "los_extension")
        for name in ["los_initial", "los_extension", "readmission"]:
            source = root / "reports" / "demo" / f"{name}.csv"
            sidecar = source.with_suffix(".csv.json")
            if source.exists() and sidecar.exists():
                evidence = read_json(sidecar)
                if evidence["base_run"] != args.run_id or digest(source) != evidence["output_sha256"]:
                    raise ValueError("Demo predictions do not match their provenance")
                if name == "los_extension" and evidence["extension_id"] != extension_id:
                    raise ValueError("Demo belongs to a different LOS extension")
                demo = destination / "demo"
                demo.mkdir(exist_ok=True)
                shutil.copy2(source, demo / source.name)
                shutil.copy2(sidecar, demo / sidecar.name)
    if cluster:
        copy_summary(cluster, destination / "cluster_sensitivity")
    data, development = diagnostics(root, run, destination)
    write_cohort_audit(data, run, destination)
    build_comparisons(root, run, destination)
    explain_on_development(development, run, destination)
    plot_diagnostics(destination)
    write_discussion(destination)
    from delivery_notebooks import build_notebooks
    notebook_status = build_notebooks(root, args.run_id, args.execute_notebooks, extension_id)
    write_json(destination / "notebook_execution.json", notebook_status)
    from html_report import build_html
    build_html(destination)
    readme = f'''# Bộ bàn giao thực nghiệm {args.run_id}

- `REPORT.md`: kết quả thực nghiệm gốc, giữ nguyên lựa chọn mô hình.
- `DISCUSSION.md`: CRISP-DM, diễn giải, phân tích lỗi và bố cục thuyết trình.
- `figures/`: 6 biểu đồ gốc và 2 biểu đồ bổ sung. Nếu có mở rộng LOS, biểu đồ riêng nằm ở `los_extension/`.
- `classification/`, `regression/`, `clustering/`, `association/`: bảng tổng hợp và cấu hình đã chốt.
- `oof_pooled_metrics.csv`: chỉ số OOF gộp từ đúng checkpoint validation.
- `cohort_audit.csv` và `missingness_by_cohort.csv` ghi số lượt, số người, nhãn và tỷ lệ thiếu trước và sau lọc.
- `development_comparisons.csv` và `development_comparison_folds.csv` đối chiếu trọng số cây và cách biểu diễn tiền sử trên các fold phát triển.
- `classification_subgroups.csv`, `regression_subgroups.csv`: lỗi theo nhóm của mô hình đã cố định.
- `permutation_importance.csv`, `permutation_metadata.json`: giải thích trên development validation.
- `notebook_execution.json`: trạng thái chạy của {len(notebook_status)} notebook ở thư mục `notebooks/` của dự án.
- `los_extension/`, `demo/` (nếu có): thực nghiệm chỉ trên development và dự báo từ ba đầu vào giả.
- `cluster_sensitivity/` (nếu có): độ nhạy theo nhóm biến và khoảng tin cậy của các cụm gốc.
- `index.html`: báo cáo ngoại tuyến, có bộ lọc bảng và ảnh nhúng, không cần dịch vụ web.
- `delivery_manifest.json`: checksum các tệp bàn giao và dấu vết nguồn phân tích bổ sung.

Bản tóm tắt không chứa dữ liệu gốc, dự báo từng lượt hoặc mô hình joblib. Các notebook đọc bảng tổng hợp và ảnh có sẵn; mở bằng kernel thuộc .venv đã cài các thư viện trong README. Khi chạy lại bước kiểm tra dữ liệu gốc, notebook tự bỏ qua nếu gói không có CSV nguồn.

Chạy lại thực nghiệm bằng `scripts/run.ps1`; dựng lại bộ bàn giao bằng `python scripts/build_delivery.py --run-id {args.run_id} --execute-notebooks` sau khi thực nghiệm hoàn tất. Với một run mới, dùng ID trong `reports/LATEST.txt`. Lần test này đã được xem; không sử dụng để chọn lại cấu hình rồi gọi là kiểm chứng độc lập mới.
'''
    (destination / "README.md").write_text(readme, encoding="utf-8")
    generated = {item["notebook"] for item in notebook_status}
    notebook_files = sorted((root / "notebooks").glob("*.ipynb"))
    historical = {}
    for path in notebook_files:
        if path.name in generated or path.name == "08_pretrained_model_comparison.ipynb":
            continue
        source_run = read_json(path)["metadata"].get("experiment_run_id", "")
        if not isinstance(source_run, str) or not re.fullmatch(r"[a-f0-9]{12}", source_run):
            raise ValueError(f"Notebook without a verified source run: {path.name}")
        historical_manifest = read_json(root / "reports/delivery" / source_run / "delivery_manifest.json")
        if historical_manifest["notebooks"].get(path.name) != digest(path):
            raise ValueError(f"Notebook differs from its original delivery: {path.name}")
        historical[path.name] = source_run
    manifest = {
        "run_id": args.run_id,
        "original_manifest_sha256": digest(run / "manifest.json"),
        "supplement_scripts": {p.name: digest(p) for p in [
            *Path(__file__).parent.glob("*delivery*.py"), Path(__file__).with_name("html_report.py"),
            Path(__file__).with_name("cohort_audit.py"), Path(__file__).with_name("development_comparisons.py")]},
        "source_artifact_sha256": {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*") if p.is_file() and "matplotlib-cache" not in p.parts},
        "files": {p.relative_to(destination).as_posix(): digest(p) for p in destination.rglob("*") if p.is_file() and p.name != "delivery_manifest.json"},
        "notebooks": {p.name: digest(p) for p in notebook_files},
        "historical_notebooks": historical,
        "analysis_scope": "Post-selection explanation and frozen-model error analysis; no new model selection or test tuning",
    }
    write_json(destination / "delivery_manifest.json", manifest)
    archive = package(root, destination, args.run_id)
    print(f"Delivery complete: {destination}\nArchive: {archive} ({archive.stat().st_size/1e6:.2f} MB)", flush=True)


if __name__ == "__main__":
    main()
