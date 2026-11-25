"""Author and optionally execute the five presentation notebooks."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient


def build_notebooks(root: Path, run_id: str, execute: bool, extension_id=None):
    folder = root / "notebooks"
    folder.mkdir(exist_ok=True)
    setup = f'''from pathlib import Path
import json
import sys
import pandas as pd
import numpy as np
from IPython.display import display, Image, Markdown

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").exists())
RUN_ID = "{run_id}"
RESULTS = ROOT / "reports" / "delivery" / RUN_ID
assert RESULTS.is_dir(), "Run scripts/build_delivery.py first."
meta = json.loads((RESULTS / "manifest.json").read_text(encoding="utf-8"))
assert meta["run_id"] == RUN_ID
def table(name):
    return pd.read_csv(RESULTS / name, keep_default_na=False)
def record(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))
def figure(name):
    display(Image(filename=str(RESULTS / "figures" / name)))
pd.set_option("display.max_columns", 20)
print("Run:", RUN_ID)
print("Python kernel:", sys.executable)
'''
    notebooks = [
        ("01_data_understanding", [
            ("md", "# 01. Thấu hiểu dữ liệu và chuẩn bị\n\nMỗi dòng là một lượt nội trú. Mục tiêu của notebook là kiểm tra nguồn, mẫu phân tích và thời điểm được phép dùng các biến. Các bảng dưới đây thuộc lượt chạy đã hoàn tất, không huấn luyện lại mô hình."),
            ("code", setup),
            ("md", "## Nguồn và chất lượng\n\nDữ liệu UCI 1999–2008, giấy phép CC BY 4.0. LOS được chọn trong 1–14 ngày. `None` của hai trường xét nghiệm là chưa thực hiện, còn `?` là thiếu. ID dùng đối chiếu và chia nhóm, không làm đặc trưng."),
            ("code", 'display(pd.Series(record("quality.json")))\ndisplay(table("cohort_flow.csv"))\nfigure("source_distributions.png")\nfigure("missingness.png")'),
            ("md", "## Số lượt, số người và dữ liệu thiếu sau lọc\n\nDòng `admission` là toàn bộ lượt trước lọc. Mỗi cấp chẩn đoán có mẫu số riêng. Tỷ lệ thiếu được tính trên số lượt của từng tập và từng nhóm."),
            ("code", 'display(table("cohort_audit.csv"))\nmissing = table("missingness_by_cohort.csv")\ndisplay(missing.loc[missing.feature.isin(["race", "medical_specialty", "diag_3"]) & missing.split.eq("all")])'),
            ("md", "## Hợp đồng đặc trưng\n\nLOS chỉ dùng tám biến nhập viện. Chẩn đoán, số xét nghiệm, số thuốc, số ngày và hình thức xuất viện chỉ dùng trong mô hình xuất viện hoặc mô tả hồi cứu."),
            ("code", 'contract = record("feature_contract.json")\ndisplay(pd.DataFrame({"admission_feature": contract["admission"]}))\nprint("Discharge features:", len(contract["discharge"]))\nassert "time_in_hospital" not in contract["admission"]\nassert not {"patient_nbr", "encounter_id", "readmitted"} & set(contract["discharge"])'),
            ("md", "## Kiểm tra rò rỉ từ tệp gốc (nếu có dữ liệu)\n\nKhối này đọc lại CSV và kiểm tra toàn bộ bệnh nhân. Nó được bỏ qua khi mở bản bàn giao chỉ chứa bảng tổng hợp."),
            ("code", '''raw = ROOT / "data" / "raw" / "diabetic_data.csv"
run = ROOT / "reports" / "runs" / RUN_ID
if raw.exists() and (run / "patient_split.csv").exists():
    sys.path.insert(0, str(ROOT / "src"))
    from patient_risk.data import load_data, assert_disjoint
    df = load_data(raw)
    assignment = pd.read_csv(run / "patient_split.csv")
    assert assignment.patient_nbr.is_unique
    assert set(assignment.patient_nbr) == set(df.patient_nbr)
    assert_disjoint(assignment.loc[assignment.split == "development", "patient_nbr"],
                    assignment.loc[assignment.split == "test", "patient_nbr"])
    for task in ["classification", "regression"]:
        folds = pd.read_csv(run / task / "fold_assignment.csv")
        assert folds.groupby("patient_nbr").fold.nunique().eq(1).all()
    print("Verified original data, patient split and both fold assignments.")
else:
    print("Aggregate delivery: original-data check skipped. Use pipeline to reproduce.")'''),
            ("md", "## Rà soát ngoại lệ\n\nNgưỡng IQR chỉ học từ development. Số xét nghiệm/ngày cao không đủ để kết luận lỗi; các lượt được giữ. Biến này không làm đầu vào LOS."),
            ("code", 'display(pd.Series(record("outliers.json")))\ndisplay(table("outlier_examples.csv").head(5))'),
        ]),
        ("02_clustering", [
            ("md", "# 02. Phân cụm hồ sơ nhập viện\n\nDùng Gower và K-Medoids cập nhật luân phiên trên mẫu. `raw` là phân tích chính; `log1p` kiểm tra độ nhạy với phân bố lệch của tiền sử sử dụng dịch vụ. Nhãn tái nhập viện chỉ được xem sau khi chốt cụm."),
            ("code", setup),
            ("md", "## Khoảng cách và chọn k\n\nGower trung bình hóa chênh lệch chuẩn hóa của biến số và mức khác nhau của biến danh nghĩa; bỏ thành phần thiếu theo cặp. Chọn k bằng Silhouette, ARI và kích thước cụm. ARI tính trên cùng một mẫu đánh giá giữa các seed."),
            ("code", 'for variant in ["raw", "log1p"]:\n    print(variant, record(f"clustering/{variant}_selection.json"))\n    display(table(f"clustering/{variant}_summary.csv"))\nfigure("clustering_selection.png")'),
            ("md", "## Hồ sơ cụm và kết cục quan sát\n\nMẫu số tỷ lệ `<30` chỉ gồm lượt đủ điều kiện phân tích tái nhập viện. Một bệnh nhân có thể có các lượt ở nhiều cụm; không cộng số bệnh nhân của các cụm thành tổng người."),
            ("code", 'for variant in ["raw", "log1p"]:\n    profiles = table(f"clustering/{variant}_profiles.csv")\n    display(profiles[["split", "cluster", "encounters", "patients", "early_events", "eligible_readmission_encounters", "early_rate", "gender_mode", "admission_type_id_mode"]])\n    print("Risk ordering:", record(f"clustering/{variant}_risk_order.json"))'),
            ("md", "## Diễn giải\n\nBiểu diễn log1p có cấu trúc cụm ổn định hơn ở lượt chạy này. Tuy vậy thứ tự tỷ lệ tái nhập viện chưa lặp lại hoàn toàn giữa development và test. Kết luận phù hợp là nhóm hồ sơ nhập viện; chưa đủ bằng chứng đặt tên tầng rủi ro cao, trung bình, thấp. Việc giới tính và mã hành chính phân tách cụm cần được thảo luận khi bảo vệ."),
        ]),
        ("03_association_rules", [
            ("md", "# 03. Khai phá bệnh đi kèm\n\nMột giao dịch là tập chẩn đoán phân biệt của một lượt. So sánh cấp nhóm bệnh với mã số ICD-9 ba chữ số. Bỏ giỏ rỗng, giữ giỏ một phần tử trong mẫu số; mỗi cấp có mẫu số riêng."),
            ("code", setup),
            ("md", "## Phương pháp\n\nFP-Growth tìm tập phổ biến với support ≥2%. Sinh luật từ các tập này, lọc confidence ≥60% và lift >1,2. Support = n(A∪B)/N, confidence = n(A∪B)/n(A), lift = confidence/[n(B)/N]. Đếm tổ hợp độc lập để đối chiếu support. Chốt luật trên development rồi kiểm chứng test."),
            ("code", 'for level in ["group", "icd3"]:\n    print("Level:", level)\n    display(pd.Series(record(f"association/{level}_development_summary.json")))\n    display(table(f"association/{level}_itemsets.csv").sort_values("support", ascending=False).head(12))'),
            ("code", 'for level in ["group", "icd3"]:\n    print("Frozen development rules:", level)\n    display(table(f"association/{level}_development_rules.csv"))\n    print("Test confirmation:")\n    display(table(f"association/{level}_test_rules.csv"))\n    display(pd.Series(record(f"association/{level}_test_summary.json")))'),
            ("md", "## Diễn giải\n\nKhông có luật cấp nhóm bệnh đạt ngưỡng là một kết quả phải báo cáo. Luật mã 411 → 414 vẫn đạt ngưỡng trên test; hai mã cùng bị gộp vào tuần hoàn ở cấp nhóm rộng nên quan hệ này mất khi tạo tập hợp. Luật mô tả đồng xuất hiện trong ba chẩn đoán công bố, không chứng minh bệnh ở vế trái gây ra bệnh ở vế phải."),
        ]),
        ("04_readmission", [
            ("md", "# 04. Dự báo tái nhập viện khi xuất viện\n\nGiữ ba nhãn `<30`, `>30`, `NO`. Loại tử vong/hospice theo mã định trước. Dummy, Decision Tree và Random Forest dùng cùng fold bệnh nhân. Chọn cấu hình bằng Macro-F1 development, không dùng test để điều chỉnh."),
            ("code", setup),
            ("code", 'display(table("classification/cv_summary.csv"))\nprint("Selection:", record("classification/selection.json"))\ndisplay(table("oof_pooled_metrics.csv").query("task == \'classification\'"))'),
            ("md", "## Trọng số lớp và tổng lượt sử dụng dịch vụ\n\nGiữ cùng cây quyết định và cùng năm fold. So sánh trọng số trên ba biến tiền sử, sau đó so sánh cách biểu diễn tiền sử trên cây có trọng số."),
            ("code", 'cv = table("development_comparisons.csv")\ndisplay(cv.loc[cv.task.eq("classification"), ["class_weight", "prior_features", "folds", "macro_f1_mean", "macro_f1_std", "early_ap_mean"]])'),
            ("md", "OOF là dự báo validation ghép lại của toàn development. Macro-F1 gộp OOF không nhất thiết bằng trung bình Macro-F1 các fold vì phép tính không tuyến tính. OOF dùng để diễn giải nội bộ sau chọn mô hình; test mới là kết quả cuối của thiết kế đã chốt."),
            ("code", 'display(table("classification/test_metrics.csv"))\ndisplay(pd.DataFrame(record("classification/test_confidence_intervals.json")["metrics"], index=["lower_95", "upper_95"]).T)\nfigure("confusion_matrix.png")\nfigure("early_precision_recall.png")'),
            ("md", "## Giải thích mô hình trên development\n\nHọc lại cấu hình đã chọn trên bốn fold, hoán vị từng biến trên mẫu cố định tối đa 4.000 lượt thuộc fold validation còn lại. Giảm Macro-F1 lớn hơn cho thấy mô hình phụ thuộc nhiều hơn vào biến đó. SD qua ba lần hoán vị không phải khoảng tin cậy; các biến tương quan có thể che vai trò của nhau."),
            ("code", 'display(pd.Series(record("permutation_metadata.json")))\ndisplay(table("permutation_importance.csv").head(15))\nfigure("permutation_importance.png")'),
            ("md", "## Phân tích lỗi trên test của mô hình đã cố định\n\nCác nhóm được báo cáo để nhận diện giới hạn. Nhóm ít hơn 100 lượt được gắn cờ; chưa có khoảng tin cậy từng nhóm và không dùng bảng này để chọn lại mô hình."),
            ("code", 'selected = record("classification/selection.json")["model"]\nsubgroups = table("classification_subgroups.csv")\ndisplay(subgroups[(subgroups.model == selected) & subgroups.feature.isin(["age", "prior_inpatient"])])\nfigure("early_recall_subgroups.png")'),
            ("md", "## Kết luận\n\nMô hình vượt baseline về Macro-F1 và AP của lớp sớm, nhưng precision `<30` còn thấp. Khi trình bày phải báo cáo đồng thời precision và recall. Điểm số mô hình chưa được hiệu chỉnh; không diễn giải thành xác suất lâm sàng đã xác nhận."),
        ]),
        ("05_length_of_stay", [
            ("md", "# 05. Dự báo số ngày nằm viện lúc nhập viện\n\nĐầu vào chỉ gồm tuổi, giới tính, chủng tộc, loại/nguồn nhập viện và ba biến tiền sử một năm. So sánh trung vị phần học, Ridge và Random Forest; chọn bằng MAE. Chặn dự báo trong 1–14 và tính sai số trước làm tròn."),
            ("code", setup),
            ("code", 'display(pd.DataFrame({"allowed_feature": record("feature_contract.json")["admission"]}))\ndisplay(table("regression/cv_summary.csv"))\nprint("Selection:", record("regression/selection.json"))\ndisplay(table("oof_pooled_metrics.csv").query("task == \'regression\'"))'),
            ("md", "## Thử gộp ba biến tiền sử\n\nGiữ cùng hệ số điều chuẩn Ridge và cùng năm fold. So sánh MAE và RMSE khi thay số lần ngoại trú, cấp cứu và nội trú bằng tổng của chúng."),
            ("code", 'cv = table("development_comparisons.csv")\ndisplay(cv.loc[cv.task.eq("regression"), ["model", "prior_features", "folds", "mae_mean", "mae_std", "rmse_mean"]])'),
            ("code", 'display(table("regression/test_metrics.csv"))\nselected = record("regression/selection.json")["model"]\ndisplay(table(f"regression/test_{selected}_los_groups.csv"))\nfigure("los_group_error.png")'),
            ("md", "## Đối chiếu các mô hình theo LOS thực tế\n\nCác nhóm LOS là phân tích lỗi theo nhãn thực tế, không phải đặc trưng đầu vào. MAE tối ưu dự báo trung vị; Ridge và Random Forest cấu hình này học theo sai số bình phương. Sự khác nhau về mục tiêu giải thích một phần việc RMSE tốt hơn nhưng MAE kém hơn."),
            ("code", 'groups = table("regression_subgroups.csv")\ndisplay(groups[groups.feature == "actual_los"][["model", "group", "encounters", "mae", "rmse", "baseline_mae", "mae_minus_baseline"]])'),
            ("md", "## Kết luận và tái lập\n\nTrong tập cấu hình đã thử, dự báo trung vị vẫn tốt nhất theo tiêu chí MAE. Các lượt dài 8–14 ngày có sai số cao. Đây là giới hạn của thực nghiệm hiện tại, không khẳng định mọi mô hình LOS đều không thể cải thiện.\n\nĐể chạy lại thực nghiệm từ đầu: xem README và `scripts/run.ps1`. Để dựng lại bảng, phân tích bổ sung, notebook: `python scripts/build_delivery.py --run-id " + run_id + " --execute-notebooks`.\n\nLần test đã được xem. Mọi mở rộng sau này cần được ghi nhận là phát triển tiếp, không được gọi việc tối ưu theo test cũ là kiểm chứng độc lập."),
        ]),
    ]
    extension_manifest = root / "reports" / "delivery" / run_id / "los_extension" / "manifest.json"
    if extension_id is None and extension_manifest.exists():
        extension_id = json.loads(extension_manifest.read_text(encoding="utf-8"))["extension_id"]
    if extension_id:
        notebooks.append(("06_los_refinement_and_prediction", [
            ("md", "# 06. Mở rộng LOS và demo dự báo CSV\n\nMô hình ban đầu đã được đánh giá test. Phần này chỉ phát triển thêm trên development, dùng đúng fold cũ và tám biến nhập viện. Cải thiện CV không được trình bày như kết quả test độc lập mới."),
            ("code", setup),
            ("md", "## Thử mục tiêu phù hợp với MAE\n\nHistGradientBoosting dùng `loss='absolute_error'`, ba cấu hình cố định, early stopping tắt để tránh chia validation ngẫu nhiên theo dòng trong phần học. Baseline được kiểm tra trùng dự báo trung vị của từng fold ban đầu."),
            ("code", 'extension = record("los_extension/manifest.json")\nassert extension["extension_id"] == "' + extension_id + '"\ndisplay(table("los_extension/cv_summary.csv"))\ndisplay(table("los_extension/oof_los_groups.csv"))\ndisplay(Image(filename=str(RESULTS / "los_extension" / "cv_mae.png")))'),
            ("md", "## Trạng thái kiểm chứng\n\nLựa chọn từ CV rồi học lại trên development phục vụ demo. Chưa đánh giá test cho mô hình mở rộng. Khoảng bootstrap OOF chỉ mang tính thăm dò và bỏ qua độ bất định của việc chọn mô hình. Cần báo cáo cả RMSE và sai số nhóm LOS dài, kể cả khi MAE tổng thể tốt hơn."),
            ("code", 'display(pd.Series(record("los_extension/selection.json")))\ndisplay(pd.Series(record("los_extension/exploratory_oof_intervals.json")))'),
            ("md", "## Demo trên dữ liệu giả\n\nBa dòng đầu vào được tự viết để minh họa định dạng. Không có nhãn đúng để đo độ chính xác. Điểm tái nhập viện chưa được hiệu chỉnh thành xác suất lâm sàng."),
            ("code", 'for name in ["los_initial", "los_extension", "readmission"]:\n    path = RESULTS / "demo" / f"{name}.csv"\n    if path.exists():\n        print(name)\n        display(table(f"demo/{name}.csv"))\n    else:\n        print("Demo not generated:", name)'),
            ("md", "## Chạy lại suy luận tại workspace có mô hình\n\nLệnh đọc CSV, kiểm tra schema và checksum, xuất dự báo cùng tệp JSON ghi nguồn. Nó không huấn luyện lại. Khi chỉ mở ZIP tổng hợp không có model nhị phân, khối sau được bỏ qua."),
            ("code", '''model = ROOT / "artifacts" / "los_extensions" / "''' + extension_id + '''" / "selected_model.joblib"
if model.exists() and (ROOT / "reports" / "runs" / RUN_ID).exists():
    sys.path.insert(0, str(ROOT / "src"))
    from patient_risk.serving.predict import predict_batch
    result = predict_batch(ROOT, RUN_ID, "los", ROOT / "examples" / "admission.csv",
                           ROOT / ".delivery-cache" / "notebook_los_demo.csv", "''' + extension_id + '''")
    display(result)
    assert result.predicted_days.between(1, 14).all()
else:
    print("Review package: live inference skipped because fitted binaries are not included.")'''),
        ]))
    cluster_manifest = root / "reports" / "delivery" / run_id / "cluster_sensitivity" / "manifest.json"
    if cluster_manifest.exists():
        notebooks.append(("07_cluster_sensitivity", [
            ("md", "# 07. Độ nhạy phân cụm và bất định của tỷ lệ\n\nGiữ k=3, mẫu và seed để so sánh bỏ các biến nhân khẩu học. Những cụm mới chỉ được khảo sát trên development. Khoảng tin cậy test bên dưới thuộc các cụm gốc đã cố định ở lượt đầu."),
            ("code", setup),
            ("md", "## Cấu trúc theo tập biến\n\nSo sánh ARI giữa seed và ARI với bản đầy đủ trên cùng mẫu. Không dùng tỷ lệ tái nhập viện để chọn tập biến. Silhouette giữa các tập biến dùng các không gian khác nhau nên không thể xếp hạng trực tiếp."),
            ("code", 'display(table("cluster_sensitivity/summary.csv"))\ndisplay(table("cluster_sensitivity/feature_associations.csv"))\ndisplay(Image(filename=str(RESULTS / "cluster_sensitivity" / "stability.png")))'),
            ("md", "## Khoảng bootstrap theo bệnh nhân\n\nMột người có thể có lượt ở nhiều cụm; phải dùng cùng trọng số bootstrap cho mọi lượt của người đó. Mẫu số chỉ gồm các lượt đủ điều kiện tái nhập viện. Chỉ số vẫn tính theo lượt, không phải trung bình rủi ro từng người."),
            ("code", 'display(table("cluster_sensitivity/original_log1p_test_rates.csv"))\ndisplay(table("cluster_sensitivity/original_log1p_test_contrasts.csv"))\ndisplay(Image(filename=str(RESULTS / "cluster_sensitivity" / "original_test_risks.png")))'),
            ("md", "## Cách diễn giải\n\nBỏ giới tính có thể làm thay đổi mạnh cấu trúc cụm, nhưng bỏ một biến không đảm bảo không còn liên hệ gián tiếp với nó. NMI chỉ là độ liên hệ mô tả. Các khoảng chênh lệch theo từng cặp chưa hiệu chỉnh nhiều so sánh và chưa gồm bất định học medoid; chứa 0 không chứng minh tương đương. Không đặt tên tầng rủi ro chỉ dựa vào ARI cao."),
        ]))
    execution = []
    for name, content in notebooks:
        cells = [nbf.v4.new_markdown_cell(text) if kind == "md" else nbf.v4.new_code_cell(text) for kind, text in content]
        notebook = nbf.v4.new_notebook(cells=cells, metadata={
            "kernelspec": {"display_name": "Python 3 (patient-risk .venv)", "language": "python", "name": "python3"},
            "language_info": {"name": "python"}, "experiment_run_id": run_id})
        if execute:
            from jupyter_client import KernelManager
            from jupyter_client.kernelspec import KernelSpecManager
            cache = root / ".delivery-cache"
            spec = cache / "kernels" / "python3"
            spec.mkdir(parents=True, exist_ok=True)
            (spec / "kernel.json").write_text(json.dumps({
                "argv": [sys.executable, "-X", "utf8", "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                "display_name": "Patient Risk local environment", "language": "python"}), encoding="utf-8")
            os.environ["IPYTHONDIR"] = str(cache / "ipython")
            os.environ["JUPYTER_RUNTIME_DIR"] = str(cache / "runtime")
            manager = KernelManager(kernel_name="python3", ip="127.0.0.1", kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(spec.parent)]),
                                    connection_file=str(cache / f"{name}-connection.json"))
            client = NotebookClient(notebook, km=manager, timeout=180, startup_timeout=30, allow_errors=False,
                                    resources={"metadata": {"path": str(folder)}})
            print(f"Executing notebook: {name}", flush=True)
            try:
                client.execute()
            finally:
                if manager.has_kernel:
                    manager.shutdown_kernel(now=True)
                manager.cleanup_resources()
        nbf.validate(notebook)
        target = folder / f"{name}.ipynb"
        nbf.write(notebook, target)
        execution.append({"notebook": target.name, "executed": execute,
                          "code_cells": sum(c.cell_type == "code" for c in notebook.cells),
                          "error_outputs": sum(o.output_type == "error" for c in notebook.cells if c.cell_type == "code" for o in c.outputs)})
    return execution
