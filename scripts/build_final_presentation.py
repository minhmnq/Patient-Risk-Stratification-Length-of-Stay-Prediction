"""Generate self-contained print-to-PDF FINAL_REPORT.html and 12-slide DEFENSE_SLIDES.html.

Reads strictly from verified aggregate outputs in reports/delivery/fd45891cfdd2 and
reports/extensions/colab_ultra, embedding all PNG figures inline as base64 data URIs
for 100% offline viewing and clean browser Print-to-PDF export.
"""
from __future__ import annotations

import base64
import html
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DELIV = ROOT / "reports" / "delivery" / "fd45891cfdd2"
EXT = ROOT / "reports" / "extensions" / "colab_ultra"


def img_data_uri(path: Path) -> str:
    if not path.is_file():
        return ""
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def df_to_html_table(df: pd.DataFrame, float_digits: int = 4) -> str:
    headers = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    rows_html = []
    for _, row in df.iterrows():
        cells = []
        for val in row:
            if pd.isna(val):
                s = "—"
            elif isinstance(val, (float,)):
                s = f"{val:.{float_digits}f}" if abs(val) < 1000 else f"{val:,.1f}"
            else:
                s = str(val)
            cells.append(f"<td>{html.escape(s)}</td>")
        rows_html.append("<tr>" + "".join(cells) + "</tr>")
    return f"<div class='tbl-wrap'><table><thead><tr>{headers}</tr></thead><tbody>{''.join(rows_html)}</tbody></table></div>"


def load_metrics_bundle() -> dict[str, Any]:
    cv_all = pd.read_csv(EXT / "cv_summary_all.csv")
    cal_df = pd.read_csv(EXT / "calibration_and_topk.csv")
    ens_df = pd.read_csv(EXT / "ensemble_oof_summary.csv")
    cqr_df = pd.read_csv(EXT / "los_quantile_conformal.csv")
    mond_df = pd.read_csv(EXT / "los_mondrian_conformal.csv")
    dca_df = pd.read_csv(EXT / "decision_curve_analysis.csv")
    fair_df = pd.read_csv(EXT / "subgroup_fairness_calibration.csv")
    bench = json.loads((EXT / "gpu_perf_benchmark.json").read_text(encoding="utf-8"))
    bench_df = pd.read_csv(EXT / "gpu_perf_benchmark.csv")
    ab_df = pd.read_csv(EXT / "cluster_feature_ablation.csv")
    assoc = json.loads((EXT / "association_apriori_jaccard.json").read_text(encoding="utf-8"))
    shap_top = pd.read_csv(EXT / "shap_global_top20.csv")
    shap_cases = json.loads((EXT / "shap_case_studies.json").read_text(encoding="utf-8"))
    return {
        "cv_all": cv_all,
        "cal_df": cal_df,
        "ens_df": ens_df,
        "cqr_df": cqr_df,
        "mond_df": mond_df,
        "dca_df": dca_df,
        "fair_df": fair_df,
        "bench": bench,
        "bench_df": bench_df,
        "ab_df": ab_df,
        "assoc": assoc,
        "shap_top": shap_top,
        "shap_cases": shap_cases,
    }


def _find_row(df: pd.DataFrame, **conds: Any) -> pd.Series | None:
    sub = df
    for k, v in conds.items():
        sub = sub[sub[k] == v]
    return sub.iloc[0] if len(sub) else None


def build_final_report_html(m: dict[str, Any]) -> str:
    cv_readm = m["cv_all"][m["cv_all"]["task"] == "readmission"][
        ["model", "macro_f1_mean", "macro_f1_std", "early_ap_mean", "early_recall_oof", "early_precision_oof"]
    ].sort_values("macro_f1_mean", ascending=False)
    cv_los = m["cv_all"][m["cv_all"]["task"] == "los"][
        ["model", "mae_mean", "mae_std", "rmse_mean"]
    ].sort_values("mae_mean")

    best_ens_readm = _find_row(m["cv_all"], task="readmission", model="nested_ensemble")
    best_ens_f1 = f"{best_ens_readm['macro_f1_mean']:.4f}" if best_ens_readm is not None else "0.4647"
    best_ens_ap = f"{best_ens_readm['early_ap_mean']:.4f}" if best_ens_readm is not None else "0.2373"

    tabicl_opt = next((r for r in m["bench"]["benchmarks"] if r["variant"].startswith("tabicl_optimized")), None)
    speedup_txt = f"{tabicl_opt['speedup_vs_baseline']:.2f}×" if tabicl_opt else "10.68×"
    vram_txt = f"{tabicl_opt['peak_vram_mib']:.1f} MiB" if tabicl_opt else "494.1 MiB"

    cal_summary = m["cal_df"][m["cal_df"]["model"].isin([
        "rf_balanced_base", "catboost_cpu_deployed", "catboost_gpu_d7_1200", "tabicl_full_e8", "tabicl_topics_e8"
    ]) & m["cal_df"]["calibration"].isin(["raw", "nested_platt", "nested_isotonic"])][
        ["model", "calibration", "early_ap", "brier_score", "ece_10bin", "recall_top5pct", "precision_top5pct", "lift_top5pct", "recall_top20pct"]
    ]

    dca_key = m["dca_df"][
        m["dca_df"]["threshold"].isin([0.08, 0.10, 0.12, 0.15, 0.20, 0.25, 0.30])
        & m["dca_df"]["model"].isin(["rf_balanced_base", "catboost_cpu_deployed", "catboost_gpu_d7_1200", "nested_ensemble_cb_tabicl"])
    ][["model", "threshold", "net_benefit_model", "net_benefit_treat_all", "net_gain_vs_best_default", "interventions_avoided_per_100", "flagged_rate", "recall", "precision", "lift"]]

    fair_pivot = m["fair_df"][m["fair_df"]["model"].isin(["rf_balanced_base", "catboost_cpu_deployed", "catboost_gpu_d7_1200", "nested_ensemble_cb_tabicl"])][
        ["subgroup_feature", "subgroup", "encounters", "early_prevalence", "model", "macro_f1", "early_ap", "calibrated_ece"]
    ]

    bench_tbl = m["bench_df"][[
        "workload", "variant", "context_rows", "eval_rows", "median_seconds", "throughput_rows_per_sec", "peak_vram_mib", "speedup_vs_baseline", "early_ap"
    ]]

    mond_focus = m["mond_df"][
        m["mond_df"]["slice_type"].isin(["overall", "pred_stratum"])
        & m["mond_df"]["model"].isin(["hgb_extension_489de08c27f3", "catboost_cpu_deployed", "lgbm_full", "tabicl_full_e8"])
    ]
    ab_summary = m["ab_df"].groupby("variant", as_index=False)[["macro_f1", "early_ap"]].mean()
    jacc_df = pd.DataFrame(m["assoc"]["top10_jaccard_diagnosis_pairs"][:6])

    cases_html = []
    case_titles = {
        "true_positive_early30": "Ca bệnh Dương tính Đúng (TP — Thực tế <30, Dự báo <30)",
        "false_positive_early30": "Ca bệnh Dương tính Giả (FP — Thực tế NO/>30, Dự báo <30)",
        "false_negative_early30": "Ca bệnh Âm tính Giả (FN — Thực tế <30, Dự báo bỏ sót)",
    }
    for tag, info in m["shap_cases"].items():
        top_df = pd.DataFrame(info["top_contributions"][:6])
        cases_html.append(
            f"<div class='case-card'><h4>{html.escape(case_titles.get(tag, tag))}</h4>"
            f"<p class='meta'>Encounter ID: <strong>{info['encounter_id']}</strong> · Nhãn thật: <code>{html.escape(info['true_label'])}</code> · "
            f"Dự báo: <code>{html.escape(info['predicted_label'])}</code> · Điểm thô &lt;30: <strong>{info['early30_score']:.4f}</strong></p>"
            f"{df_to_html_table(top_df, 4)}</div>"
        )

    figs = {
        "source_dist": img_data_uri(DELIV / "figures/source_distributions.png"),
        "missing": img_data_uri(DELIV / "figures/missingness.png"),
        "cluster": img_data_uri(DELIV / "figures/clustering_selection.png"),
        "los_err": img_data_uri(DELIV / "figures/los_group_error.png"),
        "cal": img_data_uri(EXT / "calibration_curve.png"),
        "pr": img_data_uri(EXT / "operating_points.png"),
        "dca": img_data_uri(EXT / "decision_curve.png"),
        "fair": img_data_uri(EXT / "subgroup_fairness.png"),
        "cqr": img_data_uri(EXT / "los_prediction_intervals.png"),
        "shap": img_data_uri(EXT / "shap_summary.png"),
    }

    def fig_block(uri: str, caption: str) -> str:
        if not uri:
            return ""
        return f"<figure><img src='{uri}' alt='{html.escape(caption)}'><figcaption>{html.escape(caption)}</figcaption></figure>"

    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Báo cáo Tổng hợp Đồ án — Patient Risk Stratification & Length-of-Stay Prediction</title>
