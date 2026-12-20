"""Generate 8 clean, publication-grade Vietnamese figures (300 DPI) for TECHNICAL_REPORT.

Outputs go exclusively to reports/figures_report/ so frozen delivery artifacts under
reports/delivery/fd45891cfdd2/ remain byte-identical.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "artifacts" / "cache" / "mpl"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DELIV = ROOT / "reports" / "delivery" / "fd45891cfdd2"
EXT = ROOT / "reports" / "extensions" / "colab_ultra"
OUT = ROOT / "reports" / "figures_report"

# Muted journal palette (no neon/AI-SaaS defaults)
C_PRIMARY = "#1B4D44"
C_SLATE = "#475569"
C_LIGHT = "#94A3B8"
C_RUST = "#9E3B2B"
C_AMBER = "#B47A24"
C_GRID = "#E2E8F0"
C_INK = "#1E293B"


def setup_style() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.labelcolor": C_INK,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.2,
        "xtick.color": "#334155",
        "ytick.color": "#334155",
        "xtick.labelsize": 8.6,
        "ytick.labelsize": 8.6,
        "legend.fontsize": 8.2,
        "legend.frameon": False,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "savefig.dpi": 300,
        "savefig.facecolor": "#FFFFFF",
    })


def clean_axes(ax: plt.Axes, grid_axis: str = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis=grid_axis, color=C_GRID, linewidth=0.7, linestyle="-")
    ax.set_axisbelow(True)


def fig1_source_distributions() -> None:
    raw_df = pd.read_csv(
        ROOT / "data" / "raw" / "diabetic_data.csv",
        usecols=["time_in_hospital", "patient_nbr"],
    )
    los_counts = raw_df["time_in_hospital"].value_counts().sort_index()
    pat_counts = raw_df.groupby("patient_nbr").size().value_counts().sort_index()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.35))
    ax1.bar(los_counts.index, los_counts.values, color=C_PRIMARY, width=0.72, edgecolor="none")
    ax1.set_xticks(range(1, 15))
    ax1.set_xlabel("Số ngày nằm viện")
    ax1.set_ylabel("Số lượt điều trị")
    ax1.set_title("A. Phân bố thời gian nằm viện (101.766 lượt)", loc="left", pad=8)
    ax1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: f"{int(x):,}".replace(",", ".")))
    clean_axes(ax1, "y")

    # Show 1..15 and group >=16 for readable scientific histogram
    xs = list(range(1, 16))
    ys = [int(pat_counts.get(k, 0)) for k in xs]
    tail = int(pat_counts[pat_counts.index >= 16].sum())
    labels = [str(k) for k in xs] + ["≥16"]
    ys.append(tail)
    ax2.bar(range(len(labels)), ys, color=C_SLATE, width=0.72, edgecolor="none")
    ax2.set_yscale("log")
    ax2.set_xticks(range(0, len(labels), 2))
    ax2.set_xticklabels([labels[i] for i in range(0, len(labels), 2)])
    ax2.set_xlabel("Số lượt nhập viện trên mỗi người bệnh")
    ax2.set_ylabel("Số người bệnh (thang log)")
    ax2.set_title("B. Tần suất nhập viện lặp lại (71.518 người bệnh)", loc="left", pad=8)
    clean_axes(ax2, "y")

    fig.tight_layout(pad=1.6, w_pad=2.4)
    fig.savefig(OUT / "hinh_1_phan_bo_du_lieu.png", bbox_inches="tight")
    plt.close(fig)


def fig2_missingness() -> None:
    miss = pd.read_csv(DELIV / "missingness.csv")
    miss = miss[miss["missing_fraction"] > 0].copy()
    name_map = {
        "weight": "Cân nặng (khuyết dữ liệu)",
        "medical_specialty": "Chuyên khoa tiếp nhận (khuyết)",
        "payer_code": "Mã đối tượng thanh toán (khuyết)",
        "race": "Chủng tộc (khuyết)",
        "diag_3": "Chẩn đoán phụ 2 (khuyết)",
        "diag_2": "Chẩn đoán phụ 1 (khuyết)",
        "diag_1": "Chẩn đoán chính (khuyết)",
    }
    miss["label"] = miss["feature"].map(name_map)
    miss["pct"] = miss["missing_fraction"] * 100.0
    miss["kind"] = "Khuyết thực sự (?)"

    # Add lab "None" (not ordered) as visually distinct comparison bars
    extra = pd.DataFrame([
        {"label": "Glucose huyết thanh (không chỉ định)", "pct": 96420 / 101766 * 100.0, "kind": "Không chỉ định xét nghiệm"},
        {"label": "Chỉ số HbA1c (không chỉ định)", "pct": 84748 / 101766 * 100.0, "kind": "Không chỉ định xét nghiệm"},
    ])
    df_plot = pd.concat([miss[["label", "pct", "kind"]], extra], ignore_index=True)
    df_plot = df_plot.sort_values("pct", ascending=True)

    fig, ax = plt.subplots(figsize=(8.6, 3.5))
    colors = [C_AMBER if k.startswith("Không") else C_PRIMARY for k in df_plot["kind"]]
    y = np.arange(len(df_plot))
    ax.barh(y, df_plot["pct"], color=colors, height=0.66)
    ax.set_yticks(y)
    ax.set_yticklabels(df_plot["label"])
    ax.set_xlim(0, 108)
    ax.set_xlabel("Tỷ lệ trên 101.766 lượt điều trị (%)")
    ax.set_title("Tỷ lệ giá trị khuyết thực sự so với xét nghiệm không được chỉ định", loc="left", pad=8)
    for yi, pct in zip(y, df_plot["pct"]):
        txt = f"{pct:.2f}%".replace(".", ",")
        ax.text(pct + 1.0, yi, txt, va="center", fontsize=8.0, color=C_INK)

    from matplotlib.patches import Patch
    legend_handles = [
        Patch(facecolor=C_PRIMARY, label="Khuyết thực sự (chưa ghi nhận)"),
        Patch(facecolor=C_AMBER, label="Không chỉ định xét nghiệm trong đợt"),
    ]
    ax.legend(handles=legend_handles, loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor=C_GRID)
    clean_axes(ax, "x")
    fig.tight_layout(pad=1.2)
    fig.savefig(OUT / "hinh_2_ty_le_khuyet.png", bbox_inches="tight")
    plt.close(fig)


def fig3_clustering_stability() -> None:
    raw_s = pd.read_csv(DELIV / "clustering" / "raw_summary.csv")
    log_s = pd.read_csv(DELIV / "clustering" / "log1p_summary.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.0, 3.35))
    ax1.errorbar(raw_s["k"], raw_s["silhouette_mean"], yerr=raw_s["silhouette_std"],
                 marker="o", markersize=5, linewidth=1.6, capsize=3, color=C_SLATE, linestyle="--",
                 label="Biến đếm tiền sử gốc")
    ax1.errorbar(log_s["k"], log_s["silhouette_mean"], yerr=log_s["silhouette_std"],
                 marker="s", markersize=5, linewidth=1.8, capsize=3, color=C_PRIMARY,
                 label="Biến đổi log(1 + x)")
    ax1.set_xticks([2, 3, 4, 5, 6])
    ax1.set_xlabel("Số cụm (k)")
    ax1.set_ylabel("Hệ số Silhouette trung bình")
    ax1.set_title("A. Chất lượng hình học theo số cụm", loc="left", pad=8)
    ax1.set_ylim(0.15, 0.44)
    ax1.legend(loc="lower center", ncol=1, fontsize=7.6, frameon=True, facecolor="#FFFFFF", edgecolor=C_GRID)
    clean_axes(ax1, "y")

    ax2.plot(raw_s["k"], raw_s["ari_mean"], marker="o", markersize=5, linewidth=1.6,
             color=C_SLATE, linestyle="--", label="Biến đếm tiền sử gốc")
    ax2.plot(log_s["k"], log_s["ari_mean"], marker="s", markersize=5, linewidth=1.8,
             color=C_PRIMARY, label="Biến đổi log(1 + x)")
    ax2.axhline(0.5, color=C_RUST, linewidth=1.1, linestyle=":", label="Ngưỡng ổn định (0,50)")
    ax2.set_xticks([2, 3, 4, 5, 6])
    ax2.set_xlabel("Số cụm (k)")
    ax2.set_ylabel("Chỉ số Adjusted Rand Index (ARI)")
    ax2.set_title("B. Độ ổn định qua ba hạt giống ngẫu nhiên", loc="left", pad=8)
    ax2.set_ylim(-0.04, 0.96)
    ax2.legend(loc="lower right", fontsize=7.8)
    clean_axes(ax2, "y")

    fig.tight_layout(pad=1.6, w_pad=2.4)
    fig.savefig(OUT / "hinh_3_on_dinh_phan_cum.png", bbox_inches="tight")
    plt.close(fig)


def fig4_los_group_error() -> None:
    d_dummy = pd.read_csv(DELIV / "regression" / "test_dummy_los_groups.csv")
    d_rf = pd.read_csv(DELIV / "regression" / "test_random_forest_los_groups.csv")
    d_ridge = pd.read_csv(DELIV / "regression" / "test_ridge_1_los_groups.csv")

    labels = ["1–3 ngày\n(n = 9.772)", "4–7 ngày\n(n = 7.312)", "8–14 ngày\n(n = 3.069)"]
    x = np.arange(len(labels))
    w = 0.25

    fig, ax = plt.subplots(figsize=(8.0, 3.45))
    b1 = ax.bar(x - w, d_dummy["mae"], width=w, color=C_PRIMARY, label="Trung vị cố định (4 ngày)")
    b2 = ax.bar(x, d_rf["mae"], width=w, color=C_SLATE, label="Random Forest (tối ưu L2)")
    b3 = ax.bar(x + w, d_ridge["mae"], width=w, color=C_LIGHT, label="Hồi quy Ridge (tối ưu L2)")

    for bars in (b1, b2, b3):
        for rect in bars:
            h = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2, h + 0.12,
                    f"{h:.2f}".replace(".", ","), ha="center", va="bottom", fontsize=7.6, color=C_INK)

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 6.9)
    ax.set_ylabel("Sai số tuyệt đối trung bình (ngày)")
    ax.set_xlabel("Nhóm thời gian nằm viện thực tế trên tập kiểm thử")
    ax.set_title("Sai số dự báo thời gian nằm viện theo nhóm độ dài thực tế (tập kiểm thử, 20.153 lượt)", loc="left", pad=8)
    ax.legend(loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor=C_GRID)
    clean_axes(ax, "y")
    fig.tight_layout(pad=1.2)
    fig.savefig(OUT / "hinh_4_sai_so_los_nhom.png", bbox_inches="tight")
    plt.close(fig)


def fig5_mondrian_coverage() -> None:
    mdf = pd.read_csv(EXT / "los_mondrian_conformal.csv")
    models = [
        ("hgb_extension_489de08c27f3", "HistGradient\nBoosting (L1)"),
        ("catboost_cpu_deployed", "CatBoost\n(sâu 5, MAE)"),
        ("lgbm_full", "LightGBM\n(1.000 cây, L1)"),
        ("tabicl_full_e8", "TabICLv2\n(65k ngữ cảnh)"),
    ]
    global_cov, mond_cov = [], []
    for key, _ in models:
        sub = mdf[(mdf["model"] == key) & (mdf["slice"] == "elevated_gt4_1")]
        g_row = sub[sub["method"].str.startswith("global")].iloc[0]
        m_row = sub[sub["method"].str.startswith("mondrian")].iloc[0]
        global_cov.append(float(g_row["empirical_coverage"]) * 100.0)
        mond_cov.append(float(m_row["empirical_coverage"]) * 100.0)

    x = np.arange(len(models))
    w = 0.34
    fig, ax = plt.subplots(figsize=(8.0, 3.35))
    b1 = ax.bar(x - w / 2, global_cov, width=w, color=C_LIGHT, label="Ngưỡng dư số chung toàn tập")
    b2 = ax.bar(x + w / 2, mond_cov, width=w, color=C_PRIMARY, label="Phân tầng Mondrian theo mức dự báo")
    ax.axhline(80.0, color=C_RUST, linewidth=1.2, linestyle="--", label="Mức phủ danh nghĩa 80%")

    for bars in (b1, b2):
        for rect in bars:
            h = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2, h + 1.4,
                    f"{h:.1f}%".replace(".", ","), ha="center", va="bottom", fontsize=7.9, color=C_INK)

    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in models])
    ax.set_ylim(0, 96)
    ax.set_ylabel("Độ phủ thực nghiệm (%)")
    ax.set_title("Độ phủ khoảng dự báo 80% trên nhóm bệnh nhân dự kiến nằm dài (> 4,1 ngày)", loc="left", pad=8)
    ax.legend(loc="lower right", frameon=True, facecolor="#FFFFFF", edgecolor=C_GRID)
    clean_axes(ax, "y")
    fig.tight_layout(pad=1.2)
    fig.savefig(OUT / "hinh_5_do_phu_mondrian.png", bbox_inches="tight")
    plt.close(fig)


def fig6_confusion_matrix() -> None:
    details = json.loads((DELIV / "classification" / "test_random_forest_balanced_details.json").read_text(encoding="utf-8"))
    cm = np.array(details["confusion_matrix"], dtype=int)
    labels = ["Dưới 30 ngày\n(<30)", "Sau 30 ngày\n(>30)", "Chưa ghi nhận\n(NO)"]
    row_sums = cm.sum(axis=1, keepdims=True)
    cm_pct = cm / row_sums * 100.0

    fig, ax = plt.subplots(figsize=(5.6, 4.3))
    im = ax.imshow(cm_pct, cmap="Blues", vmin=0, vmax=70, aspect="auto")
    ax.set_xticks(range(3))
    ax.set_yticks(range(3))
    ax.set_xticklabels(labels)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Nhãn dự báo")
    ax.set_ylabel("Nhãn thực tế")
    ax.set_title("Ma trận nhầm lẫn trên tập kiểm thử (19.688 lượt)", loc="left", pad=10)

    for i in range(3):
        for j in range(3):
            val = cm[i, j]
            pct = cm_pct[i, j]
            color = "#FFFFFF" if pct > 42 else C_INK
            count_txt = f"{val:,}".replace(",", ".")
            pct_txt = f"{pct:.1f}%".replace(".", ",")
            ax.text(j, i, f"{count_txt}\n({pct_txt})", ha="center", va="center",
                    fontsize=9.0, fontweight="bold" if i == j else "normal", color=color)

    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Tỷ lệ theo hàng thực tế (%)", fontsize=8.4)
    cbar.ax.tick_params(labelsize=8.0)
    fig.tight_layout(pad=1.2)
    fig.savefig(OUT / "hinh_6_ma_tran_nham_lan.png", bbox_inches="tight")
    plt.close(fig)


def fig7_dca_and_calibration() -> None:
    dca = pd.read_csv(EXT / "decision_curve_analysis.csv")
    cb = dca[dca["model"] == "catboost_cpu_deployed"].sort_values("threshold")
    rf = dca[dca["model"] == "rf_balanced_base"].sort_values("threshold")
    ens = dca[dca["model"] == "nested_ensemble_cb_tabicl"].sort_values("threshold")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.55))

    # Left: Benefit curve (Decision Curve Analysis)
    mask = cb["threshold"] <= 0.35
    ax1.plot(cb.loc[mask, "threshold"] * 100, cb.loc[mask, "net_benefit_treat_all"],
             color=C_LIGHT, linestyle="--", linewidth=1.3, label="Can thiệp tất cả")
    ax1.axhline(0.0, color="#94A3B8", linestyle=":", linewidth=1.2, label="Không can thiệp")
    ax1.plot(rf.loc[rf["threshold"] <= 0.35, "threshold"] * 100, rf.loc[rf["threshold"] <= 0.35, "net_benefit_model"],
             color=C_AMBER, linewidth=1.6, label="Random Forest (Platt)")
    ax1.plot(cb.loc[mask, "threshold"] * 100, cb.loc[mask, "net_benefit_model"],
             color=C_PRIMARY, linewidth=1.8, label="CatBoost (Platt)")
    ax1.plot(ens.loc[ens["threshold"] <= 0.35, "threshold"] * 100, ens.loc[ens["threshold"] <= 0.35, "net_benefit_model"],
             color=C_RUST, linewidth=1.5, linestyle="-.", label="Tổ hợp CatBoost + TabICLv2")
    ax1.set_ylim(-0.015, 0.078)
    ax1.set_xlim(5, 35)
    ax1.set_xlabel("Ngưỡng xác suất kích hoạt can thiệp (%)")
    ax1.set_ylabel("Lợi ích ròng (Net Benefit)")
    ax1.set_title("A. Đường cong quyết định lâm sàng (DCA)", loc="left", pad=8)
    ax1.legend(loc="upper right", fontsize=7.6)
    clean_axes(ax1, "y")

    # Right: Threshold vs Recall & Flagged Rate for CatBoost Platt
    ax2.plot(cb["threshold"] * 100, cb["recall"] * 100, color=C_PRIMARY, linewidth=1.9,
             label="Tỷ lệ phát hiện ca tái nhập <30 (Recall)")
    ax2.plot(cb["threshold"] * 100, cb["flagged_rate"] * 100, color=C_SLATE, linewidth=1.7, linestyle="--",
             label="Tỷ lệ hồ sơ cần theo dõi sớm")
    ax2.plot(cb["threshold"] * 100, cb["precision"] * 100, color=C_AMBER, linewidth=1.6, linestyle="-.",
             label="Tỷ lệ cảnh báo đúng (Precision)")
    ax2.axvline(15, color=C_RUST, linewidth=1.0, linestyle=":")
    ax2.text(15.6, 48, "Ngưỡng 15%", fontsize=7.4, color=C_RUST, va="center")
    ax2.set_xlim(5, 40)
    ax2.set_ylim(0, 112)
    ax2.set_xlabel("Ngưỡng xác suất kích hoạt can thiệp (%)")
    ax2.set_ylabel("Tỷ lệ (%)")
    ax2.set_title("B. Đánh đổi vận hành theo ngưỡng (CatBoost Platt)", loc="left", pad=8)
    ax2.legend(loc="upper right", fontsize=7.2, frameon=True, facecolor="#FFFFFF", edgecolor=C_GRID)
    clean_axes(ax2, "y")

    fig.tight_layout(pad=1.6, w_pad=2.4)
    fig.savefig(OUT / "hinh_7_duong_cong_quyet_dinh.png", bbox_inches="tight")
    plt.close(fig)


def fig8_shap_top12() -> None:
    df = pd.read_csv(EXT / "shap_global_top20.csv").head(12).copy()
    labels = {
        "number__number_inpatient": "Số lượt nội trú năm trước",
        "category__discharge_disposition_id_1": "Xuất viện về nhà tự theo dõi",
        "number__number_diagnoses": "Tổng số chẩn đoán ghi nhận",
        "number__age": "Nhóm tuổi người bệnh",
        "number__num_medications": "Số loại thuốc sử dụng trong đợt",
        "category__diag_1_group_Circulatory": "Chẩn đoán chính nhóm tim mạch",
        "number__number_emergency": "Số lượt cấp cứu năm trước",
        "number__time_in_hospital": "Số ngày nằm viện đợt hiện tại",
        "number__num_lab_procedures": "Số xét nghiệm đã thực hiện",
        "category__diag_1_group_Respiratory": "Chẩn đoán chính nhóm hô hấp",
        "category__diabetesMed_Yes": "Có dùng thuốc đái tháo đường",
        "category__discharge_disposition_id_5": "Chuyển cơ sở điều trị nội trú khác",
    }
    df["label"] = df["feature"].map(labels)
    df = df.iloc[::-1].reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(8.6, 3.85))
    y = np.arange(len(df))
    colors = [C_PRIMARY if i >= len(df) - 2 else C_SLATE for i in range(len(df))]
    ax.barh(y, df["mean_abs_shap_early30"], color=colors, height=0.66)
    ax.set_yticks(y)
    ax.set_yticklabels(df["label"])
    ax.set_xlim(0, 0.215)
    ax.set_xlabel("Giá trị |SHAP| trung bình trên lớp tái nhập viện dưới 30 ngày")
    ax.set_title("12 yếu tố ảnh hưởng lớn nhất tới dự báo tái nhập viện sớm (CatBoost)", loc="left", pad=8)
    for yi, val in zip(y, df["mean_abs_shap_early30"]):
        ax.text(val + 0.0025, yi, f"{val:.4f}".replace(".", ","), va="center", fontsize=7.9, color=C_INK)
    clean_axes(ax, "x")
    fig.tight_layout(pad=1.2)
    fig.savefig(OUT / "hinh_8_muc_do_anh_huong_shap.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    setup_style()
    fig1_source_distributions()
    fig2_missingness()
    fig3_clustering_stability()
    fig4_los_group_error()
    fig5_mondrian_coverage()
    fig6_confusion_matrix()
    fig7_dca_and_calibration()
    fig8_shap_top12()
    files = sorted(OUT.glob("*.png"))
    print(f"Generated {len(files)} Vietnamese publication figures in {OUT}:")
    for p in files:
        print(f"  - {p.name} ({p.stat().st_size / 1024:.1f} KiB)")


if __name__ == "__main__":
    main()
