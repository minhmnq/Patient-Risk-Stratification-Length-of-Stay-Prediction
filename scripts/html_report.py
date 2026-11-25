"""Generate a single offline HTML review report from aggregate experiment files."""
from __future__ import annotations

import base64
import html
import json
from pathlib import Path

import pandas as pd

from patient_risk.io import read_json


def script_json(value):
    # Escape the HTML parser's script terminator as well as JS line separators.
    return json.dumps(value, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c").replace(
        "\u2028", "\\u2028").replace("\u2029", "\\u2029")


def records(frame):
    return json.loads(frame.to_json(orient="records", force_ascii=False))


def table(frame):
    return '<div class="table-wrap">' + frame.to_html(index=False, border=0, classes="data-table", escape=True,
        float_format=lambda value: f"{value:.4f}", na_rep="—") + '</div>'


def image(path, alt):
    return f'<img class="chart" alt="{html.escape(alt, quote=True)}" src="data:image/png;base64,{base64.b64encode(path.read_bytes()).decode()}" loading="lazy">'


def build_html(destination: Path):
    manifest = read_json(destination / "manifest.json")
    cls = pd.read_csv(destination / "classification" / "test_metrics.csv")
    selected = str(cls.loc[cls.selected_by_cv, "model"].iloc[0])
    best = cls[cls.model == selected].iloc[0]
    reg = pd.read_csv(destination / "regression" / "test_metrics.csv")
    los_selected = str(reg.loc[reg.selected_by_cv, "model"].iloc[0])
    core_los = reg.loc[reg.model == los_selected].iloc[0]
    data = {"classCV": records(pd.read_csv(destination / "classification" / "cv_summary.csv")),
        "classTest": records(cls), "subgroups": records(pd.read_csv(destination / "classification_subgroups.csv")),
        "selected": selected}
    los_extra = '<p>Chưa có phần mở rộng LOS trong bản tổng hợp này.</p>'
    if (destination / "los_extension" / "manifest.json").exists():
        los_meta = read_json(destination / "los_extension" / "manifest.json")
        los_table = pd.read_csv(destination / "los_extension" / "cv_summary.csv")
        los_extra = f'''<div class="phase"><span class="tag dev">Chỉ development</span><h3>Mục tiêu sai số tuyệt đối</h3>
        <p>Extension <code>{html.escape(los_meta['extension_id'])}</code>. Cùng năm fold bệnh nhân và tám biến nhập viện.
        Điểm này dùng để chọn cấu hình; chưa có đánh giá test độc lập cho mô hình mới.</p>{table(los_table)}
        {image(destination/'los_extension'/'cv_mae.png','MAE kiểm định chéo của phần mở rộng LOS')}
        <p>MAE giảm nhưng RMSE tăng. Phải đánh giá sự đánh đổi này và sai số ở các lượt dài, không chỉ báo cáo một chỉ số thuận lợi.</p></div>'''
    cluster_extra = ''
    if (destination / "cluster_sensitivity" / "manifest.json").exists():
        sensitivity = destination / "cluster_sensitivity"
        cluster_extra = f'''<h3>Độ nhạy với biến đầu vào</h3><span class="tag dev">Biến thể mới: chỉ development</span>
        <p>Giữ k=3, mẫu và seed để so sánh việc bỏ biến nhân khẩu học. ARI đo tính nhất quán;
        Silhouette giữa các tập biến thuộc các không gian khác nhau nên không dùng để chọn “biến thể tốt nhất”.</p>
        {table(pd.read_csv(sensitivity/'summary.csv'))}{image(sensitivity/'stability.png','Độ ổn định phân cụm khi bỏ các nhóm biến')}
        <h3>Bất định ở các cụm test gốc</h3><span class="tag">Phân tích mô tả sau lượt test</span>
        <p>500 lần bootstrap theo bệnh nhân. Giữ cùng trọng số cho mọi lượt/cụm của một người.
        Khoảng 95% theo từng cặp, chưa hiệu chỉnh nhiều so sánh; không bao gồm bất định do học medoid.</p>
        {image(sensitivity/'original_test_risks.png','Tỷ lệ tái nhập viện theo cụm cùng khoảng bootstrap 95%')}
        {table(pd.read_csv(sensitivity/'original_log1p_test_contrasts.csv'))}
        <p>Khoảng chênh lệch chứa 0 không chứng minh hai rủi ro tương đương. Kết quả hiện tại chưa xác lập các tầng rủi ro rõ ràng.</p>'''
    demo = []
    for name, label in [("los_initial", "LOS ban đầu"), ("los_extension", "LOS mở rộng"), ("readmission", "Tái nhập viện")]:
        path = destination / "demo" / f"{name}.csv"
        if path.exists():
            demo.append(f'<h3>{label}</h3>{table(pd.read_csv(path, keep_default_na=False))}')
    template = r'''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>Patient Risk — Báo cáo thực nghiệm</title>
<style>
:root{--nav:#14283d;--text:#172e43;--muted:#536878;--teal:#087e8b;--line:#dce5ec;--paper:#fff;--bg:#f1f5f8}
*{box-sizing:border-box}body{margin:0;color:var(--text);font:15px/1.65 'Segoe UI',Arial,sans-serif;background:var(--bg)}
aside{position:fixed;inset:0 auto 0 0;width:220px;padding:30px 20px;background:var(--nav);color:#e6eef5;overflow:auto}
.brand{font-size:23px;font-weight:700;letter-spacing:-.5px}.brand-sub{font-size:12px;color:#9db4c6;margin:5px 0 28px}
nav a{display:block;color:#c8d9e6;text-decoration:none;padding:9px 12px;margin:3px 0;border-radius:6px}nav a:hover,nav a:focus{background:#29465d;color:white}
.nav-note{font-size:12px;color:#9db4c6;margin:35px 12px 0}main{margin-left:220px;padding:38px 5vw 60px;max-width:1600px}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:20px}h1{font-size:32px;line-height:1.25;letter-spacing:-.6px;margin:10px 0}h2{font-size:24px;line-height:1.35;margin:0 0 15px}h3{font-size:18px;margin:25px 0 10px}
.eyebrow{color:var(--teal);text-transform:uppercase;font-size:12px;letter-spacing:1.3px;font-weight:700}.lead{color:var(--muted);max-width:780px;font-size:16px}
button,select,input{font:inherit;border:1px solid #bbcbd7;border-radius:6px;padding:8px 12px;background:white;color:var(--text)}button{cursor:pointer;white-space:nowrap}button:hover{background:#e7eff4}
.cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin:28px 0}.card{background:var(--paper);border:1px solid var(--line);border-radius:10px;padding:20px}.value{font-size:32px;font-weight:700;letter-spacing:-.6px}.caption{font-size:13px;color:var(--muted)}
section{background:white;border:1px solid var(--line);border-radius:10px;padding:28px;margin:22px 0;scroll-margin-top:20px}.section-heading{display:flex;align-items:center;gap:15px;flex-wrap:wrap}.tag{display:inline-block;background:#e6f2f2;color:#075a62;font-size:12px;font-weight:600;border-radius:4px;padding:3px 8px}.tag.dev{background:#fff1d5;color:#865600}
p{margin:10px 0 16px}.note{border-left:3px solid #b8c9d7;padding:4px 14px;color:var(--muted);margin:20px 0}.controls{display:flex;gap:15px;align-items:center;flex-wrap:wrap;margin:20px 0}.controls label{font-size:13px;font-weight:600}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:6px;margin:16px 0}.data-table{border-collapse:collapse;width:100%;font-size:13px;text-align:left}.data-table th{background:#eaf1f6;font-weight:600;padding:11px 12px;border-bottom:1px solid var(--line);white-space:nowrap;text-align:left}.data-table td{padding:9px 12px;border-bottom:1px solid #edf1f5;white-space:nowrap}.data-table tbody tr:last-child td{border-bottom:0}.data-table tbody tr:nth-child(even){background:#fafcfd}
.chart{display:block;max-width:100%;height:auto;margin:22px auto;border-radius:3px}.grid-two{display:grid;grid-template-columns:1fr 1fr;gap:25px}.phase{border:1px solid #eadfc7;background:#fffdf9;border-radius:8px;padding:22px;margin-top:24px}code,pre{font-family:Consolas,monospace;font-size:12px}code{background:#f1f5f8;padding:2px 5px;border-radius:3px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#14283d;color:#e6eef5;padding:18px;border-radius:6px;line-height:1.8}footer{color:var(--muted);font-size:12px;margin-top:30px}a{color:#076c83}details{margin:20px 0}summary{cursor:pointer;font-weight:600}.status{margin-top:9px;color:var(--muted);font-size:12px}
@media(max-width:1000px){aside{position:static;width:auto;padding:18px 25px}aside nav{display:flex;flex-wrap:wrap}.brand-sub{margin:0 0 10px}.nav-note{display:none}main{margin:0;padding:25px}.grid-two{grid-template-columns:1fr}}
@media(max-width:600px){header{display:block}.cards{grid-template-columns:1fr}.card{padding:15px}.value{font-size:27px}section{padding:20px}h1{font-size:27px}.controls{align-items:flex-start;flex-direction:column}}
@media print{aside,.controls,.no-print{display:none}main{margin:0;padding:0;max-width:none}body{background:white;font-size:10pt}section{border:0;padding:12px 0;margin:15px 0;break-inside:auto}.cards{gap:8px}.card{padding:10px}.chart{max-height:19cm;object-fit:contain;break-inside:avoid}.table-wrap{overflow:visible;border:0}.data-table{font-size:8pt}.data-table td,.data-table th{padding:5px;white-space:normal}h2,h3{break-after:avoid}thead{display:table-header-group}tr{break-inside:avoid}.grid-two{display:block}@page{size:A4;margin:15mm}}
</style></head><body>
<aside><div class="brand">Patient Risk</div><div class="brand-sub">UCI Diabetes · CRISP-DM</div><nav aria-label="Mục lục">
<a href="#overview">Tổng quan</a><a href="#data">Dữ liệu</a><a href="#readmission">Tái nhập viện</a><a href="#los">Số ngày nằm viện</a><a href="#clusters">Phân cụm</a><a href="#rules">Luật chẩn đoán</a><a href="#demo">Demo CSV</a><a href="#reproduce">Tái lập</a></nav>
<p class="nav-note">Bản xem ngoại tuyến.<br>Biểu đồ và bảng được nhúng trong một tệp HTML.</p></aside>
<main><header id="overview"><div><div class="eyebrow">Báo cáo thực nghiệm</div><h1>Từ hồ sơ nội trú đến kết quả có thể đối chiếu</h1>
<p class="lead">Dự báo tái nhập viện có cải thiện so với baseline. LOS và phân tầng rủi ro còn những giới hạn cần trình bày cùng kết quả.</p><div class="status">Lượt gốc <code>{{RUN}}</code> · chia theo bệnh nhân · không giao người giữa train và test</div></div><button class="no-print" onclick="window.print()">In / lưu PDF</button></header>
<div class="cards"><div class="card"><div class="caption">Macro-F1 tái nhập viện · test gốc</div><div class="value">{{F1}}</div><div class="caption">Baseline 0,233 · ba lớp</div></div>
<div class="card"><div class="caption">Average Precision lớp &lt;30 · test gốc</div><div class="value">{{AP}}</div><div class="caption">Mốc prevalence 0,109</div></div>
<div class="card"><div class="caption">MAE LOS được chọn · test gốc</div><div class="value">{{MAE}} <span style="font-size:16px">ngày</span></div><div class="caption">Mô hình trung vị · đầu vào lúc nhập viện</div></div></div>
<section id="data"><h2>Dữ liệu và thời điểm dự báo</h2><p>101.766 lượt của 71.518 bệnh nhân tại nguồn UCI giai đoạn 1999–2008. Một dòng là một lượt, một bệnh nhân có thể có nhiều lượt. Mã người chỉ dùng để chia tập và đối chiếu.</p>
{{FLOW}}<div class="grid-two"><div><h3>Lúc nhập viện</h3><p>Tuổi, giới tính, chủng tộc, loại/nguồn nhập viện và ba biến tiền sử một năm. LOS chỉ dùng tám biến này.</p></div><div><h3>Lúc xuất viện</h3><p>Thêm chẩn đoán, xét nghiệm, thuốc, thống kê đợt, LOS và hình thức xuất viện cho bài toán tái nhập viện. Không đưa nhãn hoặc ID vào mô hình.</p></div></div>
{{DISTRIBUTIONS}}<details><summary>Thiếu dữ liệu và giới hạn nguồn</summary>{{MISSING}}<p>Chuỗi <code>None</code> của xét nghiệm có nghĩa chưa thực hiện; dấu <code>?</code> là thiếu. Nguồn chỉ chọn LOS 1–14 ngày, có ba trường chẩn đoán chi tiết và có thể bỏ sót tái nhập viện ngoài hệ thống.</p></details></section>
<section id="readmission"><div class="section-heading"><h2>Tái nhập viện</h2><span class="tag">Test của thiết kế ban đầu</span></div>
<p>Chọn cấu hình bằng Macro-F1 qua năm fold development theo bệnh nhân. Xem kết quả ở đúng giai đoạn; số CV và test không phải hai kết quả trên cùng tập.</p>
<div class="controls"><label for="cls-phase">Giai đoạn</label><select id="cls-phase"><option value="test">Test gốc</option><option value="cv">Development CV</option></select></div><div id="class-table"></div>
<div class="grid-two">{{CONFUSION}}{{PR}}</div><p class="note">Recall lớp &lt;30 khoảng 45%, precision khoảng 19%. Điểm số lớp chưa được hiệu chỉnh thành xác suất lâm sàng.</p>
<details><summary>Biến mô hình phụ thuộc trên development validation</summary>{{IMPORTANCE}}<p>Hoán vị trên tối đa 4.000 lượt validation, ba lần lặp. SD không phải khoảng tin cậy. Vai trò của biến tương quan có thể bị che; không suy ra nhân quả.</p></details>
<h3>Nhóm dễ dự báo sai</h3><div class="controls"><label for="subgroup">Chọn nhóm</label><select id="subgroup"><option value="prior_inpatient">Tiền sử nội trú</option><option value="age">Tuổi</option><option value="gender">Giới tính</option><option value="race">Chủng tộc</option><option value="admission_type">Loại nhập viện</option></select></div><div id="subgroup-table"></div><p class="caption">Mô hình cố định, chỉ phân tích lỗi. Nhóm ít hơn 100 lượt được gắn cờ; chưa có khoảng tin cậy riêng hoặc kết luận về công bằng.</p></section>
<section id="los"><div class="section-heading"><h2>Số ngày nằm viện</h2><span class="tag">Test ban đầu</span></div><p>Trong các cấu hình ban đầu, dự báo trung vị có MAE CV thấp nhất. Ridge và Random Forest cải thiện RMSE nhưng chưa vượt baseline về MAE.</p>{{LOS_TEST}}{{LOS_ERRORS}}
{{LOS_COMPARISON}}{{LOS_EXTRA}}</section>
<section id="clusters"><h2>Phân cụm hồ sơ nhập viện</h2><p>Gower + K-Medoids trên mẫu, gán lượt còn lại tới medoid. Chọn cụm bằng tiêu chí không giám sát trước khi xem kết cục. Độ ổn định cấu trúc chưa chứng minh khả năng phân tầng rủi ro.</p>{{CLUSTER_PLOT}}{{CLUSTER_EXTRA}}</section>
<section id="rules"><h2>Chẩn đoán đồng xuất hiện</h2><p>FP-Growth: support ≥2%, confidence ≥60%, lift &gt;1,2. Mỗi lượt tạo một tập chẩn đoán phân biệt. Cấp nhóm bệnh không có luật đạt đồng thời các ngưỡng; cấp ICD chi tiết có luật 411 → 414 được chốt trên development và tính lại trên test.</p>
<h3>Luật chi tiết trên test</h3>{{RULES}}<p class="note">Hai cấp có mẫu số giỏ không rỗng riêng, vẫn giữ giỏ một phần tử. Luật mô tả đồng xuất hiện trong ba chẩn đoán được công bố; mũi tên không chứng minh nhân quả.</p></section>
<section id="demo"><h2>Demo suy luận từ CSV</h2><p>Ba đầu vào được tự viết để minh họa định dạng. Các bảng dưới đây là đầu ra thực của mô hình đã lưu; không có nhãn đúng để đo độ chính xác từ các ví dụ này. Bản HTML hiển thị kết quả đã tính, không chạy model trong trình duyệt.</p>{{DEMO}}
<pre>.\.venv\Scripts\python.exe -X utf8 -m patient_risk.serving.predict --base-run {{RUN}} --task readmission --input examples/discharge.csv --output artifacts/predictions/readmission.csv</pre></section>
<section id="reproduce"><h2>Chạy lại và phạm vi kết luận</h2><p>Mã nguồn, khóa thư viện, cấu hình, checksum, notebook đã thực thi và các bảng tổng hợp đi cùng gói bàn giao. Các mô hình nhị phân và dữ liệu gốc nằm ngoài ZIP tổng hợp; cần chạy lại hoặc chuyển đầy đủ các tệp mô hình có checksum khi demo suy luận tại máy khác.</p>
<pre>powershell -ExecutionPolicy Bypass -File scripts/run.ps1
powershell -ExecutionPolicy Bypass -File scripts/run_refinement.ps1 -BaseRun {{RUN}}</pre>
<p>Test gốc đã được xem. Các mở rộng sau đó chỉ báo cáo development hoặc phân tích mô tả của mô hình cố định, không được gọi là kiểm chứng độc lập mới. Dữ liệu lịch sử và phạm vi 1–14 ngày giới hạn khả năng suy rộng.</p><p>Nguồn dữ liệu: <a href="https://doi.org/10.24432/C5230J">UCI Diabetes 130-US Hospitals</a> · CC BY 4.0.</p></section>
<footer>Patient Risk study · Bản HTML chỉ dùng bảng tổng hợp và ảnh nhúng. Không gửi dữ liệu ra mạng.</footer></main>
<script id="report-data" type="application/json">{{DATA}}</script>
<script>
'use strict';
const report = JSON.parse(document.getElementById('report-data').textContent);
function showTable(target,rows,columns){
 const container=document.getElementById(target); container.replaceChildren();
 const wrap=document.createElement('div');wrap.className='table-wrap';
 const table=document.createElement('table');table.className='data-table';
 const head=table.createTHead().insertRow();columns.forEach(([key,label])=>{let th=document.createElement('th');th.scope='col';th.textContent=label;head.appendChild(th);});
 const body=table.createTBody();rows.forEach(row=>{let tr=body.insertRow();columns.forEach(([key])=>{let td=tr.insertCell();let value=row[key];td.textContent=value===null||value===undefined?'—':typeof value==='number'?(Number.isInteger(value)?value.toLocaleString('vi-VN'):value.toLocaleString('vi-VN',{minimumFractionDigits:4,maximumFractionDigits:4})):String(value);});});wrap.appendChild(table);container.appendChild(wrap);
}
function updateClass(){let phase=document.getElementById('cls-phase').value;
 showTable('class-table',phase==='test'?report.classTest:report.classCV,phase==='test'?[['model','Mô hình'],['encounters','Số lượt'],['macro_f1','Macro-F1'],['early_ap','AP <30'],['early_prevalence','Tỷ lệ <30']]:[['model','Mô hình'],['macro_f1_mean','Macro-F1 TB'],['macro_f1_std','SD'],['early_ap_mean','AP <30 TB'],['early_ap_std','SD AP']]);}
function updateGroup(){let group=document.getElementById('subgroup').value;showTable('subgroup-table',report.subgroups.filter(row=>row.model===report.selected&&row.feature===group),[['group','Nhóm'],['encounters','Lượt'],['patients','Bệnh nhân'],['early_events','Ca <30'],['early_precision','Precision <30'],['early_recall','Recall <30'],['small_group','Nhóm nhỏ']]);}
document.getElementById('cls-phase').addEventListener('change',updateClass);document.getElementById('subgroup').addEventListener('change',updateGroup);updateClass();updateGroup();
</script></body></html>'''
    replacements = {"RUN": html.escape(manifest["run_id"]), "F1": f"{best.macro_f1:.3f}",
        "AP": f"{best.early_ap:.3f}", "MAE": f"{core_los.mae:.3f}", "DATA": script_json(data),
        "FLOW": table(pd.read_csv(destination/"cohort_flow.csv")),
        "DISTRIBUTIONS": image(destination/"figures"/"source_distributions.png", "Phân bố số ngày nằm viện và số lượt của bệnh nhân"),
        "MISSING": image(destination/"figures"/"missingness.png", "Tỷ lệ dữ liệu thiếu"),
        "CONFUSION": image(destination/"figures"/"confusion_matrix.png", "Ma trận nhầm lẫn ba lớp trên test"),
        "PR": image(destination/"figures"/"early_precision_recall.png", "Precision recall lớp tái nhập viện sớm trên test"),
        "IMPORTANCE": image(destination/"figures"/"permutation_importance.png", "Permutation importance trên development validation"),
        "LOS_TEST": table(reg), "LOS_ERRORS": image(destination/"figures"/"los_group_error.png", "Sai số LOS theo nhóm thời gian thực tế"),
        "LOS_EXTRA": los_extra, "CLUSTER_PLOT": image(destination/"figures"/"clustering_selection.png", "Silhouette theo số cụm trên development"),
        "CLUSTER_EXTRA": cluster_extra, "RULES": table(pd.read_csv(destination/"association"/"icd3_test_rules.csv")),
        "DEMO": "".join(demo)}
    replacements["LOS_COMPARISON"] = ""
    if (destination / "cohort_audit.csv").exists():
        counts = pd.read_csv(destination / "cohort_audit.csv")
        replacements["FLOW"] = table(counts.drop(columns=[c for c in counts if c.endswith("_fraction")]))
        replacements["FLOW"] += '<p><a href="missingness_by_cohort.csv">Tỷ lệ thiếu theo biến và điều kiện lọc (CSV)</a></p>'
    if (destination / "development_comparisons.csv").exists():
        comparisons = pd.read_csv(destination / "development_comparisons.csv")
        trees = comparisons.loc[comparisons.task.eq("classification"),
                                ["class_weight", "prior_features", "macro_f1_mean", "early_ap_mean"]]
        ridge = comparisons.loc[comparisons.task.eq("regression"),
                                ["model", "prior_features", "mae_mean", "rmse_mean"]]
        replacements["IMPORTANCE"] += "<h3>Trọng số cây và cách gộp tiền sử trên năm fold phát triển</h3>" + table(trees)
        replacements["LOS_COMPARISON"] = "<h3>Ridge với ba biến tiền sử và tổng số lượt trên năm fold phát triển</h3>" + table(ridge)
    for key, value in replacements.items():
        template = template.replace("{{"+key+"}}", value)
    target = destination / "index.html"
    target.write_text(template, encoding="utf-8")
    return target
