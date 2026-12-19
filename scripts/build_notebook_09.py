"""Build and execute notebooks/09_gpu_calibration_conformal_shap.ipynb from aggregate GPU extension outputs."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import nbformat
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def build_notebook() -> nbformat.NotebookNode:
    nb = nbformat.v4.new_notebook()
    nb.metadata["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    nb.metadata["language_info"] = {"name": "python", "version": "3.13"}
    nb.metadata["aggregate_only"] = True
    nb.metadata["extension_source"] = "reports/extensions/colab_ultra"

    cells = [
        nbformat.v4.new_markdown_cell(
            "# Notebook 09 — Mở rộng Đa GPU, Tối ưu Kiến trúc, Hiệu chỉnh Xác suất, Công bằng Phân nhóm, Conformal LOS & TreeSHAP\n\n"
            "- **Phạm vi dữ liệu:** Chỉ sử dụng đúng 5 fold bệnh nhân đóng băng của tập *development* từ lượt gốc `fd45891cfdd2` "
            "(**79.655** lượt phân lớp tái nhập viện / **81.613** lượt hồi quy LOS). **Tuyệt đối không chạm tập test gốc** để chọn mô hình, hiệu chỉnh xác suất hay đặt ngưỡng.\n"
            "- **Tài nguyên tính toán:** Google Colab Tesla T4 (`sm_75`, 20/20 fold LOS) kết hợp NVIDIA GeForce RTX 5080 (`sm_120`, 25/25 fold Readmission + đo hiệu năng GPU + Stages 2–5), quản lý cấu hình chuyên biệt theo phần cứng tại `src/patient_risk/experiments/gpu_profiles.py`.\n"
            "- **Tính tự chứa:** Notebook này đọc trực tiếp các bảng tổng hợp và biểu đồ trong `reports/extensions/colab_ultra/`; không cần GPU, dữ liệu gốc hay trọng số pretrained để mở hoặc chạy lại."
        ),
        nbformat.v4.new_code_cell(
            "from pathlib import Path\n"
            "import json\n"
            "import pandas as pd\n"
            "from IPython.display import Image, display\n\n"
            "ROOT = Path.cwd().resolve()\n"
            "if ROOT.name == 'notebooks':\n"
            "    ROOT = ROOT.parent\n"
            "EXT = ROOT / 'reports' / 'extensions' / 'colab_ultra'\n"
            "assert EXT.is_dir(), f'Missing {EXT}'\n"
            "print('Aggregate directory:', EXT)\n"
            "print('Available files:', sorted(p.name for p in EXT.iterdir() if p.is_file()))"
        ),
        nbformat.v4.new_markdown_cell(
            "## 1. Đo kiểm Tối ưu Hóa Phần cứng GPU (Baseline vs Hồ sơ Blackwell RTX 5080)\n\n"
            "Mô-đun `gpu_profiles.py` tự nhận diện Compute Capability (`sm_75` T4, `sm_80` A100, `sm_89` L4, `sm_90` H100, `sm_120` Blackwell RTX 5080), "
            "VRAM khả dụng (tính cả hao hụt Windows WDDM ~2 GiB) và hỗ trợ `BF16/TF32/FlashAttention-3`. "
            "Bảng dưới trình bày kết quả đo đồng bộ CUDA (warmup + 3 lần lặp) trên RTX 5080 Fold 0."
        ),
        nbformat.v4.new_code_cell(
            "bench_df = pd.read_csv(EXT / 'gpu_perf_benchmark.csv')\n"
            "display(bench_df[['workload', 'variant', 'context_rows', 'eval_rows', 'median_seconds', 'throughput_rows_per_sec', 'peak_vram_mib', 'speedup_vs_baseline', 'early_ap', 'mean_abs_prob_diff_vs_fp32']])"
        ),
        nbformat.v4.new_markdown_cell(
            "## 2. Tổng hợp 5-Fold Development CV đầy đủ (GBDT, TabICLv2, TabICLv2 + Skrub GapEncoder, TabPFN v2 & Tổ hợp Lồng)\n\n"
            "So sánh đầy đủ giữa baseline gốc (`rf_balanced_base`, `dummy_median`), mô hình CatBoost CPU đang phục vụ (`452996191a04`), "
            "các mô hình GPU (`catboost_gpu_d7_1200`, `catboost_gpu_multiq`, `lgbm_full`, `tabicl_full_e8`, `tabicl_topics_e8` với Skrub `GapEncoder(12)` cho `medical_specialty`, `tabpfn_ctx10k_e8`) "
            "và tổ hợp lồng không rò rỉ 5 fold (`nested_ensemble`)."
        ),
        nbformat.v4.new_code_cell(
            "cv_all = pd.read_csv(EXT / 'cv_summary_all.csv')\n"
            "print('=== READMISSION (5-Fold Dev CV, n=79,655) ===')\n"
            "display(cv_all[cv_all['task'] == 'readmission'][['model', 'macro_f1_mean', 'macro_f1_std', 'early_ap_mean', 'early_recall_oof', 'early_precision_oof']].sort_values('macro_f1_mean', ascending=False))\n"
            "print('\\n=== LENGTH OF STAY (5-Fold Dev CV, n=81,613) ===')\n"
            "display(cv_all[cv_all['task'] == 'los'][['model', 'mae_mean', 'mae_std', 'rmse_mean']].sort_values('mae_mean'))"
        ),
        nbformat.v4.new_code_cell(
            "ens_df = pd.read_csv(EXT / 'ensemble_oof_summary.csv')\n"
            "display(ens_df)"
        ),
        nbformat.v4.new_markdown_cell(
            "## 3. Hiệu chỉnh Xác suất Lồng (Platt & Isotonic) & Phân tầng Top-K% (<30)\n\n"
            "Các mô hình cân bằng trọng số lớp (`Balanced`) đẩy điểm dự báo lớp `<30` lên quá cao (Raw ECE ~`0.18–0.20`). "
            "Hiệu chỉnh lồng theo từng fold (không rò rỉ) hạ ECE xuống `<0.004` (Platt) và `0.0005` (Isotonic), giúp triển khai phân tầng can thiệp Top-5%/10%/20% có ý nghĩa lâm sàng (Lift Top-5% đạt `~2.96×`)."
        ),
        nbformat.v4.new_code_cell(
            "cal_df = pd.read_csv(EXT / 'calibration_and_topk.csv')\n"
            "display(cal_df[['model', 'calibration', 'early_ap', 'brier_score', 'ece_10bin', 'recall_top5pct', 'precision_top5pct', 'lift_top5pct', 'recall_top10pct', 'lift_top10pct', 'recall_top20pct']])\n"
            "display(Image(filename=str(EXT / 'calibration_curve.png')))\n"
            "display(Image(filename=str(EXT / 'operating_points.png')))"
        ),
        nbformat.v4.new_markdown_cell(
            "## 4. Phân tích Đường cong Quyết định Lâm sàng (Decision Curve Analysis — DCA)\n\n"
            "Đánh giá lợi ích ròng lâm sàng (**Net Benefit**) và số ca can thiệp không cần thiết tránh được trên 100 bệnh nhân so với chiến lược mặc định *Can thiệp tất cả (Treat All)* và *Không can thiệp (Treat None)* trên dải ngưỡng xác suất `5%–35%`."
        ),
        nbformat.v4.new_code_cell(
            "dca_df = pd.read_csv(EXT / 'decision_curve_analysis.csv')\n"
            "key_th = [0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30]\n"
            "display(dca_df[dca_df['threshold'].isin(key_th) & dca_df['model'].isin(['rf_balanced_base', 'catboost_cpu_deployed', 'catboost_gpu_d7_1200', 'nested_ensemble_cb_tabicl'])][['model', 'threshold', 'net_benefit_model', 'net_benefit_treat_all', 'net_gain_vs_best_default', 'interventions_avoided_per_100', 'flagged_rate', 'recall', 'precision', 'lift']])\n"
            "display(Image(filename=str(EXT / 'decision_curve.png')))"
        ),
        nbformat.v4.new_markdown_cell(
            "## 5. Kiểm toán Công bằng & Hiệu chỉnh theo Phân nhóm Bệnh nhân (Subgroup Fairness & Calibration Audit)\n\n"
            "Kiểm tra độ phân tách (`early_ap`, `macro_f1`) và sai số hiệu chỉnh (`calibrated_ece`, `calibrated_brier`) theo 4 trục lâm sàng: "
            "nhóm tuổi (`age_band`), giới tính (`gender`), chủng tộc (`race`), và tiền sử nhập viện (`prior_inpatient: 0 / 1 / 2+`)."
        ),
        nbformat.v4.new_code_cell(
            "fair_df = pd.read_csv(EXT / 'subgroup_fairness_calibration.csv')\n"
            "focus = fair_df[fair_df['model'].isin(['catboost_cpu_deployed', 'catboost_gpu_d7_1200', 'nested_ensemble_cb_tabicl'])]\n"
            "display(focus.pivot_table(index=['subgroup_feature', 'subgroup', 'encounters', 'early_prevalence'], columns='model', values=['early_ap', 'calibrated_ece']).round(4))\n"
            "display(Image(filename=str(EXT / 'subgroup_fairness.png')))"
        ),
        nbformat.v4.new_markdown_cell(
            "## 6. Khoảng Dự báo Conformal & Mondrian Conformal 80% cho Số ngày Nằm viện (LOS)\n\n"
            "Conformal toàn cục (Global Conformal / CQR) đạt độ phủ chung ~80% nhưng bị **thiếu độ phủ nghiêm trọng ở tầng dự báo nguy cơ cao `elevated_gt4_1` (`predicted_days > 4.1`)** "
            "(chỉ đạt `63.01%` trên `hgb_extension_489de08c27f3` và `67.39%` trên `catboost_cpu_deployed`). "
            "**Mondrian Conformal** tách ngưỡng dư số theo 3 tầng dự báo (`<3.3`, `3.3–4.1`, `>4.1` ngày) hoàn toàn trong từng fold huấn luyện, "
            "kéo độ phủ tầng ca nặng lên sát **`79.72%–80.06%`** đồng thời thu hẹp khoảng dự báo ở nhóm nhẹ (`<3.3` ngày)."
        ),
        nbformat.v4.new_code_cell(
            "cqr_df = pd.read_csv(EXT / 'los_quantile_conformal.csv')\n"
            "display(cqr_df)\n"
            "mond_df = pd.read_csv(EXT / 'los_mondrian_conformal.csv')\n"
            "print('=== Global vs Mondrian Conformal 80% across Predicted-LOS Strata ===')\n"
            "display(mond_df[mond_df['slice_type'].isin(['overall', 'pred_stratum']) & mond_df['model'].isin(['hgb_extension_489de08c27f3', 'catboost_cpu_deployed', 'lgbm_full', 'tabicl_full_e8'])])\n"
            "display(Image(filename=str(EXT / 'los_prediction_intervals.png')))"
        ),
        nbformat.v4.new_markdown_cell(
            "## 7. Đóng các Mục Đặc tả Mở rộng (Ablation Nhãn Cụm, Đối chiếu FP-Growth/Apriori + Jaccard, và TreeSHAP)\n\n"
            "- **Đặc tả 5.4:** Bổ sung nhãn cụm Gower K-Medoids (`k=3`) học hoàn toàn trong fold huấn luyện vào Random Forest phân lớp.\n"
            "- **Đặc tả 4 & 5.2:** Khẳng định FP-Growth và Apriori khớp chính xác 100% tập mục phổ biến ở cả hai cấp (`group`: 22, `icd3`: 37), kèm ma trận Jaccard cặp nhóm bệnh và kiểm tra luật `Chẩn đoán → Thuốc`.\n"
            "- **Giải thích mô hình:** CatBoost TreeSHAP toàn cục (Top-20) và 3 hồ sơ ca bệnh minh họa (`TP`, `FP`, `FN`)."
        ),
        nbformat.v4.new_code_cell(
            "ab_df = pd.read_csv(EXT / 'cluster_feature_ablation.csv')\n"
            "print('=== Spec 5.4: In-fold Gower K-Medoids Cluster Ablation ===')\n"
            "display(ab_df.groupby('variant')[['macro_f1', 'early_ap']].agg(['mean', 'std']).round(4))\n\n"
            "assoc = json.loads((EXT / 'association_apriori_jaccard.json').read_text(encoding='utf-8'))\n"
            "print('FP-Growth == Apriori exact match -> group:', assoc['group_fpgrowth_apriori_exact_match'], "
            "f\"({assoc['group_frequent_itemsets_count']} itemsets) | icd3:\", assoc['icd3_fpgrowth_apriori_exact_match'], "
            "f\"({assoc['icd3_frequent_itemsets_count']} itemsets)\")\n"
            "print('diag -> med rules (conf>=0.60, lift>1.05):', len(assoc['diag_to_med_rules_lift_gt_1_05']))\n"
            "display(pd.DataFrame(assoc['top10_jaccard_diagnosis_pairs']))"
        ),
        nbformat.v4.new_code_cell(
            "shap_top = pd.read_csv(EXT / 'shap_global_top20.csv')\n"
            "display(shap_top.head(15))\n"
            "display(Image(filename=str(EXT / 'shap_summary.png')))\n\n"
            "cases = json.loads((EXT / 'shap_case_studies.json').read_text(encoding='utf-8'))\n"
            "for tag, info in cases.items():\n"
            "    print(f\"\\n--- {tag} | encounter_id={info['encounter_id']} | true={info['true_label']} | pred={info['predicted_label']} | score_<30={info['early30_score']} ---\")\n"
            "    display(pd.DataFrame(info['top_contributions']))"
        ),
    ]
    nb.cells = cells
    return nb


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    out_path = ROOT / "notebooks" / "09_gpu_calibration_conformal_shap.ipynb"
    nb = build_notebook()

    cache_dir = ROOT / "artifacts" / "cache" / "nb09"
    cache_dir.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        MPLCONFIGDIR=str(cache_dir / "mpl"),
        IPYTHONDIR=str(cache_dir / "ipython"),
        TEMP=str(cache_dir / "tmp"),
        TMP=str(cache_dir / "tmp"),
    )
    (cache_dir / "tmp").mkdir(parents=True, exist_ok=True)

    km = KernelManager(
        kernel_name="python3",
        ip="127.0.0.1",
        kernel_spec_manager=KernelSpecManager(kernel_dirs=[]),
    )
    client = NotebookClient(nb, km=km, timeout=180, allow_errors=False)
    client.execute(cwd=str(ROOT / "notebooks"), env=env, cleanup_kc=True)

    # Normalize & validate notebook schema
    nb = nbformat.v4.upgrade(nb)
    _, nb = nbformat.validator.normalize(nb)
    nbformat.validate(nb)

    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    assert code_cells and all(c.execution_count is not None for c in code_cells), "Unexecuted code cell"
    assert not any(o.output_type == "error" for c in code_cells for o in c.outputs), "Error output in notebook"
    img_count = sum(1 for c in code_cells for o in c.outputs if "image/png" in o.get("data", {}))

    nbformat.write(nb, out_path)
    print(f"Wrote executed {out_path} ({len(code_cells)} code cells, {img_count} embedded PNGs, 0 errors)", flush=True)


if __name__ == "__main__":
    main()
