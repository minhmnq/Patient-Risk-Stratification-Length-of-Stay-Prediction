from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import PrecisionRecallDisplay

from .data import LABELS
from .io import read_json


def markdown_table(frame):
    if frame.empty:
        return "Không có dòng dữ liệu đạt điều kiện."
    def format_value(value):
        if isinstance(value, (float, np.floating)):
            return f"{value:.4f}" if np.isfinite(value) else "—"
        return str(value).replace("|", ", ")
    columns = list(frame.columns)
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"]
    lines += ["| " + " | ".join(format_value(v) for v in row) + " |" for row in frame.itertuples(index=False, name=None)]
    return "\n".join(lines)


def build_report(df, config, output: Path):
    figures = output / "figures"
    figures.mkdir(exist_ok=True)
    plt.rcParams.update({"figure.dpi": 120, "axes.spines.top": False,
                         "axes.spines.right": False, "font.size": 10})
    def save(name):
        plt.tight_layout()
        plt.savefig(figures / name, dpi=150, bbox_inches="tight")
        plt.close()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    df.time_in_hospital.value_counts().sort_index().plot.bar(ax=axes[0], color="#237b9f")
    axes[0].set(xlabel="Length of stay (days)", ylabel="Encounters", title="Source LOS distribution")
    df.patient_nbr.value_counts().value_counts().sort_index().plot.bar(ax=axes[1], color="#ad6b37")
    axes[1].set(xlabel="Encounters per patient", ylabel="Patients (log scale)", title="Repeated encounters", yscale="log")
    save("source_distributions.png")
    missing = pd.read_csv(output / "missingness.csv")
    fig, ax = plt.subplots(figsize=(8, 4))
    subset = missing[missing.missing_fraction > 0].sort_values("missing_fraction")
    ax.barh(subset.feature, subset.missing_fraction * 100, color="#237b9f")
    ax.set(xlabel="Missing (%)", title="Actual missing values; lab 'None' retained")
    save("missingness.png")
    sections = ["# Kết quả thực nghiệm Patient Risk\n",
        "Báo cáo được sinh từ các tệp kết quả của cùng một lần chạy. Kết quả áp dụng cho dữ liệu UCI lịch sử, với thời gian nằm viện được chọn trong khoảng 1–14 ngày.\n",
        "## Nguồn dữ liệu và quy trình\n",
        "Nguồn: [UCI Diabetes 130-US Hospitals](https://doi.org/10.24432/C5230J), giấy phép CC BY 4.0. "
        "Mã nguồn, cấu hình, phiên bản thư viện và hash dữ liệu được ghi trong `manifest.json`. "
        "Chia 80/20 theo bệnh nhân, seed 42; mọi mô hình được chọn trên development bằng 5-fold CV theo bệnh nhân. "
        "Các mô hình được đánh giá trên test là cấu hình tốt nhất trong từng họ mô hình theo CV, cùng baseline. "
        "Test không tham gia chọn cấu hình. Khoảng tin cậy dùng bootstrap theo bệnh nhân, chỉ số vẫn tính theo lượt.\n",
        markdown_table(pd.read_csv(output / "cohort_flow.csv")),
        "\n![Phân bố dữ liệu](figures/source_distributions.png)\n",
        "![Thiếu dữ liệu](figures/missingness.png)\n"]
    for task, title in [("classification", "Tái nhập viện khi xuất viện"), ("regression", "Số ngày nằm viện khi nhập viện")]:
        folder = output / task
        selection = read_json(folder / "selection.json")
        cv = pd.read_csv(folder / "cv_summary.csv")
        metrics = pd.read_csv(folder / "test_metrics.csv")
        intervals = read_json(folder / "test_confidence_intervals.json")
        selected = selection["model"]
        sections += [f"\n## {title}\n", f"Mô hình chọn bằng CV: **{selected}**. Tiêu chí: `{selection['criterion']}`.\n",
                     "### Development CV: trung bình và độ lệch chuẩn\n", markdown_table(cv),
                     "\n### Test trên bệnh nhân giữ lại\n", markdown_table(metrics)]
        ci_rows = [{"metric": key, "lower_95": value[0], "upper_95": value[1],
                    "delta_lower_95": intervals["difference_from_dummy"][key][0],
                    "delta_upper_95": intervals["difference_from_dummy"][key][1]}
                   for key, value in intervals.get("metrics", {}).items()]
        sections += ["\nKhoảng tin cậy percentile 95%; delta = mô hình chọn trừ dummy.\n", markdown_table(pd.DataFrame(ci_rows))]
        main_metric = "macro_f1" if task == "classification" else "mae"
        chosen_score = float(metrics.loc[metrics.model == selected, main_metric].iloc[0])
        base_score = float(metrics.loc[metrics.model == "dummy", main_metric].iloc[0])
        improvement = chosen_score - base_score if task == "classification" else base_score - chosen_score
        sections += [f"\nChênh lệch theo chiều cải thiện ở {main_metric}: **{improvement:.4f}**. "
                     "Đánh giá độ chắc chắn bằng khoảng tin cậy của delta ở trên; không suy ra hiệu quả triển khai lâm sàng từ một lần chia dữ liệu.\n"]
        if task == "classification":
            details = read_json(folder / f"test_{selected}_details.json")
            per_class = pd.DataFrame(details["per_class"]).T.loc[LABELS].reset_index(names="class")
            sections += ["\n### Chỉ số từng lớp\n", markdown_table(per_class)]
            matrix = np.array(details["confusion_matrix"])
            fig, ax = plt.subplots(figsize=(5, 4))
            ax.imshow(matrix, cmap="Blues")
            ax.set(xticks=range(3), yticks=range(3), xticklabels=LABELS, yticklabels=LABELS,
                   xlabel="Predicted", ylabel="Actual", title=f"Test confusion matrix: {selected}")
            for i in range(3):
                for j in range(3):
                    ax.text(j, i, str(matrix[i, j]), ha="center", va="center",
                            color="white" if matrix[i, j] > matrix.max() / 2 else "black")
            save("confusion_matrix.png")
            predictions = pd.read_csv(folder / f"test_{selected}_predictions.csv.gz", keep_default_na=False)
            fig, ax = plt.subplots(figsize=(6, 4))
            PrecisionRecallDisplay.from_predictions(predictions.actual == "<30", predictions["p_<30"], ax=ax)
            ax.axhline((predictions.actual == "<30").mean(), color="grey", linestyle="--", label="Prevalence")
            ax.set_title("Early readmission: test precision-recall")
            ax.legend()
            save("early_precision_recall.png")
            sections += ["\n![Ma trận nhầm lẫn](figures/confusion_matrix.png)\n",
                         "![Precision recall](figures/early_precision_recall.png)\n"]
        else:
            errors = pd.read_csv(folder / f"test_{selected}_los_groups.csv")
            sections += ["\n### Sai số theo LOS thực tế\n", markdown_table(errors)]
            fig, ax = plt.subplots(figsize=(6, 4))
            ax.bar(errors.los_group, errors.mae, color="#237b9f")
            for i, row in enumerate(errors.itertuples()):
                ax.text(i, row.mae, f"n={row.n:,}", ha="center", va="bottom")
            ax.set(xlabel="Actual LOS group (days)", ylabel="MAE (days)", title="Test LOS error by duration group")
            ax.margins(y=.2)
            save("los_group_error.png")
            sections += ["\n![Sai số LOS](figures/los_group_error.png)\n"]
    sections += ["\n## Phân cụm hồ sơ nhập viện\n",
        "K-Medoids dùng cập nhật luân phiên gán cụm/medoid (không phải PAM swap). "
        "Thang đo Gower học trên development và cố định giữa các mẫu. "
        "Mỗi biến thể thử k=2..6, ba seed, mẫu huấn luyện và mẫu đánh giá 2.000 lượt. "
        "Chọn theo Silhouette trong các cấu hình có ARI trung bình ≥0,5 và cụm nhỏ nhất ≥2%; nếu không có, dùng Silhouette và gắn cờ thiếu ổn định. "
        "Không dùng kết cục để chọn cụm. Biến thể raw là kết quả chính, log1p là kiểm tra độ nhạy.\n"]
    fig, ax = plt.subplots(figsize=(7, 4))
    for variant in config["clustering"]["variants"]:
        summary = pd.read_csv(output / "clustering" / f"{variant}_summary.csv")
        selected = read_json(output / "clustering" / f"{variant}_selection.json")
        risk = read_json(output / "clustering" / f"{variant}_risk_order.json")
        profiles = pd.read_csv(output / "clustering" / f"{variant}_profiles.csv")
        ax.errorbar(summary.k, summary.silhouette_mean, yerr=summary.silhouette_std, marker="o", label=variant)
        sections += [f"\n### {variant}: k={selected['k']}, seed={selected['seed']}\n", markdown_table(summary),
                     f"\nKhông có cấu hình vượt điều kiện ổn định: {selected['fallback_no_stable_solution']}. "
                     f"Thứ tự tỷ lệ tái nhập viện giống nhau giữa development và test: {risk['same_order']}. "
                     "Đây là đối chiếu mô tả, không phải bằng chứng đủ về phân tầng rủi ro.\n",
                     markdown_table(profiles[["split", "cluster", "encounters", "patients", "eligible_readmission_encounters", "early_events", "early_rate", "age_mode", "admission_type_id_mode", "number_inpatient_mean"]])]
    ax.set(xlabel="k", ylabel="Silhouette", title="Development clustering: mean and SD across seeds", xticks=config["clustering"]["k_values"])
    ax.legend()
    save("clustering_selection.png")
    sections += ["\n![Chọn số cụm](figures/clustering_selection.png)\n", "\n## Luật kết hợp\n",
                 "FP-Growth: support ≥2%, confidence ≥60%, lift >1,2. Mỗi lượt là một tập chẩn đoán phân biệt. "
                 "Chốt luật trên development, chỉ tính lại chỉ số của những luật đó trên test. "
                 "Giỏ rỗng bị loại; giỏ một phần tử vẫn thuộc mẫu số. Hai cấp phân tích có mẫu số riêng.\n"]
    for level in config["association"]["levels"]:
        summary = read_json(output / "association" / f"{level}_development_summary.json")
        test_summary = read_json(output / "association" / f"{level}_test_summary.json")
        sections += [f"\n### Cấp {level}\n",
            f"Development: {summary['eligible_transactions']:,} giỏ hợp lệ; {summary['empty_transactions']:,} giỏ rỗng; "
            f"{summary['candidate_rules']} luật ứng viên và {summary['passing_rules']} luật đạt toàn bộ ngưỡng. "
            f"Số luật vượt riêng confidence: {summary['passes_confidence']}; vượt riêng lift: {summary['passes_lift']}. "
            f"Test: {test_summary['eligible_transactions']:,} giỏ hợp lệ.\n",
            "Development:\n", markdown_table(pd.read_csv(output / "association" / f"{level}_development_rules.csv")),
            "\nTest của danh sách luật đã chốt:\n", markdown_table(pd.read_csv(output / "association" / f"{level}_test_rules.csv"))]
    outliers = read_json(output / "outliers.json")
    sections += ["\n## Rà soát ngoại lệ\n",
        f"IQR của số xét nghiệm/ngày học trên development: Q1={outliers['q1']:.4f}, Q3={outliers['q3']:.4f}, "
        f"cận dưới={outliers['lower']:.4f}, cận trên={outliers['upper']:.4f}. "
        f"Đánh dấu {outliers['development_flagged']:,} lượt development và {outliers['test_flagged']:,} lượt test. "
        "Không tự động loại lượt: số xét nghiệm/ngày cao có thể hợp lệ; cần xem cả số xét nghiệm và số ngày gốc.\n",
        markdown_table(pd.read_csv(output / "outlier_examples.csv").head(10)),
        "\n## Giới hạn và cách sử dụng kết quả\n",
        "- Dữ liệu lịch sử 1999–2008; kết quả không xác nhận khả năng triển khai trên bệnh viện hiện tại.\n"
        "- Các lượt lặp cùng bệnh nhân được giữ; chia tập và bootstrap theo bệnh nhân nhưng chỉ số tính theo lượt.\n"
        "- NO là không ghi nhận lần tái nhập viện tiếp theo trong nguồn; có thể bỏ sót lượt ngoài hệ thống.\n"
        "- Không có thời điểm ghi từng chẩn đoán; chẩn đoán không được dùng để dự báo LOS lúc nhập viện.\n"
        "- Chỉ có ba trường chẩn đoán chi tiết; luật mô tả đồng xuất hiện, không chứng minh nhân quả.\n"
        "- LOS bị giới hạn bởi chọn mẫu 1–14 ngày; không suy rộng sang các lượt dài hơn.\n"
        "- Điểm số lớp chưa được hiệu chỉnh xác suất; không coi là xác suất lâm sàng đã xác nhận.\n"
        "- Danh mục tham số được giới hạn để hoàn thành trong một tuần; chưa phải tìm kiếm tối ưu toàn diện.\n"]
    (output / "REPORT.md").write_text("\n".join(sections), encoding="utf-8")