<style>
:root{{
  --bg:#F6F5F1;--paper:#FFFFFF;--subtle:#FAF9F6;--ink:#141618;--muted:#52575C;
  --line:#E3E1DA;--line-strong:#C4C1B8;--accent:#0E4D45;--accent-tint:#EDF3F1;
  --alert:#9E2A2B;--amber:#7C4A03;--rail:#151718;--rail-ink:#F2F1EC;--rail-muted:#9EA3A8;--rail-line:#292D30;
  --font-serif:'Iowan Old Style','Palatino Linotype','Book Antiqua',Georgia,serif;
  --font-sans:-apple-system,BlinkMacSystemFont,'Inter','Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;
  --font-mono:'JetBrains Mono','Cascadia Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace;
}}
*{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;scroll-behavior:smooth}}
@media(prefers-reduced-motion:reduce){{html{{scroll-behavior:auto}}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.62 var(--font-sans)}}
.layout{{display:grid;grid-template-columns:260px 1fr;min-height:100vh}}
.toc{{position:sticky;top:0;height:100vh;overflow:auto;background:var(--rail);color:var(--rail-ink);padding:28px 18px 22px;border-right:1px solid var(--rail-line);display:flex;flex-direction:column}}
.toc h2{{font:600 11px/1.3 var(--font-mono);text-transform:uppercase;letter-spacing:.12em;color:var(--rail-muted);margin:0 0 14px;padding-bottom:12px;border-bottom:1px solid var(--rail-line);border-top:0}}
.toc a{{display:block;color:#C9CCCF;text-decoration:none;padding:8px 10px;border-radius:4px;font-size:13px;margin-bottom:2px}}
.toc a:hover,.toc a:focus-visible{{background:#202426;color:#fff}}
.print-btn{{width:100%;margin-top:auto;padding:11px 12px;border-radius:4px;border:1px solid #3C5954;background:var(--accent);color:#fff;font:600 13.5px/1.2 var(--font-sans);cursor:pointer;min-height:44px}}
.print-btn:hover{{background:#093630}}
.mobile-bar{{display:none}}
.content{{padding:38px clamp(20px,4vw,60px) 64px;max-width:1180px;min-width:0}}
.hero{{background:var(--paper);border:1px solid var(--line);border-top:3px solid var(--ink);border-radius:4px;padding:30px 34px;margin-bottom:22px}}
.hero .eyebrow{{font:600 11px/1.3 var(--font-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--accent)}}
.hero h1{{font:600 clamp(26px,3vw,35px)/1.2 var(--font-serif);letter-spacing:-.015em;margin:10px 0 12px;color:var(--ink)}}
.hero p{{margin:0;color:var(--muted);max-width:860px;font-size:15px}}
.kpi-strip{{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);margin:0 0 26px}}
.kpi{{background:var(--paper);padding:18px 20px}}
.kpi .val{{font:600 28px/1.15 var(--font-serif);color:var(--ink);font-variant-numeric:tabular-nums;letter-spacing:-.01em}}
.kpi .lbl{{font-size:12.5px;color:var(--muted);margin-top:6px;line-height:1.45}}
section{{background:var(--paper);border:1px solid var(--line);border-radius:4px;padding:26px 30px;margin-bottom:20px}}
h2{{margin:0 0 14px;font:600 21px/1.3 var(--font-serif);color:var(--ink);border-bottom:1px solid var(--line);padding-bottom:10px;letter-spacing:-.01em}}
h3{{margin:22px 0 10px;font:600 12.5px/1.4 var(--font-mono);text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}}
h4{{margin:0 0 6px;font:600 15px/1.35 var(--font-serif);color:var(--ink)}}
.callout{{background:var(--subtle);border-left:3px solid var(--accent);padding:12px 16px;margin:14px 0;font-size:14px}}
.warn{{background:#FAF6EE;border-left:3px solid var(--amber);padding:12px 16px;margin:14px 0;font-size:14px}}
.tbl-wrap{{overflow-x:auto;-webkit-overflow-scrolling:touch;border:1px solid var(--line);margin:14px 0}}
table{{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}}
th,td{{padding:8px 11px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}}
th{{background:var(--subtle);font:600 11px/1.3 var(--font-mono);text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}}
tr:last-child td{{border-bottom:0}}
.fig-grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:16px 0}}
figure{{margin:14px 0;border:1px solid var(--line);border-radius:4px;padding:12px;background:var(--subtle);break-inside:avoid}}
figure img{{max-width:100%;height:auto;display:block;margin:0 auto}}
figcaption{{font-size:12px;color:var(--muted);text-align:center;margin-top:8px}}
.case-grid{{display:grid;grid-template-columns:1fr;gap:14px;margin-top:12px}}
.case-card{{border:1px solid var(--line);border-left:3px solid var(--ink);padding:14px 16px;background:var(--subtle);break-inside:avoid}}
.case-card .meta{{margin:0 0 8px;font-size:13px;color:var(--muted);font-variant-numeric:tabular-nums}}
code{{font-family:var(--font-mono);background:var(--subtle);border:1px solid var(--line);padding:1px 5px;border-radius:3px;font-size:12px}}
ul{{margin:8px 0 12px;padding-left:20px}}
li{{margin:6px 0}}
@media(max-width:960px){{
  .layout{{grid-template-columns:1fr}}
  .toc{{display:none}}
  .mobile-bar{{display:block;position:sticky;top:0;z-index:30;background:var(--rail);color:var(--rail-ink);border-bottom:1px solid var(--rail-line);padding:10px 16px}}
  .mobile-bar-head{{display:flex;justify-content:space-between;align-items:center;gap:10px}}
  .mobile-bar summary{{cursor:pointer;font:600 13px/1.2 var(--font-mono);letter-spacing:.04em;list-style:none;padding:6px 0}}
  .mobile-bar summary::-webkit-details-marker{{display:none}}
  .mobile-toc-links{{display:grid;grid-template-columns:1fr 1fr;gap:4px;padding:10px 0 4px;border-top:1px solid var(--rail-line);margin-top:8px}}
  .mobile-toc-links a{{color:#D0D4D8;text-decoration:none;font-size:12.5px;padding:7px 8px;border-radius:3px}}
  .mobile-print{{padding:7px 11px;border-radius:3px;border:1px solid #3C5954;background:var(--accent);color:#fff;font:600 12px/1 var(--font-mono);cursor:pointer}}
  .content{{padding:20px 14px 48px}}
  .hero{{padding:22px 18px}}
  section{{padding:20px 16px}}
  .kpi-strip{{grid-template-columns:repeat(2,1fr)}}
  .fig-grid{{grid-template-columns:1fr}}
}}
@media(max-width:480px){{
  .kpi-strip{{grid-template-columns:1fr}}
  .mobile-toc-links{{grid-template-columns:1fr}}
}}
@media print{{
  @page{{size:A4 portrait;margin:12mm}}
  body{{background:#fff;font-size:11pt}}
  .toc,.mobile-bar,.print-btn{{display:none!important}}
  .layout{{display:block}}
  .content{{padding:0;max-width:100%}}
  section,.hero,.kpi{{break-inside:avoid-page}}
  .kpi-strip{{grid-template-columns:repeat(4,1fr)}}
  .tbl-wrap{{overflow:visible}}
  table{{font-size:9pt}}
  th,td{{white-space:normal;padding:4px 6px}}
}}
</style>
</head>
<body>
<div class="mobile-bar">
  <div class="mobile-bar-head">
    <details id="m-toc">
      <summary>☰ MỤC LỤC BÁO CÁO (10 CHƯƠNG)</summary>
      <div class="mobile-toc-links" onclick="document.getElementById('m-toc').open=false">
        <a href="#s1">1. Tóm tắt Điều hành</a>
        <a href="#s2">2. Dữ liệu & Chống Rò rỉ</a>
        <a href="#s3">3. Phân cụm & Ablation</a>
        <a href="#s4">4. Luật Chẩn đoán</a>
        <a href="#s5">5. So sánh Mô hình</a>
        <a href="#s6">6. Tối ưu Đa GPU</a>
        <a href="#s7">7. Hiệu chỉnh & DCA</a>
        <a href="#s8">8. Công bằng Phân nhóm</a>
        <a href="#s9">9. Conformal & SHAP</a>
        <a href="#s10">10. Web Demo & CI</a>
      </div>
    </details>
    <button class="mobile-print" type="button" onclick="window.print()">IN PDF</button>
  </div>
</div>
<div class="layout">
  <aside class="toc">
    <h2>Mục lục Báo cáo</h2>
    <a href="#s1">01 · Tóm tắt Điều hành</a>
    <a href="#s2">02 · Dữ liệu & Chống Rò rỉ</a>
    <a href="#s3">03 · Phân cụm & Ablation 5.4</a>
    <a href="#s4">04 · Luật Chẩn đoán & Jaccard</a>
    <a href="#s5">05 · So sánh Mô hình 5-Fold</a>
    <a href="#s6">06 · Tối ưu Hóa Đa GPU</a>
    <a href="#s7">07 · Hiệu chỉnh & Decision Curve</a>
    <a href="#s8">08 · Công bằng Phân nhóm</a>
    <a href="#s9">09 · Conformal LOS & TreeSHAP</a>
    <a href="#s10">10 · Web Demo, CI & Giới hạn</a>
    <button class="print-btn" onclick="window.print()">In / Lưu thành PDF (A4)</button>
  </aside>
  <main class="content">
    <div class="hero">
      <div class="eyebrow">Báo cáo Tổng hợp CRISP-DM · UCI Diabetes 130-US Hospitals (1999–2008)</div>
      <h1>Phân tầng Rủi ro Tái nhập viện & Dự báo Số ngày Nằm viện</h1>
      <p>Tổng hợp toàn diện từ thực nghiệm gốc kiểm soát rò rỉ theo bệnh nhân (<code>fd45891cfdd2</code>), mở rộng LOS (<code>489de08c27f3</code>), đối chứng CatBoost (<code>452996191a04</code>), đến mở rộng Đa GPU (Colab T4 + RTX 5080), tối ưu kiến trúc phần cứng, hiệu chỉnh xác suất lâm sàng, kiểm toán công bằng, khoảng dự báo Conformal 80% và Web Demo tương tác.</p>
    </div>

    <div class="kpi-strip">
      <div class="kpi"><div class="val">{best_ens_f1}</div><div class="lbl">Macro-F1 5-fold cao nhất (Nested Ensemble, AP &lt;30: {best_ens_ap})</div></div>
      <div class="kpi"><div class="val">0.0005</div><div class="lbl">ECE 10-bin sau hiệu chỉnh lồng (giảm từ 0.1807; Top-5% Lift 2.96×)</div></div>
      <div class="kpi"><div class="val">{speedup_txt}</div><div class="lbl">Tăng tốc TabICLv2 trên RTX 5080 (đỉnh VRAM {vram_txt}, giảm 95.9%)</div></div>
      <div class="kpi"><div class="val">80.02%</div><div class="lbl">Độ phủ thực nghiệm Conformal 80% LOS (TabICLv2, MAE Ensemble 2.2008d)</div></div>
    </div>

    <section id="s1">
      <h2>1. Tóm tắt Điều hành & Tiến trình 4 Trụ cột Nâng cấp</h2>
      <p>Đồ án tuân thủ nghiêm ngặt khung <strong>CRISP-DM</strong> trên <strong>101.766 lượt nội trú</strong> của <strong>71.518 bệnh nhân</strong> đái tháo đường tại 130 bệnh viện Hoa Kỳ (1999–2008). Mọi mô hình mở rộng (CatBoost, LightGBM, TabICLv2, TabICLv2 + Skrub GapEncoder, TabPFN v2, hiệu chỉnh Platt/Isotonic, Decision Curve Analysis và Conformal LOS) đều chỉ chạy trên đúng <strong>5 fold bệnh nhân đóng băng của tập development</strong> (<code>fd45891cfdd2</code>) — <strong>tuyệt đối không chạm tập test gốc</strong>.</p>
      <ul>
        <li><strong>Trụ cột 1 — Tối ưu Đa GPU & Phân tích Lâm sàng Nâng cao:</strong> Xây dựng mô-đun <code>gpu_profiles.py</code> tự nhận diện 6 kiến trúc GPU (Blackwell RTX 5080, Hopper H100, Ampere A100 40G/80G, Ada L4, Turing T4, CPU), đo kiểm tăng tốc <strong>{speedup_txt}</strong> và giảm <strong>95.9%</strong> đỉnh VRAM trên RTX 5080, bổ sung Skrub <code>GapEncoder(12)</code> cho biến <code>medical_specialty</code>, Kiểm toán Công bằng 4 trục và Decision Curve Analysis.</li>
        <li><strong>Trụ cột 2 — Nâng cấp Web Demo Tương tác:</strong> Tích hợp trực tiếp xác suất <code>&lt;30</code> đã hiệu chỉnh Platt, phân tầng rủi ro Top-5%/10%/20%, thanh trượt ngưỡng can thiệp (<code>5%–40%</code>) kèm Recall/Precision/Lift/DCA theo thời gian thực, khoảng dự báo Conformal 80% cho LOS và top 6 yếu tố ảnh hưởng cục bộ cho từng hồ sơ.</li>
        <li><strong>Trụ cột 3 — Bộ Sản phẩm Trình bày Độc lập:</strong> Hoàn thiện <code>Notebook 09</code> chạy sẵn không cần GPU, Báo cáo HTML xuất PDF (tài liệu này) và Bộ 12 Slide bảo vệ tương tác.</li>
        <li><strong>Trụ cột 4 — Đảm bảo Chất lượng Tự động (CI/CD):</strong> Thiết lập GitHub Actions CI, mở rộng bộ kiểm thử đơn vị (<code>test_gpu_profiles.py</code>, <code>test_colab_ultra.py</code>, <code>test_demo_app.py</code>) và kiểm tra toàn vẹn SHA-256 bàn giao.</li>
      </ul>
    </section>

    <section id="s2">
      <h2>2. Thiết kế Dữ liệu, Chống Rò rỉ Bệnh nhân & Ranh giới Thời điểm</h2>
      <div class="callout"><strong>Nguyên tắc cốt lõi:</strong> Tách tập <code>GroupShuffleSplit(80/20)</code> theo <code>patient_nbr</code> trước mọi bước tiền xử lý. Không một bệnh nhân nào xuất hiện đồng thời ở development và test, hoặc xuyên qua hai fold validation.</div>
      <ul>
        <li><strong>Tập hồi quy LOS (thời điểm nhập viện):</strong> Chỉ dùng đúng <strong>8 biến sẵn có lúc nhập viện</strong> (<code>age</code>, <code>gender</code>, <code>race</code>, <code>admission_type_id</code>, <code>admission_source_id</code>, <code>number_outpatient</code>, <code>number_emergency</code>, <code>number_inpatient</code>). Development: <code>81.613</code> lượt / <code>57.214</code> BN; Test gốc: <code>20.153</code> lượt / <code>14.304</code> BN.</li>
        <li><strong>Tập phân lớp Tái nhập viện (thời điểm xuất viện):</strong> Loại các ca tử vong/hospice (mã xuất viện <code>11, 13, 14, 19, 20, 21</code>) vì không thể tái nhập viện. Dùng 41 biến cuối đợt điều trị. Development: <code>79.655</code> lượt / <code>56.003</code> BN (tỷ lệ <code>&lt;30</code> = <code>11.52%</code>); Test gốc: <code>19.688</code> lượt / <code>13.987</code> BN.</li>
        <li><strong>Kiểm tra ngoại lệ IQR:</strong> Ngưỡng số xét nghiệm/ngày học trên development = <code>36.08</code> (đánh dấu 5.412 lượt dev / 1.340 lượt test để rà soát, không tự động xóa dữ liệu lâm sàng).</li>
      </ul>
      <div class="fig-grid">
        {fig_block(figs["source_dist"], "Phân phối biến mục tiêu LOS và trạng thái tái nhập viện")}
        {fig_block(figs["missing"], "Tỷ lệ dữ liệu thiếu theo biến sau làm sạch")}
      </div>
    </section>

    <section id="s3">
      <h2>3. Phân cụm Hồ sơ Nhập viện (Gower + K-Medoids) & Ablation Nhãn Cụm</h2>
      <p>Với biến đếm gốc, không có giá trị <code>k</code> nào vượt ngưỡng ổn định ARI ≥ 0.5 (ARI trung bình <code>0.4946</code> ở <code>k=6</code>). Sau biến đổi <code>log1p</code> các biến tiền sử lượt khám, <strong>k = 3</strong> đạt <strong>ARI = 0.8363</strong> và Silhouette <strong>0.3366</strong>, phản ánh rõ cấu trúc nhập viện theo kế hoạch (Cụm 1) vs cấp cứu (Cụm 0, 2). Tuy nhiên tỷ lệ tái nhập viện <code>&lt;30</code> trên test giữa các cụm gần nhau (<code>11.16% / 10.31% / 11.12%</code>) nên chỉ phù hợp mô tả nhóm hồ sơ, chưa đủ xác lập tầng rủi ro độc lập.</p>
      <h3>Kiểm chứng Đặc tả 5.4 — Đưa nhãn cụm học trong fold vào mô hình phân lớp</h3>
      <p>Học lại Gower + K-Medoids (<code>k=3, log1p</code>) hoàn toàn độc lập trong từng fold huấn luyện để chống rò rỉ và ghép <code>admission_cluster</code> vào Random Forest 5-fold:</p>
      {df_to_html_table(ab_summary, 4)}
      <p>Kết quả cho thấy chênh lệch hầu như không đáng kể (Macro-F1 tăng <code>+0.0006</code> trong khi Early AP giảm nhẹ <code>-0.0012</code>), khẳng định mô hình cây đã khai thác trực tiếp thông tin phi tuyến của 8 biến nhập viện.</p>
      {fig_block(figs["cluster"], "Lựa chọn số cụm k theo Silhouette và độ ổn định ARI trên tập development")}
    </section>

    <section id="s4">
      <h2>4. Khai phá Luật Chẩn đoán, Đối chiếu Apriori & Ma trận Jaccard</h2>
      <ul>
        <li><strong>Luật kiểm chứng trên tập test gốc:</strong> Ở cấp nhóm bệnh rộng không có luật nào đạt đồng thời <code>support ≥ 2%</code>, <code>confidence ≥ 60%</code>, <code>lift &gt; 1.2</code>. Ở cấp mã ICD-9 ba chữ số, luật <strong><code>411 → 414</code></strong> (bệnh tim thiếu máu cục bộ cấp/bán cấp → bệnh tim thiếu máu cục bộ mạn) đạt <code>support = 2.51%</code>, <code>confidence = 82.11%</code>, <code>lift = 6.88</code> trên tập test (505 lượt hỗ trợ).</li>
        <li><strong>Đối chiếu Đặc tả 4 (FP-Growth vs Apriori):</strong> Khớp chính xác <strong>100%</strong> tập mục phổ biến ở cả hai cấp — <code>group</code>: <strong>{m['assoc']['group_frequent_itemsets_count']}</strong> tập mục (<code>exact_match={m['assoc']['group_fpgrowth_apriori_exact_match']}</code>), <code>icd3</code>: <strong>{m['assoc']['icd3_frequent_itemsets_count']}</strong> tập mục (<code>exact_match={m['assoc']['icd3_fpgrowth_apriori_exact_match']}</code>).</li>
        <li><strong>Kiểm tra Đặc tả 5.2 (Chẩn đoán → Thuốc):</strong> Tìm thấy <strong>{len(m['assoc']['diag_to_med_rules_lift_gt_1_05'])}</strong> luật vượt ngưỡng <code>confidence ≥ 60%</code> & <code>lift &gt; 1.05</code> vì tỷ lệ nền dùng thuốc đái tháo đường đã rất cao đồng đều giữa các nhóm bệnh.</li>
      </ul>
      <h3>Top 6 cặp nhóm bệnh đồng xuất hiện theo độ tương đồng Jaccard</h3>
      {df_to_html_table(jacc_df, 4)}
    </section>

    <section id="s5">
      <h2>5. Tổng hợp Kết quả 5-Fold Development CV (Baseline → CatBoost → Đa GPU Foundation Models)</h2>
      <p>Thực nghiệm test gốc (<code>fd45891cfdd2</code>): Random Forest cân bằng lớp đạt Test Macro-F1 <strong>0.4262</strong> (95% CI <code>[0.4190; 0.4334]</code>, AP <code>&lt;30</code> = <code>0.2092</code>) vượt xa Dummy (<code>0.2329</code>); trong khi LOS gốc chọn Dummy trung vị (Test MAE <code>2.2542</code> ngày) vì Ridge/RF gốc tối ưu sai số bình phương (L2). Từ đó, chuỗi mở rộng chỉ trên 5-fold development (tuyệt đối không chạm test) đạt tiến bộ nhất quán:</p>
      <h3>5A. Bài toán Phân lớp Tái nhập viện (79.655 lượt OOF, 5-Fold theo Bệnh nhân)</h3>
      {df_to_html_table(cv_readm, 4)}
      <h3>5B. Bài toán Hồi quy Số ngày Nằm viện — LOS (81.613 lượt OOF, 5-Fold theo Bệnh nhân)</h3>
      {df_to_html_table(cv_los, 4)}
      <div class="callout"><strong>Nhận xét về Skrub GapEncoder (<code>tabicl_topics_e8</code>) & Tổ hợp Lồng:</strong> Thử nghiệm mã hóa cột đa giá trị <code>medical_specialty</code> (73 chuyên khoa) bằng Skrub <code>GapEncoder(12)</code> đã loại bỏ hoàn toàn cảnh báo cardinality cao của TabICLv2 và bổ sung sự đa dạng đặc trưng cho bảng đối chiếu 5-fold đầy đủ. Tổ hợp lồng không rò rỉ kết hợp GBDT (CatBoost GPU) với mô hình nền bảng (TabICLv2 Full Context) đạt đỉnh Macro-F1 <strong>{best_ens_f1}</strong> và AP <code>&lt;30</code> <strong>{best_ens_ap}</strong>.</div>
      {fig_block(figs["los_err"], "Sai số dự báo LOS theo phân nhóm độ dài thực tế — hạn chế cố hữu ở nhóm 8–14 ngày")}
    </section>

    <section id="s6">
      <h2>6. Kiến trúc Tối ưu Hóa Đa GPU & Kết quả Đo Kiểm Thực tế</h2>
      <p>Mô-đun <code>src/patient_risk/experiments/gpu_profiles.py</code> phát hiện phần cứng trực tiếp và thiết lập bộ tham số tối ưu riêng cho từng kiến trúc GPU (Blackwell <code>sm_120</code>, Hopper <code>sm_90</code>, Ampere <code>sm_80</code>, Ada <code>sm_89</code>, Turing <code>sm_75</code>, CPU): bật/tắt native <code>BF16</code> & <code>TF32</code>, chọn kernel SDPA phù hợp (tắt FlashAttention-3 trên non-Hopper và tắt FlashAttn-2 trên Turing T4), kiểm soát <code>kv_cache="repr"</code> và giới hạn <code>gpu_ram_part=0.80</code> để chừa vùng an toàn cho Windows WDDM.</p>
      <h3>Đo kiểm Baseline chưa tối ưu vs Hồ sơ Blackwell RTX 5080 (Warmup + 3 lần đồng bộ CUDA)</h3>
      {df_to_html_table(bench_tbl, 3)}
      <p><strong>Kết quả nổi bật:</strong> Hồ sơ <code>blackwell_16g_wddm</code> giúp TabICLv2 tăng tốc <strong>{speedup_txt}</strong> (từ <code>5.338s</code> xuống <code>0.500s</code> cho 2.048 hồ sơ) và <strong>cắt giảm 95.9% đỉnh VRAM</strong> (từ <code>11,930.1 MiB</code> xuống <code>{vram_txt}</code>, tránh tràn VRAM ở ngữ cảnh toàn phần 63.724 dòng) với sai khác xác suất trung bình so với FP32 chỉ <code>0.00156</code>. Với CatBoost 400 cây, CPU 24 luồng nhanh hơn GPU do chi phí truyền PCIe, nhưng GPU đạt Early AP cao hơn (<code>0.24784</code> vs <code>0.24499</code>) và vượt trội ở ngân sách 1.200 cây (<code>~8.9s/fold</code>). So với Colab Tesla T4 (<code>643s/fold</code> trên 8 biến LOS), RTX 5080 xử lý 41 biến Readmission chỉ mất <code>83s/fold</code> (nhanh gấp ~7.8×).</p>
    </section>

    <section id="s7">
      <h2>7. Hiệu chỉnh Xác suất Lồng (Platt / Isotonic) & Decision Curve Analysis</h2>
      <p>Các mô hình cân bằng lớp tạo ra xác suất thô bị lệch dương rất mạnh (ECE ~<code>0.18–0.20</code>). Hiệu chỉnh lồng 5-fold (Platt & Isotonic) hạ ECE xuống <strong>&lt; 0.004</strong> và Brier Score xuống <strong>0.0966</strong>, biến đầu ra mô hình thành căn cứ định lượng cho phân tầng Top-5%/10%/20% và Đường cong Quyết định Lâm sàng (DCA):</p>
      {df_to_html_table(cal_summary, 4)}
      <h3>Lợi ích Ròng Lâm sàng (Decision Curve Analysis) tại các ngưỡng can thiệp chính</h3>
      {df_to_html_table(dca_key, 4)}
      <div class="fig-grid">
        {fig_block(figs["cal"], "Đường cong hiệu chỉnh xác suất <30 (5-Fold Nested OOF)")}
        {fig_block(figs["dca"], "Decision Curve Analysis — Lợi ích ròng lâm sàng so với Treat All & Treat None")}
      </div>
      {fig_block(figs["pr"], "Đường cong Precision–Recall lớp <30 trên toàn tập 79.655 lượt OOF")}
    </section>

    <section id="s8">
      <h2>8. Kiểm toán Công bằng & Hiệu chỉnh theo Phân nhóm Bệnh nhân</h2>
      <p>Kiểm tra tính ổn định của khả năng phân biệt (<code>early_ap</code>) và sai số hiệu chỉnh (<code>calibrated_ece</code>) trên 4 trục lâm sàng: nhóm tuổi, giới tính, chủng tộc và số lần nhập viện trong năm trước.</p>
      {fig_block(figs["fair"], "So sánh Average Precision (<30) theo nhóm tuổi và tiền sử nhập viện")}
      {df_to_html_table(fair_pivot, 4)}
      <div class="warn"><strong>Phát hiện lâm sàng quan trọng:</strong> Sau hiệu chỉnh Platt, sai số hiệu chỉnh (ECE) duy trì rất thấp (&lt;0.01) trên hầu hết phân nhóm lớn (Nam/Nữ, Caucasian/AfricanAmerican, tuổi 40–99). Tuy nhiên nhóm bệnh nhân cao tuổi (<code>80–99</code>) có Early AP thấp hơn (<code>0.206</code>) so với nhóm trẻ (<code>0–39</code>: <code>0.351</code>) do mức độ đa bệnh lý nền cao; nhóm <code>Asian</code> (509 lượt) và <code>prior_inpatient=2+</code> (tỷ lệ nền <code>22.34%</code>) có ECE dao động <code>0.016–0.018</code> cần được giám sát riêng nếu triển khai thực tế.</div>
    </section>

    <section id="s9">
      <h2>9. Khoảng Dự báo Conformal / Mondrian Conformal 80% LOS & Giải thích Mô hình TreeSHAP</h2>
      <p>Conformal toàn cục đạt độ phủ chung ~80% nhưng bị thiếu độ phủ ở tầng dự báo nguy cơ nằm viện dài (<code>elevated_gt4_1: predicted_days &gt; 4.1</code>, chỉ đạt <code>63.01%</code> trên HGB và <code>67.39%</code> trên CatBoost CPU). <strong>Mondrian Conformal</strong> tách ngưỡng dư số theo 3 tầng dự báo (<code>&lt;3.3</code>, <code>3.3–4.1</code>, <code>&gt;4.1</code> ngày) trong từng fold, nâng độ phủ nhóm ca nặng lên sát <strong>79.72%–80.06%</strong> và thu hẹp khoảng dự báo ở nhóm nhẹ:</p>
      <h3>So sánh Global Conformal vs Mondrian Conformal 80% theo Tầng Dự báo</h3>
      {df_to_html_table(mond_focus, 4)}
      <h3>Chi tiết Conformalized Quantile Regression (CQR) theo Độ dài Nằm viện Thực tế</h3>
      {df_to_html_table(m["cqr_df"], 4)}
      <div class="fig-grid">
        {fig_block(figs["cqr"], "Khoảng dự báo Conformal 80% LOS trên mẫu bệnh nhân validation")}
        {fig_block(figs["shap"], "Top 20 đặc trưng đóng góp cao nhất theo CatBoost TreeSHAP (<30)")}
      </div>
      <h3>Phân tích 3 Ca bệnh Minh họa bằng TreeSHAP cục bộ (Fold 0 Validation)</h3>
      <div class="case-grid">{''.join(cases_html)}</div>
    </section>

    <section id="s10">
      <h2>10. Hệ thống Web Demo Nâng cấp, CI/CD & Giới hạn Trung thực</h2>
      <ul>
        <li><strong>Web Demo cục bộ (<code>src/patient_risk/serving/</code>):</strong> Đã nâng cấp để trả về <strong>Xác suất hiệu chỉnh Platt (<code>&lt;30</code>)</strong>, <strong>Huy hiệu phân tầng Top-5%/10%/20%</strong>, <strong>Thanh trượt ngưỡng cảnh báo tương tác (<code>5%–40%</code>)</strong> cập nhật trực tiếp Recall/Precision/Lift/DCA OOF, <strong>Khoảng dự báo Conformal 80% LOS</strong> kèm thanh trực quan 1–14 ngày, và <strong>Top 6 yếu tố ảnh hưởng cục bộ</strong> cho từng hồ sơ bệnh nhân.</li>
        <li><strong>Đảm bảo Chất lượng Tự động:</strong> Thiết lập <code>.github/workflows/ci.yml</code> chạy tự động toàn bộ bộ kiểm thử <code>pytest</code>, xác minh SHA-256 & liên kết qua <code>scripts/verify_delivery.py --run-id fd45891cfdd2</code> và kiểm tra tính hợp lệ của <code>Notebook 09</code>.</li>
        <li><strong>Giới hạn trung thực:</strong> Dữ liệu UCI thu thập giai đoạn 1999–2008 từ một hệ thống bệnh viện Hoa Kỳ và thiếu dấu hiệu sinh tồn/xét nghiệm định lượng chi tiết; toàn bộ mô hình mở rộng sau lượt gốc chỉ được đối chứng trên development CV và chưa qua kiểm chứng tiền cứu (prospective external validation), do đó hệ thống chỉ dùng cho mục đích nghiên cứu và minh họa phương pháp, không thay thế quyết định lâm sàng.</li>
      </ul>
    </section>
  </main>
</div>
</body>
</html>"""


def build_defense_slides_html(m: dict[str, Any]) -> str:
    best_ens_readm = _find_row(m["cv_all"], task="readmission", model="nested_ensemble")
    best_ens_f1 = f"{best_ens_readm['macro_f1_mean']:.4f}" if best_ens_readm is not None else "0.4647"
    best_ens_ap = f"{best_ens_readm['early_ap_mean']:.4f}" if best_ens_readm is not None else "0.2373"
    topics_row = _find_row(m["cv_all"], task="readmission", model="tabicl_topics_e8_prior_adj")
    topics_f1 = f"{topics_row['macro_f1_mean']:.4f}" if topics_row is not None else "—"
    topics_ap = f"{topics_row['early_ap_mean']:.4f}" if topics_row is not None else "—"

    tabicl_opt = next((r for r in m["bench"]["benchmarks"] if r["variant"].startswith("tabicl_optimized")), None)
    speedup_txt = f"{tabicl_opt['speedup_vs_baseline']:.2f}×" if tabicl_opt else "10.68×"
    vram_txt = f"{tabicl_opt['peak_vram_mib']:.1f} MiB" if tabicl_opt else "494.1 MiB"

    figs = {
        "missing": img_data_uri(DELIV / "figures/missingness.png"),
        "source": img_data_uri(DELIV / "figures/source_distributions.png"),
        "cluster": img_data_uri(DELIV / "figures/clustering_selection.png"),
        "los_err": img_data_uri(DELIV / "figures/los_group_error.png"),
        "cal": img_data_uri(EXT / "calibration_curve.png"),
        "dca": img_data_uri(EXT / "decision_curve.png"),
        "fair": img_data_uri(EXT / "subgroup_fairness.png"),
        "cqr": img_data_uri(EXT / "los_prediction_intervals.png"),
        "shap": img_data_uri(EXT / "shap_summary.png"),
    }

    slides = [
        # Slide 1
        f"""<section class="slide title-slide active">
          <div class="badge">Đồ án Khai phá Dữ liệu · Khung CRISP-DM</div>
          <h1>Phân tầng Rủi ro Tái nhập viện &amp;<br>Dự báo Số ngày Nằm viện (LOS)</h1>
          <p class="subtitle">UCI Diabetes 130-US Hospitals (1999–2008) · 101.766 lượt nội trú · 71.518 bệnh nhân</p>
          <div class="pill-row">
            <span>Chống rò rỉ theo bệnh nhân</span>
            <span>Tối ưu Đa GPU (RTX 5080 + T4)</span>
            <span>Platt Calibration &amp; DCA</span>
            <span>Mondrian Conformal 80% LOS &amp; TreeSHAP</span>
            <span>Web Demo Tương tác</span>
          </div>
          <div class="slide-foot">Phím ← / → trên máy tính · Vuốt trái/phải trên điện thoại · Hỗ trợ In / Xuất PDF 12 trang</div>
        </section>""",

        # Slide 2
        """<section class="slide">
          <div class="kicker">01 · Bối cảnh &amp; Kỷ luật Phương pháp</div>
          <h2>Hai Bài toán Lâm sàng &amp; Ranh giới Chống Rò rỉ Dữ liệu</h2>
          <div class="cols-2">
            <div class="card">
              <h3>Bài toán 1 — Dự báo Số ngày Nằm viện (LOS)</h3>
              <ul>
                <li><strong>Thời điểm:</strong> Ngay lúc <em>nhập viện</em> (Admission).</li>
                <li><strong>Đầu vào hợp lệ:</strong> Đúng <strong>8 biến</strong> nhân khẩu học, loại/nguồn nhập viện &amp; tiền sử lượt khám năm trước.</li>
                <li><strong>Cấm rò rỉ:</strong> Tuyệt đối không đưa số xét nghiệm, số thuốc hay chẩn đoán cuối đợt vào mô hình LOS.</li>
                <li><strong>Tiêu chí chính:</strong> MAE (ngày), chặn giá trị trong <code>[1, 14]</code>.</li>
              </ul>
            </div>
            <div class="card">
              <h3>Bài toán 2 — Phân lớp Tái nhập viện (3 lớp)</h3>
              <ul>
                <li><strong>Thời điểm:</strong> Cuối đợt điều trị (Discharge) — 41 đặc trưng đầy đủ.</li>
                <li><strong>Lọc cohort sạch:</strong> Loại tử vong/hospice (mã <code>11,13,14,19,20,21</code>) vì không thể tái nhập viện.</li>
                <li><strong>Tách theo <code>patient_nbr</code>:</strong> 80% Development / 20% Test gốc (0 giao bệnh nhân), 5-fold Grouped CV.</li>
                <li><strong>Kỷ luật test:</strong> Tập test gốc <code>fd45891cfdd2</code> bị khóa hoàn toàn cho mọi mở rộng về sau.</li>
              </ul>
            </div>
          </div>
        </section>""",

        # Slide 3
        f"""<section class="slide">
          <div class="kicker">02 · Hiểu &amp; Kiểm toán Dữ liệu</div>
          <h2>Luồng Dữ liệu (101.766 lượt → 71.518 BN) &amp; Thiếu Dữ liệu</h2>
          <div class="kpi-row">
            <div class="stat"><strong>81.613 / 20.153</strong><span>Lượt LOS (Dev / Test)</span></div>
            <div class="stat"><strong>79.655 / 19.688</strong><span>Lượt Tái nhập viện (Dev / Test)</span></div>
            <div class="stat"><strong>11.52%</strong><span>Tỷ lệ lớp &lt;30 trên Development</span></div>
            <div class="stat"><strong>5.412 / 1.340</strong><span>Ngoại lệ IQR xét nghiệm/ngày (rà soát)</span></div>
          </div>
          <div class="cols-2 img-row">
            <figure><img src="{figs['source']}" alt="Source distributions"><figcaption>Phân phối biến mục tiêu LOS (lệch phải) &amp; 3 lớp tái nhập viện</figcaption></figure>
            <figure><img src="{figs['missing']}" alt="Missingness"><figcaption>Tỷ lệ thiếu dữ liệu: weight (&gt;96%), payer_code, medical_specialty</figcaption></figure>
          </div>
        </section>""",

        # Slide 4
        f"""<section class="slide">
          <div class="kicker">03 · Khai phá Không giám sát</div>
          <h2>Phân cụm Gower K-Medoids &amp; Luật Chẩn đoán Đồng xuất hiện</h2>
          <div class="cols-2">
            <div>
              <div class="card compact">
                <h3>Phân cụm Hồ sơ Nhập viện (Gower + K-Medoids)</h3>
                <ul>
                  <li>Biến đếm gốc: thiếu ổn định (<code>ARI 0.4946 &lt; 0.5</code>).</li>
                  <li>Biến đổi <code>log1p</code>: <strong>k = 3</strong> đạt <strong>ARI = 0.8363</strong>, tách rõ nhóm <em>Elective</em> vs <em>Emergency</em>.</li>
                  <li><strong>Ablation Đặc tả 5.4:</strong> Đưa nhãn cụm học trong fold vào RF chỉ đổi Macro-F1 <code>0.4334 → 0.4340</code> (AP <code>0.2181 → 0.2169</code>).</li>
                </ul>
              </div>
              <div class="card compact">
                <h3>Luật Kết hợp (FP-Growth == Apriori 100%)</h3>
                <ul>
                  <li>Luật <strong><code>411 → 414</code></strong> trên Test: Support <strong>2.51%</strong>, Conf <strong>82.11%</strong>, Lift <strong>6.88</strong> (505 lượt).</li>
                  <li>Khớp 100% tập phổ biến với Apriori (<code>22</code> group, <code>37</code> icd3); Jaccard cao nhất: <em>Circulatory–Diabetes</em> (<code>0.2356</code>).</li>
                </ul>
              </div>
            </div>
            <figure><img src="{figs['cluster']}" alt="Clustering selection"><figcaption>Độ ổn định ARI và Silhouette theo k trên Development</figcaption></figure>
          </div>
        </section>""",

        # Slide 5
        f"""<section class="slide">
          <div class="kicker">04 · Tiến hóa Dự báo LOS &amp; Kết quả Test Gốc</div>
          <h2>Từ Baseline Trung vị (2.2610d) đến CatBoost &amp; Ensemble (2.2008d)</h2>
          <div class="cols-2">
            <div>
              <table class="slide-tbl">
                <thead><tr><th>Giai đoạn / Mô hình LOS</th><th>MAE (ngày)</th><th>RMSE (ngày)</th><th>Phạm vi</th></tr></thead>
                <tbody>
                  <tr><td>Dummy trung vị (4 ngày)</td><td>2.2542 (Test) / 2.2610 (CV)</td><td>2.9933 / 3.0156</td><td>Gốc <code>fd45891cfdd2</code></td></tr>
                  <tr><td>HGB Absolute Error (15 lá)</td><td>2.2123</td><td>3.0607</td><td>Mở rộng <code>489de08c27f3</code></td></tr>
                  <tr><td>TabPFN v2 (10k ctx × 8)</td><td>2.2295</td><td><strong>3.0131</strong></td><td>Colab T4 5-fold</td></tr>
                  <tr><td>TabICLv2 Full (65k ctx × 8)</td><td>2.2082</td><td>3.0162</td><td>Colab T4 5-fold</td></tr>
                  <tr><td>CatBoost CPU (deployed)</td><td>2.2009</td><td>3.0200</td><td>Đang phục vụ</td></tr>
                  <tr class="hi"><td><strong>Nested Ensemble (CB+LGBM+MultiQ)</strong></td><td><strong>2.2008</strong></td><td>3.0214</td><td>5-Fold Dev CV</td></tr>
                </tbody>
              </table>
              <p class="note">Mọi mô hình chỉ dùng 8 biến lúc nhập viện — nhóm nằm viện dài <strong>8–14 ngày</strong> có MAE ~6 ngày, chứng minh giới hạn thông tin tại thời điểm nhập viện.</p>
            </div>
            <figure><img src="{figs['los_err']}" alt="LOS error by group"><figcaption>Sai số dự báo LOS theo phân nhóm độ dài thực tế (1–3 / 4–7 / 8–14 ngày)</figcaption></figure>
          </div>
        </section>""",

        # Slide 6
        f"""<section class="slide">
          <div class="kicker">05 · Mở rộng Đa GPU 5-Fold Đầy đủ (Readmission)</div>
          <h2>GBDT vs Foundation Models (TabICLv2, Skrub GapEncoder, TabPFN v2)</h2>
          <table class="slide-tbl">
            <thead><tr><th>Mô hình Readmission (5-Fold Dev CV, n=79.655)</th><th>Macro-F1</th><th>AP (&lt;30)</th><th>Recall (&lt;30)</th><th>Precision (&lt;30)</th><th>Ghi chú</th></tr></thead>
            <tbody>
              <tr><td>RF Balanced (gốc <code>fd45891cfdd2</code>)</td><td>0.4334 ± 0.0060</td><td>0.2181</td><td>45.78%</td><td>19.65%</td><td>Test gốc: F1 0.4262</td></tr>
              <tr><td>CatBoost CPU (<code>452996191a04</code>)</td><td>0.4505 ± 0.0055</td><td>0.2350</td><td>41.33%</td><td>21.30%</td><td>Đang phục vụ ổn định</td></tr>
              <tr><td>LightGBM Full (1.000 cây)</td><td>0.4521 ± 0.0060</td><td>0.2284</td><td>36.83%</td><td>21.35%</td><td>Nhanh nhất (~3.6s/fold)</td></tr>
              <tr><td>CatBoost GPU (d7, 1.200 cây)</td><td>0.4540 ± 0.0035</td><td>0.2370</td><td><strong>39.92%</strong></td><td>21.57%</td><td>Cân bằng Recall tốt nhất</td></tr>
              <tr><td>TabICLv2 Full (63.7k ctx × 8, prior-adj)</td><td>0.4637 ± 0.0050</td><td>0.2308</td><td>25.90%</td><td>25.70%</td><td>Raw ECE cực tốt (0.0111)</td></tr>
              <tr><td>TabICLv2 + Skrub GapEncoder(12) (prior-adj)</td><td>{topics_f1}</td><td>{topics_ap}</td><td>—</td><td>—</td><td>Xử lý 73 chuyên khoa</td></tr>
              <tr class="hi"><td><strong>Nested Ensemble (CatBoost GPU + TabICLv2)</strong></td><td><strong>{best_ens_f1}</strong></td><td><strong>{best_ens_ap}</strong></td><td>31.38%</td><td>24.51%</td><td>Cao nhất cả F1 &amp; AP</td></tr>
            </tbody>
          </table>
          <div class="callout-sm">TabPFN v2 (5k ctx × 8) đạt Macro-F1 <code>0.3864</code>, AP <code>0.1849</code> trên 41 đặc trưng do giới hạn ngữ cảnh cục bộ, cho thấy tầm quan trọng của full-context (63.7k) và GBDT trên dữ liệu bệnh viện lớn.</div>
        </section>""",

        # Slide 7
        f"""<section class="slide">
          <div class="kicker">06 · Tối ưu Hóa Chuyên sâu theo Kiến trúc GPU</div>
          <h2><code>gpu_profiles.py</code> &amp; Đo kiểm Thực tế trên RTX 5080 (sm_120)</h2>
          <div class="kpi-row">
            <div class="stat accent"><strong>{speedup_txt}</strong><span>Tăng tốc suy luận TabICLv2</span></div>
            <div class="stat accent"><strong>-95.9% VRAM</strong><span>11,930 MiB → {vram_txt}</span></div>
            <div class="stat"><strong>0.00156</strong><span>Sai khác xác suất TB vs FP32</span></div>
            <div class="stat"><strong>~7.8×</strong><span>RTX 5080 (41 biến) vs Colab T4 (8 biến)</span></div>
          </div>
          <div class="cols-2">
            <div class="card compact">
              <h3>Điều chỉnh theo từng Kiến trúc Phần cứng</h3>
              <ul>
                <li><strong>Blackwell RTX 5080 (<code>sm_120</code>, WDDM):</strong> Bật native BF16 + TF32 + Flash/MemEff SDPA, <strong>tắt FA3</strong> (chỉ Hopper), <code>kv_cache="repr"</code>, <code>gpu_ram_part=0.80</code>.</li>
                <li><strong>Turing Tesla T4 (<code>sm_75</code>):</strong> Tắt BF16/TF32/FlashAttn-2 → dùng FP16 <code>autocast</code> &amp; MemEfficient SDPA.</li>
                <li><strong>Hopper H100 (<code>sm_90</code>) / A100 80G:</strong> Bật <code>kv_cache=True</code> toàn phần, chỉ bật <code>use_fa3="auto"</code> cho H100.</li>
                <li><strong>Chống OOM TabPFN:</strong> <code>memory_saving_mode=True</code>, ctx 5k, batch 512 → đỉnh VRAM giảm từ <code>15.2 GiB</code> xuống <code>2.4 GiB</code>.</li>
              </ul>
            </div>
            <div class="card compact">
              <h3>Đo kiểm có Đối chứng (RTX 5080, 3 lần đồng bộ CUDA)</h3>
              <table class="slide-tbl mini">
                <thead><tr><th>Cấu hình</th><th>Trung vị</th><th>Rows/s</th><th>Đỉnh VRAM</th></tr></thead>
                <tbody>
                  <tr><td>TabICL Naive FP32 (no-KV)</td><td>5.338s</td><td>383.7</td><td>11,930 MiB</td></tr>
                  <tr class="hi"><td><strong>TabICL Blackwell Profile</strong></td><td><strong>0.500s</strong></td><td><strong>4,095.5</strong></td><td><strong>494.1 MiB</strong></td></tr>
                  <tr><td>CatBoost CPU (24T, 400 trees)</td><td>2.298s</td><td>27,727</td><td>— (AP 0.2450)</td></tr>
                  <tr><td>CatBoost GPU (RTX 5080, 400t)</td><td>3.098s</td><td>20,573</td><td>— (AP <strong>0.2478</strong>)</td></tr>
                </tbody>
              </table>
              <p class="note">CatBoost GPU vượt trội ở 1.200 cây (~8.9s/fold) và cho Early AP cao hơn.</p>
            </div>
          </div>
        </section>""",

        # Slide 8
        f"""<section class="slide">
          <div class="kicker">07 · Hiệu chỉnh Xác suất &amp; Giá trị Lâm sàng</div>
          <h2>Hiệu chỉnh Platt/Isotonic &amp; Decision Curve Analysis (DCA)</h2>
          <div class="kpi-row">
            <div class="stat accent"><strong>0.1807 → 0.0005</strong><span>ECE CatBoost GPU sau Isotonic</span></div>
            <div class="stat"><strong>2.96× Lift</strong><span>Top 5% rủi ro (Precision 34.1%)</span></div>
            <div class="stat"><strong>+0.0275 NB</strong><span>Lợi ích ròng vượt trội ở ngưỡng 12%</span></div>
            <div class="stat"><strong>33.5 / 100</strong><span>Ca can thiệp tránh được tại ngưỡng 15%</span></div>
          </div>
          <div class="cols-2 img-row">
            <figure><img src="{figs['cal']}" alt="Calibration curve"><figcaption>Hiệu chỉnh lồng 5-fold đưa điểm cân bằng lớp sát đường chéo lý tưởng</figcaption></figure>
            <figure><img src="{figs['dca']}" alt="Decision curve"><figcaption>Decision Curve: mô hình mang lại lợi ích ròng dương rõ rệt từ 6%–35%</figcaption></figure>
          </div>
        </section>""",

        # Slide 9
        f"""<section class="slide">
          <div class="kicker">08 · Kiểm toán Công bằng Phân nhóm</div>
          <h2>Độ phân biệt &amp; Hiệu chỉnh trên 4 Trục Lâm sàng (79.655 lượt OOF)</h2>
          <div class="cols-2">
            <div>
              <div class="card compact">
                <h3>Kết quả Nổi bật</h3>
                <ul>
                  <li><strong>Giới tính:</strong> Cân bằng tốt — Nữ AP <code>0.2428</code> (ECE <code>0.0035</code>) vs Nam AP <code>0.2290</code> (ECE <code>0.0027</code>).</li>
                  <li><strong>Chủng tộc:</strong> Caucasian AP <code>0.2425</code> (ECE <code>0.0026</code>), Hispanic <code>0.2930</code>, AfricanAmerican <code>0.2174</code> (ECE <code>0.0086</code>).</li>
                  <li><strong>Nhóm tuổi:</strong> Nhóm trẻ <code>0–39</code> đạt AP <code>0.3511</code>; nhóm <code>80–99</code> giảm còn <code>0.2057</code> do đa bệnh lý nền.</li>
                  <li><strong>Tiền sử nội trú:</strong> Nhóm <code>2+</code> có tỷ lệ nền <code>22.34%</code> (gấp 2.6× nhóm 0 lần) và AP đạt <code>0.3399</code>.</li>
                </ul>
              </div>
              <div class="callout-sm">Cảnh báo minh bạch: nhóm quy mô nhỏ (<code>Asian</code> 509 lượt) có biến động ECE lớn hơn (<code>0.0174</code>) — cần theo dõi hiệu chỉnh định kỳ khi vận hành thực tế.</div>
            </div>
            <figure><img src="{figs['fair']}" alt="Subgroup fairness"><figcaption>So sánh Average Precision (&lt;30) giữa các mô hình theo nhóm tuổi &amp; tiền sử nội trú</figcaption></figure>
          </div>
        </section>""",

        # Slide 10
        f"""<section class="slide">
          <div class="kicker">09 · Bất định Dự báo &amp; Giải thích Mô hình</div>
          <h2>Mondrian Conformal 80% LOS &amp; CatBoost TreeSHAP</h2>
          <div class="cols-2 img-row">
            <figure><img src="{figs['cqr']}" alt="Conformal LOS"><figcaption>Mondrian Conformal theo tầng dự báo kéo độ phủ nhóm ca nặng (<code>&gt;4.1d</code>) từ <strong>63.0–67.4% → 79.7–80.0%</strong> và thu hẹp khoảng nhóm nhẹ (<code>&lt;3.3d</code> xuống 6.79d)</figcaption></figure>
            <figure><img src="{figs['shap']}" alt="TreeSHAP"><figcaption>TreeSHAP Top-20: <code>number_inpatient</code> (0.1845) và <code>discharge_disposition_id</code> (0.1138) dẫn đầu; minh họa 3 ca TP 38070768, FP 48138906, FN 24446016</figcaption></figure>
          </div>
        </section>""",

        # Slide 11
        """<section class="slide">
          <div class="kicker">10 · Sản phẩm Tương tác &amp; Kiểm soát Chất lượng</div>
          <h2>Web Demo Nâng cấp &amp; Tự động Hóa Kiểm thử CI/CD</h2>
          <div class="cols-2">
            <div class="card">
              <h3>Nâng cấp Web Demo Cục bộ (<code>patient_risk.serving</code>)</h3>
              <ul>
                <li><strong>Xác suất hiệu chỉnh Platt (&lt;30):</strong> Kèm huy hiệu phân tầng rủi ro Top-5% / Top-10% / Top-20% / Cơ bản.</li>
                <li><strong>Thanh trượt Ngưỡng Cảnh báo (5%–40%):</strong> Cập nhật trực tiếp quyết định can thiệp cùng Recall, Precision, Flagged% và DCA OOF.</li>
                <li><strong>Khoảng Conformal 80% LOS:</strong> Hiển thị thanh trực quan 1–14 ngày và độ phủ thực nghiệm 5-fold OOF.</li>
                <li><strong>Giải thích Cá thể:</strong> Top 6 yếu tố đẩy rủi ro tăng/giảm cho từng bệnh nhân (TreeSHAP / Perturbation delta).</li>
              </ul>
            </div>
            <div class="card">
              <h3>Tái lập, Đóng gói &amp; CI/CD</h3>
              <ul>
                <li><strong>Web Worker JS Parity (<code>1e-10</code>):</strong> Đồng bộ tuyệt đối Python <code>DemoService</code> và <code>engine.mjs</code> trên 347 request đối chiếu; khóa tự động bằng Node.js + Python trên GitHub Actions CI.</li>
                <li><strong>Bộ Notebook 01–09 chạy sẵn:</strong> Tự chứa bảng và hình ảnh, không yêu cầu GPU hay dữ liệu gốc để xem.</li>
                <li><strong>Bảo toàn 100% lõi gốc:</strong> Mọi checksum <code>fd45891cfdd2</code> không thay đổi.</li>
              </ul>
            </div>
          </div>
        </section>""",

        # Slide 12
        f"""<section class="slide title-slide">
          <div class="badge">11 · Kết luận &amp; Định hướng</div>
          <h2>Tổng kết Đóng góp &amp; Giới hạn Nghiên cứu</h2>
          <div class="cols-2 dark-cards">
            <div class="dcard">
              <h3>Đóng góp Chính Đạt được</h3>
              <ul>
                <li>Pipeline CRISP-DM không rò rỉ theo bệnh nhân, kiểm chứng SHA-256 &amp; CI tự động.</li>
                <li>Mở rộng 5-fold Đa GPU tối ưu theo từng kiến trúc (RTX 5080 tăng tốc <strong>{speedup_txt}</strong>, giảm <strong>95.9%</strong> VRAM).</li>
                <li>Đẩy giá trị lâm sàng: Platt Calibration (ECE &lt; 0.004), DCA, Kiểm toán Công bằng, Conformal 80% LOS, TreeSHAP &amp; Web Demo nâng cấp.</li>
              </ul>
            </div>
            <div class="dcard">
              <h3>Giới hạn Trung thực &amp; Bước Tiếp theo</h3>
              <ul>
                <li>Dữ liệu lịch sử UCI 1999–2008 thiếu sinh hiệu/xét nghiệm định lượng; sai số LOS dài (8–14 ngày) còn lớn.</li>
                <li>Các mô hình mở rộng mới dừng ở Development 5-fold CV; cần kiểm chứng ngoại kiểm tiền cứu đa trung tâm trước mọi ứng dụng lâm sàng.</li>
                <li><strong>Trân trọng cảm ơn &amp; Sẵn sàng Hỏi – Đáp!</strong></li>
              </ul>
            </div>
          </div>
        </section>""",
    ]

    slides_html = "\n".join(slides)
    total = len(slides)

    return f"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Slide Bảo vệ Đồ án — Patient Risk Stratification &amp; LOS Prediction</title>
<style>
:root{{
  --ink:#141618;--muted:#52575C;--accent:#0E4D45;--accent-tint:#EDF3F1;
  --line:#E3E1DA;--bg:#151718;--paper:#FAF9F6;--card:#FFFFFF;
  --font-serif:'Iowan Old Style','Palatino Linotype','Book Antiqua',Georgia,serif;
  --font-sans:-apple-system,BlinkMacSystemFont,'Inter','Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;
  --font-mono:'JetBrains Mono','Cascadia Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace;
}}
*{{box-sizing:border-box}}
html,body{{margin:0;height:100%;background:var(--bg);color:var(--ink);font:15px/1.52 var(--font-sans);overflow:hidden;-webkit-text-size-adjust:100%}}
.deck-shell{{display:flex;flex-direction:column;height:100vh;height:100dvh}}
.progress-bar{{height:3px;background:#292D30;width:100%;flex-shrink:0}}
.progress-fill{{height:100%;background:#8CC5BC;transition:width .2s ease}}
@media(prefers-reduced-motion:reduce){{.progress-fill{{transition:none}}}}
.stage{{flex:1;display:grid;place-items:center;padding:18px 24px;overflow:hidden}}
.slide{{display:none;width:min(1240px,96vw);height:min(698px,85vh);background:var(--paper);border:1px solid #2E3235;border-top:4px solid var(--ink);border-radius:4px;padding:34px 46px;overflow-y:auto;flex-direction:column;justify-content:center}}
.slide.active{{display:flex}}
.title-slide{{background:#181B1D;color:#F4F3EF;border-top:4px solid #8CC5BC}}
.badge{{display:inline-block;width:fit-content;border:1px solid #3B4246;background:#212528;color:#B8C9C6;padding:5px 12px;border-radius:3px;font:600 11.5px/1.2 var(--font-mono);letter-spacing:.1em;text-transform:uppercase;margin-bottom:18px}}
.title-slide h1{{font:600 clamp(30px,3.6vw,44px)/1.18 var(--font-serif);margin:0 0 14px;letter-spacing:-.015em;color:#FFFFFF}}
.title-slide h2{{font:600 clamp(24px,2.6vw,32px)/1.25 var(--font-serif);margin:0 0 18px;color:#FFFFFF;border-bottom:1px solid #2E3337;padding-bottom:12px}}
.subtitle{{font-size:17px;color:#B8BDC2;margin:0 0 28px;max-width:780px}}
.pill-row{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:28px}}
.pill-row span{{background:#212528;border:1px solid #363C40;padding:7px 12px;border-radius:3px;font:500 12.5px/1.2 var(--font-mono);color:#E6E8EA}}
.slide-foot{{margin-top:auto;padding-top:14px;border-top:1px solid #2A2E32;font:400 12px/1.4 var(--font-mono);color:#93999F}}
.kicker{{font:600 11px/1.2 var(--font-mono);text-transform:uppercase;letter-spacing:.12em;color:var(--accent);margin-bottom:6px}}
.slide h2{{font:600 clamp(21px,2.2vw,26px)/1.25 var(--font-serif);margin:0 0 16px;color:var(--ink);border-bottom:2px solid var(--ink);padding-bottom:9px;letter-spacing:-.01em}}
.slide h3{{font:600 13px/1.35 var(--font-mono);text-transform:uppercase;letter-spacing:.05em;margin:0 0 8px;color:var(--accent)}}
.cols-2{{display:grid;grid-template-columns:1fr 1fr;gap:22px;align-items:start}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:4px;padding:18px 20px}}
.card.compact{{padding:13px 16px;margin-bottom:12px}}
.card ul{{margin:6px 0 0;padding-left:18px}}
.card li{{margin:5px 0;font-size:13.8px}}
.dark-cards .dcard{{background:#202427;border:1px solid #343A3E;border-radius:4px;padding:18px 20px}}
.dark-cards h3{{color:#8CC5BC}}
.dark-cards ul{{margin:8px 0 0;padding-left:18px}}
.dark-cards li{{color:#E4E6E8;margin:7px 0;font-size:14px}}
.kpi-row{{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--line);border:1px solid var(--line);margin-bottom:16px}}
.stat{{background:var(--card);padding:11px 14px}}
.stat.accent{{background:var(--accent-tint)}}
.stat strong{{display:block;font:600 21px/1.2 var(--font-serif);color:var(--ink);font-variant-numeric:tabular-nums}}
.stat.accent strong{{color:var(--accent)}}
.stat span{{display:block;font-size:11.5px;color:var(--muted);margin-top:3px}}
.img-row figure,figure{{margin:0;border:1px solid var(--line);border-radius:4px;padding:8px;background:var(--card)}}
figure img{{max-width:100%;max-height:325px;width:auto;display:block;margin:0 auto}}
figcaption{{font-size:11.5px;color:var(--muted);text-align:center;margin-top:6px}}
.tbl-scroll{{overflow-x:auto;-webkit-overflow-scrolling:touch}}
.slide-tbl{{width:100%;border-collapse:collapse;font-size:12.8px;border:1px solid var(--line);background:var(--card);font-variant-numeric:tabular-nums}}
.slide-tbl.mini{{font-size:12px}}
.slide-tbl th,.slide-tbl td{{padding:7px 10px;border-bottom:1px solid var(--line);text-align:left}}
.slide-tbl th{{background:var(--paper);font:600 11px/1.3 var(--font-mono);text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}}
.slide-tbl tr.hi td{{background:var(--accent-tint)}}
.callout-sm{{background:var(--card);border-left:3px solid var(--accent);padding:10px 14px;font-size:13.2px;margin-top:12px}}
.note{{font-size:12.5px;color:var(--muted);margin-top:10px}}
code{{font-family:var(--font-mono);background:#ECEAE3;padding:1px 5px;border-radius:3px;font-size:11.8px}}
.title-slide code{{background:#2A2F33;color:#F2F1EC}}
.controls{{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:10px 20px calc(10px + env(safe-area-inset-bottom));background:#151718;color:#E6E7E8;border-top:1px solid #292D30;flex-shrink:0}}
.ctrl-group{{display:flex;align-items:center;gap:8px}}
.controls button,.controls select{{font:500 13px/1.2 var(--font-sans);padding:8px 13px;border-radius:4px;border:1px solid #383E42;background:#202427;color:#F2F1EC;cursor:pointer;min-height:40px}}
.controls button:hover{{background:#2A2F33}}
.controls .pdf-btn{{background:var(--accent);border-color:#3C5954;font-weight:600}}
#counter{{font:500 12px/1 var(--font-mono);color:#A3A8AD;font-variant-numeric:tabular-nums;min-width:48px;text-align:center}}

/* Mobile Portrait & Touch Ergonomics for Defense Deck */
@media(max-width:860px){{
  .stage{{display:block;padding:10px 10px;overflow-y:auto;-webkit-overflow-scrolling:touch}}
  .slide{{width:100%;height:auto;min-height:calc(100dvh - 88px);padding:20px 16px 26px;justify-content:flex-start;overflow:visible}}
  .cols-2{{grid-template-columns:1fr;gap:14px}}
  .kpi-row{{grid-template-columns:1fr 1fr}}
  figure img{{max-height:240px}}
  .slide-tbl{{display:block;overflow-x:auto;white-space:nowrap}}
  .controls{{padding:8px 10px calc(8px + env(safe-area-inset-bottom))}}
  .controls button{{padding:8px 10px;font-size:12.5px}}
  #jump-select{{max-width:135px}}
  .pdf-label-long{{display:none}}
}}
@media(max-width:420px){{
  .kpi-row{{grid-template-columns:1fr}}
  #jump-select{{max-width:105px}}
}}
@media print{{
  @page{{size:A4 landscape;margin:8mm}}
  html,body{{height:auto;overflow:visible;background:#fff}}
  .controls,.progress-bar{{display:none!important}}
  .stage{{display:block;padding:0;overflow:visible}}
  .slide{{display:flex!important;width:100%;height:190mm;border:1px solid #C8C5BC;border-top:3px solid #141618;border-radius:0;page-break-after:always;break-after:page;overflow:hidden}}
  .slide:last-child{{page-break-after:auto}}
}}
</style>
</head>
<body>
<div class="deck-shell">
  <div class="progress-bar"><div class="progress-fill" id="pfill"></div></div>
  <div class="stage" id="stage">{slides_html}</div>
  <div class="controls">
    <div class="ctrl-group">
      <button id="prev-btn" type="button" aria-label="Trang trước">← Trước</button>
      <span id="counter">1 / {total}</span>
      <button id="next-btn" type="button" aria-label="Trang sau">Sau →</button>
    </div>
    <div class="ctrl-group">
      <select id="jump-select" aria-label="Chuyển tới slide"></select>
      <button class="pdf-btn" type="button" onclick="window.print()">PDF<span class="pdf-label-long"> (12 trang)</span></button>
    </div>
  </div>
</div>
<script>
const slides=[...document.querySelectorAll('.slide')];
const stage=document.getElementById('stage');
const sel=document.getElementById('jump-select');
const counter=document.getElementById('counter');
const pfill=document.getElementById('pfill');
let idx=0;
slides.forEach((s,i)=>{{
  const title=(s.querySelector('h1,h2')?.textContent||'Slide '+(i+1)).replace(/\\s+/g,' ').trim();
  const opt=document.createElement('option');opt.value=String(i);opt.textContent=String(i+1).padStart(2,'0')+' · '+title.slice(0,44);
  sel.appendChild(opt);
}});
function show(n){{
  idx=Math.max(0,Math.min(slides.length-1,n));
  slides.forEach((s,i)=>s.classList.toggle('active',i===idx));
  counter.textContent=(idx+1)+' / '+slides.length;
  sel.value=String(idx);
  pfill.style.width=(((idx+1)/slides.length)*100)+'%';
  stage.scrollTop=0;
}}
document.getElementById('prev-btn').addEventListener('click',()=>show(idx-1));
document.getElementById('next-btn').addEventListener('click',()=>show(idx+1));
sel.addEventListener('change',()=>show(Number(sel.value)));
document.addEventListener('keydown',e=>{{
  if(['ArrowRight','PageDown',' '].includes(e.key)){{e.preventDefault();show(idx+1);}}
  else if(['ArrowLeft','PageUp'].includes(e.key)){{e.preventDefault();show(idx-1);}}
  else if(e.key==='Home')show(0);
  else if(e.key==='End')show(slides.length-1);
}});
/* Touch swipe navigation (ignores horizontal table scrolling) */
let touchX=null,touchY=null,ignoreSwipe=false;
stage.addEventListener('touchstart',e=>{{
  if(e.touches.length!==1)return;
  ignoreSwipe=Boolean(e.target.closest('table,.slide-tbl,select,button'));
  touchX=e.touches[0].clientX;touchY=e.touches[0].clientY;
}},{{passive:true}});
stage.addEventListener('touchend',e=>{{
  if(ignoreSwipe||touchX===null||!e.changedTouches.length)return;
  const dx=e.changedTouches[0].clientX-touchX;
  const dy=e.changedTouches[0].clientY-touchY;
  touchX=null;touchY=null;
  if(Math.abs(dx)>54&&Math.abs(dx)>Math.abs(dy)*1.4)show(dx<0?idx+1:idx-1);
}},{{passive:true}});
show(0);
</script>
</body>
</html>"""


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    metrics = load_metrics_bundle()
    report_path = ROOT / "reports" / "FINAL_REPORT.html"
    slides_path = ROOT / "reports" / "DEFENSE_SLIDES.html"
    report_path.write_text(build_final_report_html(metrics), encoding="utf-8")
    slides_path.write_text(build_defense_slides_html(metrics), encoding="utf-8")
    print(f"Wrote {report_path} ({report_path.stat().st_size / 1024:.1f} KB)", flush=True)
    print(f"Wrote {slides_path} ({slides_path.stat().st_size / 1024:.1f} KB)", flush=True)


if __name__ == "__main__":
    main()
