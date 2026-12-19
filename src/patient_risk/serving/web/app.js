'use strict';

let metadata = null;

const titles = {
  los: [
    'Ước tính số ngày nằm viện ngay khi tiếp nhận',
    'Dựa trên 8 thông tin hành chính và tiền sử khám chữa bệnh sẵn có lúc người bệnh mới làm thủ tục nhập viện.'
  ],
  readmission: [
    'Đánh giá nguy cơ tái nhập viện trong 30 ngày',
    'Sử dụng hồ sơ tổng kết khi người bệnh chuẩn bị ra viện để ước tính khả năng phải nhập viện trở lại sớm.'
  ],
  cluster: [
    'Đối chiếu với các nhóm bệnh án từng điều trị',
    'Xem hoàn cảnh tiếp nhận của người bệnh giống với nhóm bệnh nhân nào nhất trong lịch sử bệnh viện.'
  ],
  batch: [
    'Tính dự báo cho danh sách nhiều hồ sơ (CSV)',
    'Tải lên tệp bảng tính CSV để tính hàng loạt, xem biểu đồ phân bố của cả danh sách và tải tệp kết quả.'
  ],
  rules: [
    'Tra cứu các chẩn đoán thường gặp cùng nhau',
    'Kiểm tra xem các mã bệnh ICD-9 trong hồ sơ có hay đi kèm với bệnh lý nào khác trong cùng đợt nằm viện hay không.'
  ],
  overview: [
    'Bức tranh số liệu bệnh viện & so sánh các mô hình',
    'Tổng hợp biểu đồ phân bố từ 101.766 lượt điều trị thực tế và kết quả đối chiếu độc lập giữa các phương pháp dự báo.'
  ]
};

const names = {
  age: 'Độ tuổi',
  gender: 'Giới tính',
  race: 'Nhóm chủng tộc (theo hồ sơ gốc)',
  admission_type_id: 'Hình thức vào viện',
  admission_source_id: 'Nơi chuyển / giới thiệu đến',
  number_outpatient: 'Số lần khám ngoại trú (12 tháng qua)',
  number_emergency: 'Số lần vào cấp cứu (12 tháng qua)',
  number_inpatient: 'Số lần từng nằm viện (12 tháng qua)',
  medical_specialty: 'Chuyên khoa tiếp nhận',
  discharge_disposition_id: 'Nơi chuyển về sau khi ra viện',
  diag_1: 'Mã bệnh chính (ICD-9)',
  diag_2: 'Mã bệnh kèm theo 1 (ICD-9)',
  diag_3: 'Mã bệnh kèm theo 2 (ICD-9)',
  time_in_hospital: 'Tổng số ngày nằm viện đợt này',
  num_lab_procedures: 'Số lượng xét nghiệm đã làm',
  num_procedures: 'Số thủ thuật / can thiệp',
  num_medications: 'Số loại thuốc sử dụng trong đợt',
  number_diagnoses: 'Tổng số bệnh lý ghi nhận',
  max_glu_serum: 'Đường huyết thanh cao nhất',
  A1Cresult: 'Chỉ số đường huyết HbA1c',
  change: 'Có điều chỉnh phác đồ thuốc tiểu đường',
  diabetesMed: 'Có kê thuốc điều trị tiểu đường',
  insulin: 'Thuốc tiêm Insulin',
  metformin: 'Thuốc viên Metformin'
};

const viMappings = {
  admission_type_id: {
    '1': 'Nhập viện cấp cứu',
    '2': 'Nhập viện khẩn',
    '3': 'Nhập viện theo lịch hẹn',
    '4': 'Sơ sinh',
    '5': 'Chưa ghi nhận',
    '6': 'Không xác định',
    '7': 'Trung tâm chấn thương',
    '8': 'Chưa phân loại'
  },
  admission_source_id: {
    '1': 'Bác sĩ khám giới thiệu vào',
    '2': 'Phòng khám chuyển vào',
    '3': 'Cơ sở quản lý sức khỏe chuyển vào',
    '4': 'Chuyển viện từ bệnh viện khác',
    '5': 'Chuyển từ cơ sở điều dưỡng',
    '6': 'Chuyển từ cơ sở y tế khác',
    '7': 'Từ khoa cấp cứu chuyển lên',
    '9': 'Chưa có thông tin',
    '17': 'Không xác định'
  },
  discharge_disposition_id: {
    '1': 'Cho về nhà tự theo dõi',
    '2': 'Chuyển sang bệnh viện điều trị ngắn hạn khác',
    '3': 'Chuyển sang cơ sở điều dưỡng có chuyên môn (SNF)',
    '4': 'Chuyển sang cơ sở chăm sóc trung gian',
    '5': 'Chuyển sang cơ sở điều trị nội trú khác',
    '6': 'Về nhà có nhân viên y tế chăm sóc tại nhà',
    '7': 'Tự ý xin ra viện trái lời khuyên bác sĩ',
    '18': 'Chưa ghi nhận nơi chuyển',
    '22': 'Chuyển sang khoa phục hồi chức năng nội trú',
    '23': 'Chuyển sang bệnh viện chăm sóc dài hạn',
    '25': 'Chưa ánh xạ mã xuất viện',
    '28': 'Chuyển sang khoa tâm thần'
  }
};

const groupNames = {
  Circulatory: 'Bệnh tim mạch / tuần hoàn',
  Respiratory: 'Bệnh đường hô hấp',
  Digestive: 'Bệnh tiêu hóa',
  Diabetes: 'Đái tháo đường',
  Injury: 'Chấn thương hoặc ngộ độc',
  Musculoskeletal: 'Bệnh cơ xương khớp',
  Genitourinary: 'Bệnh thận – tiết niệu / sinh dục',
  Neoplasms: 'Khối u / ung bướu',
  Other: 'Nhóm bệnh lý khác',
  Missing: 'Chưa ghi mã bệnh'
};

const icdDescriptions = {
  '250': 'Đái tháo đường',
  '276': 'Rối loạn nước, điện giải hoặc thăng bằng kiềm toan',
  '401': 'Tăng huyết áp nguyên phát',
  '403': 'Bệnh thận do tăng huyết áp',
  '410': 'Nhồi máu cơ tim cấp',
  '411': 'Bệnh tim thiếu máu cục bộ cấp / bán cấp khác (đau thắt ngực không ổn định)',
  '414': 'Bệnh tim thiếu máu cục bộ mạn tính (bệnh mạch vành mạn)',
  '427': 'Rối loạn nhịp tim',
  '428': 'Suy tim',
  '486': 'Viêm phổi',
  '491': 'Viêm phế quản mạn',
  '496': 'Bệnh phổi tắc nghẽn mạn tính (COPD)',
  '584': 'Suy thận cấp',
  '585': 'Bệnh thận mạn tính',
  '599': 'Nhiễm trùng tiết niệu / rối loạn đường tiểu',
  '780': 'Triệu chứng toàn thân (ngất, sốt, chóng mặt)',
  '786': 'Triệu chứng hô hấp / đau ngực'
};

const clusterProfilesInfo = {
  0: {
    shortName: 'Nhóm 1 (Cấp cứu · đa số nam)',
    title: 'Nhóm 1 — Bệnh nhân vào viện qua khoa cấp cứu (đa số là nam giới lớn tuổi)',
    summary: 'Nhóm này chủ yếu gồm các bệnh nhân nhập viện khẩn từ khoa cấp cứu, độ tuổi phổ biến từ 60 đến 79 tuổi, có tiền sử từng nằm viện rải rác trong năm trước (trung bình khoảng 0,66 lần/năm).'
  },
  1: {
    shortName: 'Nhóm 2 (Nhập viện theo lịch hẹn)',
    title: 'Nhóm 2 — Bệnh nhân nhập viện theo lịch hẹn hoặc bác sĩ giới thiệu',
    summary: 'Nhóm này chủ yếu vào viện chủ động theo kế hoạch điều trị hoặc có giấy giới thiệu từ bác sĩ phòng khám, ít phải đi cấp cứu đột xuất trong năm trước hơn hai nhóm còn lại.'
  },
  2: {
    shortName: 'Nhóm 3 (Cấp cứu · đa số nữ)',
    title: 'Nhóm 3 — Bệnh nhân vào viện qua khoa cấp cứu (đa số là nữ giới lớn tuổi)',
    summary: 'Nhóm này chủ yếu nhập viện khẩn qua khoa cấp cứu, độ tuổi thường gặp từ 70 đến 79 tuổi và có tần suất từng phải đi cấp cứu hoặc nằm viện năm trước nhỉnh hơn hai nhóm kia.'
  }
};

const modelFriendlyNames = {
  dummy: 'Mức trung vị cố định (4 ngày)',
  dummy_median: 'Mức trung vị cố định (4 ngày)',
  dummy_prior: 'Mức tỷ lệ nền cố định (Baseline)',
  hgb_absolute_15: 'Gradient Boosting (HGB — bản mở rộng)',
  hgb_extension_489de08c27f3: 'Gradient Boosting (HGB — bản mở rộng)',
  random_forest_balanced: 'Random Forest cân bằng lớp (bản gốc)',
  rf_balanced_base: 'Random Forest cân bằng lớp (bản gốc)',
  catboost_depth5: 'CatBoost CPU (đang phục vụ)',
  catboost_depth7: 'CatBoost CPU (đang phục vụ)',
  catboost_cpu_deployed: 'CatBoost CPU (đang phục vụ)',
  catboost_gpu_d7_1200: 'CatBoost GPU (1.200 cây, sâu 7)',
  catboost_gpu_multiq: 'CatBoost dự báo phân vị (MultiQuantile)',
  lgbm_full: 'LightGBM (1.000 cây)',
  tabicl_full_e8: 'TabICLv2 toàn phần (65k ngữ cảnh)',
  tabicl_full_e8_prior_adj: 'TabICLv2 toàn phần (63,7k ngữ cảnh)',
  tabicl_topics_e8_prior_adj: 'TabICLv2 + mã hóa chuyên khoa Skrub',
  tabpfn_ctx10k_e8: 'TabPFN v2 (10k ngữ cảnh)',
  nested_ensemble: 'Tổ hợp đa mô hình (Nested Ensemble)'
};

const shapFeatureNames = {
  number__number_inpatient: 'Số lần từng nằm viện trong 12 tháng trước',
  category__discharge_disposition_id_1: 'Xuất viện cho về nhà tự theo dõi',
  number__number_diagnoses: 'Tổng số bệnh lý ghi nhận trong đợt',
  number__age: 'Độ tuổi của người bệnh',
  number__num_medications: 'Tổng số loại thuốc sử dụng trong đợt',
  category__diag_1_group_Circulatory: 'Bệnh chính thuộc nhóm tim mạch / tuần hoàn',
  number__number_emergency: 'Số lần vào khoa cấp cứu 12 tháng trước',
  number__time_in_hospital: 'Tổng số ngày nằm viện của đợt điều trị này',
  number__num_lab_procedures: 'Số lượng xét nghiệm đã thực hiện',
  category__diag_1_group_Respiratory: 'Bệnh chính thuộc nhóm đường hô hấp',
  category__diabetesMed_Yes: 'Đang có chỉ định thuốc đái tháo đường',
  category__discharge_disposition_id_5: 'Chuyển tiếp sang cơ sở điều trị nội trú khác',
  category__insulin_Down: 'Phác đồ tiêm Insulin vừa được giảm liều',
  category__discharge_disposition_id_6: 'Về nhà có nhân viên y tế chăm sóc tại nhà',
  number__num_procedures: 'Số lượng thủ thuật / can thiệp y khoa'
};

const csvColumnLabels = {
  input_row: 'Dòng',
  encounter_id: 'Mã lượt khám',
  patient_nbr: 'Mã bệnh nhân',
  predicted_days: 'Dự kiến nằm viện (ngày)',
  interval_low_80: 'Khoảng thường gặp (từ ngày)',
  interval_high_80: 'Khoảng thường gặp (đến ngày)',
  interval_coverage_oof: 'Tỷ lệ ca nằm trong khoảng',
  predicted_readmission: 'Nhóm phân loại chính',
  calibrated_prob_lt30: 'Nguy cơ tái nhập <30 ngày',
  risk_tier: 'Mức độ ưu tiên theo dõi',
  score_lt30: 'Điểm thô <30 ngày',
  score_gt30: 'Điểm thô >30 ngày',
  score_no: 'Điểm thô chưa tái nhập'
};

const format = (n, digits = 2) => Number(n).toLocaleString('vi-VN', { maximumFractionDigits: digits, minimumFractionDigits: 0 });
const formatFixed = (n, digits = 1) => Number(n).toLocaleString('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits });
const percent = (n, digits = 1) => formatFixed(Number(n) * 100, digits) + '%';
const el = (tag, text, className) => {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (className) e.className = className;
  return e;
};

function humanFeatureValue(feature, rawValue) {
  const v = String(rawValue ?? '').trim();
  if (!v || v === 'Missing' || v === '?' || v === 'null' || (v === 'None' && !['max_glu_serum', 'A1Cresult'].includes(feature))) {
    return 'Chưa ghi nhận';
  }
  if (feature === 'age') {
    const m = v.match(/^\[(\d+)-(\d+)\)$/);
    if (m) return `${m[1]}–${Number(m[2]) - 1} tuổi`;
    return v;
  }
  if (feature === 'gender') return { Female: 'Nữ', Male: 'Nam', 'Unknown/Invalid': 'Chưa xác định' }[v] || v;
  if (feature === 'race') {
    return {
      Caucasian: 'Da trắng (Caucasian)',
      AfricanAmerican: 'Gốc Phi (AfricanAmerican)',
      Hispanic: 'Gốc Mỹ Latinh (Hispanic)',
      Asian: 'Châu Á (Asian)',
      Other: 'Nhóm khác',
      '?': 'Chưa ghi nhận',
      Missing: 'Chưa ghi nhận'
    }[v] || v;
  }
  if (feature === 'prior_inpatient') {
    return { '0': 'Chưa nằm viện năm trước (0 lần)', '1': 'Từng nằm viện 1 lần', '2+': 'Từng nằm viện từ 2 lần trở lên' }[v] || v;
  }
  if (viMappings[feature]?.[v]) return viMappings[feature][v];
  if (metadata?.mapping?.[feature]?.[v]) return metadata.mapping[feature][v];
  if (feature.endsWith('_group')) return groupNames[v] || v;
  if (['number_inpatient', 'number_emergency', 'number_outpatient'].includes(feature)) return `${v} lần`;
  if (feature === 'time_in_hospital') return `${v} ngày`;
  if (feature === 'number_diagnoses') return `${v} bệnh lý`;
  if (feature === 'num_medications') return `${v} loại thuốc`;
  if (feature === 'num_lab_procedures') return `${v} xét nghiệm`;
  if (feature === 'num_procedures') return `${v} thủ thuật`;
  if (['max_glu_serum', 'A1Cresult'].includes(feature)) {
    return { None: 'Chưa làm xét nghiệm', Norm: 'Bình thường', '>200': 'Cao trên 200 mg/dL', '>300': 'Rất cao trên 300 mg/dL', '>7': 'Trên 7%', '>8': 'Trên 8%' }[v] || v;
  }
  if (feature === 'change') return { No: 'Không đổi thuốc', Ch: 'Có chỉnh thuốc' }[v] || v;
  if (feature === 'diabetesMed') return { Yes: 'Có dùng thuốc', No: 'Không dùng thuốc' }[v] || v;
  if (['No', 'Steady', 'Up', 'Down'].includes(v)) {
    return { No: 'Không dùng', Steady: 'Giữ nguyên liều', Up: 'Tăng liều', Down: 'Giảm liều' }[v];
  }
  return v;
}

function describeIcdCode(code) {
  const c = String(code).trim();
  const base = c.split('.')[0].padStart(3, '0');
  return icdDescriptions[base] ? `${c} (${icdDescriptions[base]})` : `Mã ${c}`;
}

/* Reusable Clean Horizontal Bar Chart */
function renderHorizontalBars(container, items, maxOverride = null) {
  const maxVal = maxOverride || Math.max(...items.map(i => Number(i.value) || 0), 1e-6);
  const list = el('div', undefined, 'hbar-list');
  items.forEach(item => {
    const row = el('div', undefined, 'hbar-row' + (item.active ? ' is-active' : ''));
    const head = el('div', undefined, 'hbar-head');
    head.append(el('span', item.label, 'hbar-label'), el('span', item.display, 'hbar-val'));
    const track = el('div', undefined, 'hbar-track');
    const fill = el('div', undefined, 'hbar-fill' + (item.tone ? ' tone-' + item.tone : ''));
    const pct = Math.max(2, Math.min(100, (Number(item.value) / maxVal) * 100));
    fill.style.width = pct + '%';
    track.appendChild(fill);
    row.append(head, track);
    list.appendChild(row);
  });
  container.appendChild(list);
}

/* Interactive Vector SVG Operating Curve synced with Threshold Slider */
function buildOperatingSvgChart(curve, patientProb) {
  const ns = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, attrs = {}) => {
    const node = document.createElementNS(ns, tag);
    for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
    return node;
  };
  const W = 460, H = 186, padL = 38, padR = 14, padT = 14, padB = 28;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const minT = 0.05, maxT = 0.40;
  const xOf = t => padL + ((Math.max(minT, Math.min(maxT, t)) - minT) / (maxT - minT)) * plotW;
  const yOf = v => padT + (1 - Math.max(0, Math.min(1, v))) * plotH;

  const svg = svgEl('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': 'Biểu đồ đường cong chọn ngưỡng hỗ trợ sau xuất viện' });

  // Horizontal grid lines (0%, 25%, 50%, 75%, 100%)
  [0, 0.25, 0.5, 0.75, 1].forEach(yv => {
    const y = yOf(yv);
    svg.appendChild(svgEl('line', { x1: padL, y1: y, x2: W - padR, y2: y, stroke: '#E5E7EB', 'stroke-width': 1 }));
    const lbl = svgEl('text', { x: padL - 6, y: y + 4, 'text-anchor': 'end', fill: '#63636B', 'font-size': 10.5 });
    lbl.textContent = Math.round(yv * 100) + '%';
    svg.appendChild(lbl);
  });

  // X-axis threshold ticks (5% to 40%)
  [0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40].forEach(tv => {
    const x = xOf(tv);
    const lbl = svgEl('text', { x, y: H - 8, 'text-anchor': 'middle', fill: '#63636B', 'font-size': 10.5 });
    lbl.textContent = Math.round(tv * 100) + '%';
    svg.appendChild(lbl);
  });

  // Patient risk vertical marker if within or clamped to chart
  if (Number.isFinite(patientProb)) {
    const px = xOf(patientProb);
    svg.appendChild(svgEl('line', { x1: px, y1: padT, x2: px, y2: padT + plotH, stroke: '#DC2626', 'stroke-width': 1.5, 'stroke-dasharray': '3,3' }));
    const ptxt = svgEl('text', { x: Math.min(W - padR - 4, Math.max(padL + 4, px + 4)), y: padT + 11, fill: '#B91C1C', 'font-size': 10, 'font-weight': 600 });
    ptxt.textContent = 'Hồ sơ này (' + percent(patientProb, 1) + ')';
    svg.appendChild(ptxt);
  }

  // Flagged-rate curve (dashed slate) & Recall curve (solid teal)
  const pathFrom = key => curve.map((pt, i) => `${i === 0 ? 'M' : 'L'}${xOf(pt.threshold).toFixed(1)},${yOf(pt[key]).toFixed(1)}`).join(' ');
  svg.appendChild(svgEl('path', { d: pathFrom('flagged_rate'), fill: 'none', stroke: '#64748B', 'stroke-width': 2, 'stroke-dasharray': '5,4' }));
  svg.appendChild(svgEl('path', { d: pathFrom('recall'), fill: 'none', stroke: '#1B4D44', 'stroke-width': 2.4 }));

  // Active threshold cursor + dots
  const cursorLine = svgEl('line', { x1: xOf(0.15), y1: padT, x2: xOf(0.15), y2: padT + plotH, stroke: '#18181B', 'stroke-width': 1.2 });
  const dotRecall = svgEl('circle', { cx: xOf(0.15), cy: yOf(0.5), r: 4, fill: '#1B4D44', stroke: '#FFFFFF', 'stroke-width': 1.5 });
  const dotFlag = svgEl('circle', { cx: xOf(0.15), cy: yOf(0.3), r: 3.5, fill: '#64748B', stroke: '#FFFFFF', 'stroke-width': 1.5 });
  svg.append(cursorLine, dotFlag, dotRecall);

  const wrap = el('div', undefined, 'svg-chart-wrap');
  wrap.appendChild(svg);
  const legend = el('div', undefined, 'chart-legend');
  [
    ['#1B4D44', 'Tỷ lệ phát hiện kịp ca tái nhập sớm'],
    ['#64748B', 'Tỷ lệ bệnh nhân phải gọi hỗ trợ (nét đứt)'],
    ['#DC2626', 'Vị trí nguy cơ của hồ sơ này']
  ].forEach(([color, text]) => {
    const item = el('span', undefined, 'legend-item');
    const sw = el('span', undefined, 'legend-swatch');
    sw.style.background = color;
    item.append(sw, document.createTextNode(text));
    legend.appendChild(item);
  });
  wrap.appendChild(legend);

  return {
    wrap,
    update(pt) {
      if (!pt) return;
      const cx = xOf(pt.threshold);
      cursorLine.setAttribute('x1', String(cx));
      cursorLine.setAttribute('x2', String(cx));
      dotRecall.setAttribute('cx', String(cx));
      dotRecall.setAttribute('cy', String(yOf(pt.recall)));
      dotFlag.setAttribute('cx', String(cx));
      dotFlag.setAttribute('cy', String(yOf(pt.flagged_rate)));
    }
  };
}

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Không xử lý được yêu cầu.');
  return result;
}

function field(container, name, options = {}) {
  const form = container.closest('form');
  const id = form.id + '-' + name;
  const wrapper = el('div', undefined, 'field');
  const label = el('label', names[name] || name);
  label.htmlFor = id;
  let input;
  if (options.options) {
    input = document.createElement('select');
    options.options.forEach(([value, text]) => {
      const option = el('option', text);
      option.value = value;
      input.appendChild(option);
    });
  } else {
    input = document.createElement('input');
    input.type = options.type || 'text';
    if (input.type === 'number') { input.min = '0'; input.step = '1'; }
  }
  input.name = name;
  input.id = id;
  input.required = options.required !== false;
  if (options.min !== undefined) input.min = String(options.min);
  if (options.max !== undefined) input.max = String(options.max);
  if (options.placeholder) input.placeholder = options.placeholder;
  wrapper.append(label, input);
  if (options.help) wrapper.appendChild(el('small', options.help));
  container.appendChild(wrapper);
}

function mappingOptions(name) {
  return Object.entries(metadata.mapping[name])
    .filter(([code]) => name !== 'discharge_disposition_id' || !['11', '19', '20', '21', '13', '14'].includes(code))
    .sort((a, b) => Number(a[0]) - Number(b[0]))
    .map(([code, text]) => [code, viMappings[name]?.[code] || text]);
}

function admissionFields(container) {
  field(container, 'age', {
    options: Array.from({ length: 10 }, (_, i) => ['[' + (i * 10) + '-' + ((i + 1) * 10) + ')', 'Từ ' + (i * 10) + ' đến ' + ((i + 1) * 10 - 1) + ' tuổi'])
  });
  field(container, 'gender', { options: [['Female', 'Nữ'], ['Male', 'Nam'], ['Unknown/Invalid', 'Chưa xác định']] });
  field(container, 'race', {
    options: [['Caucasian', 'Caucasian (Da trắng)'], ['AfricanAmerican', 'AfricanAmerican (Gốc Phi)'], ['Hispanic', 'Hispanic (Gốc Mỹ Latinh)'], ['Asian', 'Asian (Châu Á)'], ['Other', 'Nhóm khác'], ['?', 'Không ghi nhận trong hồ sơ']]
  });
  field(container, 'admission_type_id', { options: mappingOptions('admission_type_id') });
  field(container, 'admission_source_id', { options: mappingOptions('admission_source_id') });
  ['number_outpatient', 'number_emergency', 'number_inpatient'].forEach(name => field(container, name, { type: 'number' }));
}

function drugField(container, name) {
  field(container, name, { options: [['No', 'Không dùng'], ['Steady', 'Dùng liều cố định'], ['Up', 'Vừa tăng liều'], ['Down', 'Vừa giảm liều']] });
}

function populate(form, task, index) {
  const record = metadata.examples[task][index % metadata.examples[task].length];
  for (const [name, value] of Object.entries(record)) {
    const input = form.elements.namedItem(name);
    if (input) input.value = value;
  }
  form.dataset.sampleIndex = String(index);
}

function formRecord(form) {
  return Object.fromEntries([...new FormData(form).entries()].filter(([name]) => !name.startsWith('_')));
}

function startResult(target) { target.replaceChildren(el('div', 'Đang tính toán kết quả…', 'busy')); }
function errorResult(target, error) {
  target.replaceChildren(
    el('h2', 'Chưa thể tính kết quả cho dữ liệu này'),
    el('div', error.message, 'error')
  );
}

function scrollResultIntoView(target) {
  if (!window.matchMedia('(max-width: 960px)').matches) return;
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  requestAnimationFrame(() => target.scrollIntoView({ behavior: reduced ? 'auto' : 'smooth', block: 'start' }));
}

async function submit(form, target, action) {
  if (!metadata) { errorResult(target, new Error('Mô hình chưa sẵn sàng. Kiểm tra cửa sổ chạy ứng dụng.')); return; }
  const button = form.querySelector('button[type=submit]');
  const label = button.textContent;
  button.disabled = true;
  button.textContent = 'Đang tính…';
  startResult(target);
  try {
    await action();
    scrollResultIntoView(target);
  } catch (error) {
    errorResult(target, error);
    scrollResultIntoView(target);
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}

function download(content, name) {
  const url = URL.createObjectURL(new Blob(['\ufeff', content], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function downloadButton(target, result, name, text = 'Tải bảng kết quả này về máy (.csv)') {
  const button = el('button', text, 'download');
  button.type = 'button';
  button.addEventListener('click', () => download(result.csv, name));
  target.appendChild(button);
}

function technicalDetailsDrawer(target, result, extraBuilder) {
  const details = document.createElement('details');
  details.appendChild(el('summary', 'Xem thông số kỹ thuật dành cho người nghiên cứu'));
  const mName = result.model.model;
  details.appendChild(el('p', 'Thuật toán đang chạy: ' + (modelFriendlyNames[mName] || mName) + ' (mã nội bộ: ' + mName + ').', 'helper'));
  const note = result.model.evaluation_note || (result.model.extension_id
    ? 'Mô hình này được huấn luyện và kiểm định chéo 5 phần theo bệnh nhân trên tập phát triển (development), không can thiệp vào tập kiểm thử độc lập ban đầu.'
    : 'Mô hình được chọn từ quy trình thực nghiệm gốc và đã đối chiếu trên tập kiểm thử độc lập.');
  details.appendChild(el('p', note, 'helper'));
  if (extraBuilder) extraBuilder(details);
  target.appendChild(details);
}

function renderTable(target, rows, columns, highlightPredicate = null) {
  const wrap = el('div', undefined, 'table-wrap');
  const table = document.createElement('table');
  const head = table.createTHead().insertRow();
  columns.forEach(([, label]) => head.appendChild(el('th', label)));
  const body = table.createTBody();
  rows.forEach((row, idx) => {
    const tr = body.insertRow();
    if (highlightPredicate && highlightPredicate(row, idx)) tr.className = 'row-highlight';
    columns.forEach(([key, , formatter]) => {
      const value = row[key];
      tr.insertCell().textContent = formatter
        ? formatter(value, row)
        : (value === null || value === undefined || value === '' ? '—' : typeof value === 'number' ? format(value, 3) : String(value));
    });
  });
  wrap.appendChild(table);
  target.appendChild(wrap);
}

function renderLos(target, result) {
  const p = result.predictions[0];
  const value = Number(p.predicted_days);
  target.replaceChildren(el('div', 'Thời gian nằm viện dự kiến', 'result-kicker'));

  const fig = el('div', undefined, 'primary-figure');
  fig.append(el('span', 'Khoảng ' + formatFixed(value, 1), 'figure-num'), el('span', 'ngày', 'figure-unit'));
  target.appendChild(fig);

  if (result.model.model === 'dummy') {
    const note = el('div', undefined, 'plain-note');
    note.appendChild(el('p', 'Bạn đang chọn mức trung bình cố định để tham khảo: phương pháp này luôn trả về 4,0 ngày cho mọi bệnh nhân. Hãy đổi sang "Mô hình tính theo từng hồ sơ" ở khung bên cạnh để tính theo thông tin cụ thể của người bệnh.'));
    target.appendChild(note);
  } else {
    target.appendChild(el('p', 'Đây là mức ước tính ban đầu ngay tại thời điểm làm thủ tục nhập viện, trước khi có kết quả xét nghiệm hay chẩn đoán chuyên sâu.', 'lead-summary'));
  }

  if (p.interval_low_80 !== undefined && p.interval_high_80 !== undefined) {
    const block = el('div', undefined, 'result-block');
    const summary = el('div', undefined, 'range-summary');
    summary.append(
      el('h3', 'Khoảng thời gian thực tế thường gặp'),
      el('span', 'Từ ' + formatFixed(p.interval_low_80, 1) + ' đến ' + formatFixed(p.interval_high_80, 1) + ' ngày', 'range-value')
    );
    block.appendChild(summary);

    const bar = el('div', undefined, 'range-bar');
    const pctPos = v => Math.max(0, Math.min(100, ((Number(v) - 1) / 13) * 100));
    const band = el('div', undefined, 'range-band');
    const left = pctPos(p.interval_low_80);
    const right = pctPos(p.interval_high_80);
    band.style.left = left + '%';
    band.style.width = Math.max(2, right - left) + '%';
    const dot = el('div', undefined, 'range-dot');
    dot.style.left = pctPos(value) + '%';
    dot.title = 'Mức dự kiến trọng tâm: ' + formatFixed(value, 1) + ' ngày';
    bar.append(band, dot);
    block.appendChild(bar);

    const ticks = el('div', undefined, 'range-ticks');
    ticks.append(el('span', '1 ngày'), el('span', '7 ngày'), el('span', '14 ngày (tối đa)'));
    block.appendChild(ticks);

    const covPct = p.interval_coverage_oof !== undefined ? Math.round(Number(p.interval_coverage_oof) * 100) : 80;
    block.appendChild(el('p', `Trong dữ liệu lịch sử, khoảng ${covPct}% bệnh nhân có thông tin tiếp nhận tương tự đã xuất viện trong khung từ ${formatFixed(p.interval_low_80, 1)} đến ${formatFixed(p.interval_high_80, 1)} ngày (chấm tròn đậm là mức trọng tâm ${formatFixed(value, 1)} ngày). Nếu phát sinh biến chứng nội viện, thời gian thực tế có thể kéo dài hơn dự kiến.`, 'block-desc'));
    target.appendChild(block);
  }

  // Contextual Cohort LOS Distribution Chart highlighting where this patient sits
  const dist = metadata?.reference_stats?.los_distribution;
  if (dist?.length) {
    const cblock = el('div', undefined, 'result-block');
    cblock.appendChild(el('h3', 'Đặt hồ sơ này vào bức tranh 81.613 ca nhập viện thực tế'));
    const bandKey = value <= 3.5 ? '1-3' : value <= 7.0 ? '4-7' : '8-14';
    const groupTitles = {
      '1-3': 'Nằm viện ngắn (1–3 ngày)',
      '4-7': 'Nằm viện trung bình (4–7 ngày)',
      '8-14': 'Nằm viện kéo dài (8–14 ngày)'
    };
    renderHorizontalBars(cblock, dist.map(d => ({
      label: (groupTitles[d.group] || d.group) + (d.group === bandKey ? ' ← Mức dự kiến của hồ sơ này' : ''),
      value: d.share,
      display: `${percent(d.share, 1)} (${format(d.n, 0)} ca)`,
      active: d.group === bandKey
    })), 0.55);
    target.appendChild(cblock);
  }

  downloadButton(target, result, 'du-bao-ngay-nam-vien.csv');
  technicalDetailsDrawer(target, result, details => {
    details.appendChild(el('p', 'Giới hạn đầu vào chống rò rỉ: chỉ sử dụng đúng 8 biến có lúc nhập viện; đầu ra được chặn trong miền 1–14 ngày của bộ dữ liệu UCI. Khoảng dao động 80% được tính bằng phương pháp Mondrian Conformal chia theo 3 tầng mức độ dự báo trên 5-fold OOF.', 'helper'));
  });
}

function friendlyRiskTier(tier) {
  if (!tier) return ['Chưa phân tầng', 'status-tag tag-neutral'];
  if (tier.startsWith('Top 5%')) return ['Nguy cơ rất cao — Thuộc nhóm 5% hồ sơ cần ưu tiên nhất', 'status-tag tag-high'];
  if (tier.startsWith('Top 10%')) return ['Nguy cơ cao — Thuộc nhóm 10% hồ sơ cần chú ý sát', 'status-tag tag-medium'];
  if (tier.startsWith('Top 20%')) return ['Nguy cơ cao hơn trung bình — Thuộc nhóm 20% đầu', 'status-tag tag-medium'];
  return ['Nguy cơ thấp đến trung bình (nhóm 80% thông thường)', 'status-tag tag-calm'];
}

function nearestOperatingPoint(curve, threshold) {
  if (!curve || !curve.length) return null;
  let best = curve[0];
  let bestDiff = Math.abs(curve[0].threshold - threshold);
  for (const pt of curve) {
    const d = Math.abs(pt.threshold - threshold);
    if (d < bestDiff) { best = pt; bestDiff = d; }
  }
  return best;
}

function renderReadmission(target, result) {
  const p = result.predictions[0];
  const calMeta = metadata?.calibration?.readmission || null;
  target.replaceChildren();

  if (p.calibrated_prob_lt30 !== undefined) {
    const prob = Number(p.calibrated_prob_lt30);
    const [tierText, tierClass] = friendlyRiskTier(p.risk_tier);
    target.appendChild(el('div', tierText, tierClass));
    target.appendChild(el('div', 'Khả năng phải nhập viện lại trong vòng 30 ngày sau xuất viện', 'result-kicker'));

    const fig = el('div', undefined, 'primary-figure');
    fig.append(el('span', percent(prob, 1), 'figure-num'));
    target.appendChild(fig);

    const per100 = Math.max(1, Math.round(prob * 100));
    const cmpText = prob >= 0.13
      ? 'cao hơn mức trung bình chung của bệnh viện (11,5%)'
      : prob <= 0.095
        ? 'thấp hơn mức trung bình chung của bệnh viện (11,5%)'
        : 'xấp xỉ mức trung bình chung của bệnh viện (11,5%)';
    target.appendChild(el('p', `Hiểu một cách đơn giản: cứ 100 bệnh nhân có hồ sơ điều trị và xuất viện giống như trường hợp này thì trong thực tế có khoảng ${per100} người phải nhập viện trở lại trong vòng 30 ngày — ${cmpText}.`, 'lead-summary'));

    // Comparison Bar Chart against Real Hospital Cohort Benchmarks
    const subgroups = metadata?.reference_stats?.subgroups || [];
    const priorSub = subgroups.filter(s => s.subgroup_feature === 'prior_inpatient');
    if (priorSub.length) {
      const cmpBlock = el('div', undefined, 'result-block');
      cmpBlock.appendChild(el('h3', 'So sánh hồ sơ này với các nhóm bệnh nhân thực tế tại bệnh viện'));
      const priorLabels = {
        '0': 'Bệnh nhân chưa nằm viện năm trước (52.993 ca)',
        '1': 'Bệnh nhân từng nằm viện 1 lần năm trước (15.251 ca)',
        '2+': 'Bệnh nhân từng nằm viện từ 2 lần trở lên (11.411 ca)'
      };
      const chartItems = [
        { label: 'Hồ sơ đang đánh giá', value: prob, display: percent(prob, 1), active: true },
        { label: 'Mức trung bình toàn bệnh viện (79.655 ca)', value: 0.1152, display: '11,5%', active: false },
        ...priorSub.map(s => ({
          label: priorLabels[s.subgroup] || `Tiền sử nội trú: ${s.subgroup}`,
          value: s.early_prevalence,
          display: percent(s.early_prevalence, 1),
          active: false
        }))
      ];
      renderHorizontalBars(cmpBlock, chartItems, Math.max(0.28, prob * 1.1));
      target.appendChild(cmpBlock);
    }

    if (calMeta?.operating_curve?.length) {
      const tblock = el('div', undefined, 'result-block');
      tblock.appendChild(el('h3', 'Biểu đồ & thanh trượt chọn ngưỡng hỗ trợ sau xuất viện'));
      tblock.appendChild(el('p', 'Kéo thanh trượt để chọn mức nguy cơ mà bệnh viện muốn chủ động gọi điện / hẹn tái khám sớm. Biểu đồ bên dưới cho thấy sự đánh đổi trực tiếp giữa tỷ lệ phát hiện kịp ca bệnh và khối lượng bệnh nhân phải chăm sóc:', 'block-desc'));

      const shead = el('div', undefined, 'slider-header');
      const slabel = el('strong', 'Chọn hỗ trợ sớm khi nguy cơ từ 15% trở lên');
      const sbadge = el('span', '', 'status-tag');
      sbadge.style.marginBottom = '0';
      shead.append(slabel, sbadge);

      const slider = document.createElement('input');
      slider.type = 'range';
      slider.min = '5';
      slider.max = '40';
      slider.step = '1';
      slider.value = '15';
      slider.className = 'threshold-slider';
      slider.setAttribute('aria-label', 'Chọn mức ngưỡng nguy cơ để ưu tiên chăm sóc sau xuất viện');

      const svgChart = buildOperatingSvgChart(calMeta.operating_curve, prob);
      const rowsBox = el('div', undefined, 'metric-rows');

      const updateSlider = () => {
        const th = Number(slider.value) / 100;
        slabel.textContent = `Chọn hỗ trợ sớm khi nguy cơ từ ${slider.value}% trở lên`;
        const flagged = prob >= th;
        sbadge.textContent = flagged ? 'Hồ sơ này: Nên hỗ trợ sớm' : 'Hồ sơ này: Theo dõi thường quy';
        sbadge.className = 'status-tag ' + (flagged ? 'tag-high' : 'tag-calm');

        const pt = nearestOperatingPoint(calMeta.operating_curve, th);
        svgChart.update(pt);
        rowsBox.replaceChildren();
        if (pt) {
          [
            ['Số ca tái nhập sớm được phát hiện kịp thời', `${percent(pt.recall, 1)} tổng số ca tái nhập sớm`],
            ['Tỷ lệ thực sự tái nhập viện trong nhóm được gọi hỗ trợ', percent(pt.precision, 1)],
            ['Khối lượng hồ sơ xuất viện cần đưa vào diện hỗ trợ', `${percent(pt.flagged_rate, 1)} tổng số bệnh nhân`],
            ['Hiệu quả sàng lọc so với chọn ngẫu nhiên', `Cao gấp ${formatFixed(pt.lift, 2)} lần`]
          ].forEach(([lbl, val]) => {
            const line = el('div', undefined, 'metric-line');
            line.append(el('span', lbl), el('strong', val));
            rowsBox.appendChild(line);
          });
        }
      };
      slider.addEventListener('input', updateSlider);
      updateSlider();
      tblock.append(shead, slider, svgChart.wrap, rowsBox);
      target.appendChild(tblock);
    }
  } else {
    const labels = { '<30': 'Có nguy cơ tái nhập viện dưới 30 ngày', '>30': 'Có khả năng tái nhập viện sau 30 ngày', NO: 'Chưa ghi nhận nguy cơ tái nhập viện cao' };
    target.appendChild(el('h2', labels[p.predicted_readmission] || p.predicted_readmission));
  }

  if (result.local_explanation?.factors?.length) {
    const fblock = el('div', undefined, 'result-block');
    fblock.appendChild(el('h3', 'Những thông tin trong hồ sơ tác động mạnh nhất tới kết quả trên'));
    fblock.appendChild(el('p', 'So sánh hồ sơ này với một bệnh án trung bình của bệnh viện để xem yếu tố nào đang làm tăng hoặc làm giảm ước tính nguy cơ tái nhập viện sớm:', 'block-desc'));

    const maxAbs = Math.max(...result.local_explanation.factors.map(f => Math.abs(f.impact)), 1e-4);
    const isProb = result.local_explanation.unit === 'prob_delta';
    result.local_explanation.factors.forEach(f => {
      const item = el('div', undefined, 'factor-item');
      const top = el('div', undefined, 'factor-top');
      const left = el('span', undefined, 'factor-name');
      left.append(document.createTextNode(f.label + ': '), el('span', humanFeatureValue(f.feature, f.value), 'factor-value'));

      const up = f.direction === 'increase';
      const deltaPct = formatFixed(Math.abs(f.impact) * 100, 1);
      const effectText = isProb
        ? (up ? `Tăng thêm +${deltaPct}%` : `Giảm bớt −${deltaPct}%`)
        : (up ? `Tăng (+${format(f.impact, 3)})` : `Giảm (${format(f.impact, 3)})`);
      top.append(left, el('span', effectText, 'factor-effect ' + (up ? 'up' : 'down')));

      const track = el('div', undefined, 'factor-track');
      const bar = el('div', undefined, 'factor-bar ' + (up ? 'up' : 'down'));
      bar.style.width = Math.max(5, Math.min(100, (Math.abs(f.impact) / maxAbs) * 100)) + '%';
      track.appendChild(bar);
      item.append(top, track);
      fblock.appendChild(item);
    });
    target.appendChild(fblock);
  }

  downloadButton(target, result, 'du-bao-tai-nhap-vien.csv');

  technicalDetailsDrawer(target, result, details => {
    const classLabels = {
      '<30': 'Nhóm tái nhập viện dưới 30 ngày (<30)',
      '>30': 'Nhóm tái nhập viện sau 30 ngày (>30)',
      NO: 'Nhóm chưa ghi nhận tái nhập viện trong dữ liệu (NO)'
    };
    details.appendChild(el('p', 'Lưu ý kỹ thuật về hai loại điểm số: Mô hình gốc được huấn luyện với trọng số cân bằng lớp để không bỏ sót nhóm <30 vốn chiếm tỷ lệ nhỏ (11,5%), nên điểm thô nội bộ của lớp <30 sẽ cao hơn xác suất thực tế. Hệ thống đã hiệu chỉnh lại điểm thô đó bằng hồi quy Platt trên 5-fold OOF để cho ra con số phần trăm sát thực tế ở phía trên.', 'helper'));
    if (calMeta?.platt) {
      details.appendChild(el('p', `Sai số hiệu chỉnh ECE giảm từ ${format(calMeta.platt.oof_ece_before, 4)} xuống ${format(calMeta.platt.oof_ece_after, 4)} (Brier score: ${format(calMeta.platt.oof_brier_after, 4)}).`, 'helper'));
    }
    [['<30', 'score_lt30'], ['>30', 'score_gt30'], ['NO', 'score_no']].forEach(([label, key]) => {
      const row = el('div', undefined, 'score-row' + (label === p.predicted_readmission ? ' winner' : ''));
      const heading = el('div', undefined, 'score-label');
      heading.append(el('span', classLabels[label]), el('strong', percent(p[key], 1)));
      const track = el('div', undefined, 'score-track');
      const bar = el('div', undefined, 'score-fill');
      bar.style.width = (100 * p[key]) + '%';
      track.appendChild(bar);
      row.append(heading, track);
      details.appendChild(row);
    });
  });
}

function renderCluster(target, result) {
  const profile = result.profile;
  const info = clusterProfilesInfo[result.cluster] || {
    title: `Nhóm ${result.cluster + 1}`,
    summary: 'Nhóm các bệnh án có thông tin hành chính và tiền sử khám chữa bệnh gần nhau.'
  };
  const similarityPct = Math.max(0, Math.min(100, (1 - Number(result.distance)) * 100));

  target.replaceChildren(
    el('div', 'Kết quả đối chiếu hoàn cảnh nhập viện', 'result-kicker'),
    el('h2', info.title)
  );
  target.appendChild(el('p', info.summary, 'lead-summary'));
  target.appendChild(el('div', `Mức độ giống với bệnh án điển hình của nhóm: ${formatFixed(similarityPct, 1)}%`, 'status-tag tag-calm'));

  // Visual similarity bar chart across all 3 hospital groups
  const cmpBlock = el('div', undefined, 'result-block');
  cmpBlock.appendChild(el('h3', 'Biểu đồ mức độ tương đồng với cả 3 nhóm bệnh nhân'));
  renderHorizontalBars(cmpBlock, result.distances.map((dist, idx) => {
    const sim = Math.max(0, (1 - Number(dist)) * 100);
    return {
      label: (clusterProfilesInfo[idx]?.shortName || `Nhóm ${idx + 1}`) + (idx === result.cluster ? ' ← Gần nhất' : ''),
      value: sim,
      display: `${formatFixed(sim, 1)}% (khoảng cách ${formatFixed(dist, 3)})`,
      active: idx === result.cluster
    };
  }), 100);
  target.appendChild(cmpBlock);

  const refBlock = el('div', undefined, 'result-block');
  refBlock.appendChild(el('h3', 'Tình hình tái nhập viện của những bệnh nhân từng thuộc nhóm này'));
  const totalCases = Number(profile.eligible_readmission_encounters || 0);
  const earlyCases = Number(profile.early_events || 0);
  const rateText = percent(profile.early_rate, 1);

  const note = el('div', undefined, 'plain-note');
  if (totalCases > 0) {
    note.appendChild(el('p', `Trong dữ liệu lịch sử của bệnh viện, có ${format(totalCases, 0)} ca xuất viện thuộc nhóm hoàn cảnh này; trong đó ${format(earlyCases, 0)} ca (chiếm ${rateText}) đã phải nhập viện trở lại trong vòng 30 ngày — xấp xỉ mặt bằng chung của toàn bệnh viện (11,5%).`));
  } else {
    note.appendChild(el('p', `Tỷ lệ tái nhập viện trong 30 ngày ghi nhận ở nhóm này trong dữ liệu lịch sử là ${rateText}.`));
  }
  note.appendChild(el('p', 'Cách hiểu đúng con số này: Việc xếp nhóm chỉ nhìn vào 8 thông tin ban đầu lúc mới vào viện để gom các ca có hoàn cảnh tiếp nhận giống nhau (ví dụ: cùng vào cấp cứu hoặc cùng nhập viện theo lịch hẹn). Tỷ lệ trên là thống kê chung của cả nhóm trong quá khứ, không phải dự báo nguy cơ riêng cho bệnh nhân bạn vừa nhập. Muốn đánh giá nguy cơ cụ thể khi ra viện, hãy dùng mục "Nguy cơ tái nhập viện".'));
  refBlock.appendChild(note);
  target.appendChild(refBlock);

  const details = document.createElement('details');
  details.appendChild(el('summary', 'Xem hồ sơ bệnh nhân điển hình (tâm nhóm) của nhóm này'));
  renderTable(
    details,
    Object.entries(result.representative).map(([key, value]) => ({
      feature: names[key] || key,
      value: humanFeatureValue(key, value)
    })),
    [['feature', 'Thông tin lúc nhập viện'], ['value', 'Giá trị điển hình của nhóm']]
  );
  target.appendChild(details);
}

function renderRules(target, result) {
  target.replaceChildren(el('div', 'Kết quả đối chiếu bệnh lý đi kèm trong dữ liệu lịch sử', 'result-kicker'));

  if (!result.mapping.length) {
    target.appendChild(el('h2', 'Bạn chưa nhập mã chẩn đoán nào'));
    target.appendChild(el('p', 'Hãy nhập ít nhất một mã bệnh ICD-9 (ví dụ: 411) ở khung bên cạnh rồi bấm tra cứu.', 'lead-summary'));
    return;
  }

  target.appendChild(el('h2', result.rules.length
    ? `Tìm thấy ${result.rules.length} mối liên hệ bệnh lý thường đi kèm chặt chẽ`
    : 'Chưa ghi nhận bệnh lý nào đi kèm vượt ngưỡng phổ biến cao'));

  renderTable(
    target,
    result.mapping.map(row => ({
      code: describeIcdCode(row.code),
      group: groupNames[row.group] || row.group
    })),
    [['code', 'Mã chẩn đoán đã nhập'], ['group', 'Thuộc chuyên khoa / nhóm bệnh']]
  );

  result.rules.forEach(rule => {
    const leftText = rule.antecedent.split('|').map(c => result.level === 'icd3' ? describeIcdCode(c) : (groupNames[c] || c)).join(' + ');
    const rightText = rule.consequent.split('|').map(c => result.level === 'icd3' ? describeIcdCode(c) : (groupNames[c] || c)).join(' + ');

    const box = el('div', undefined, 'rule-item');
    box.appendChild(el('div', `Khi có ${rule.antecedent} → thường ghi nhận kèm ${rule.consequent}`, 'rule-title'));
    box.appendChild(el('p', `Trong các bệnh án có ghi nhận ${leftText}, có tới ${percent(rule.confidence, 1)} trường hợp cũng đồng thời ghi nhận ${rightText} ngay trong cùng đợt nằm viện (cao gấp ${formatFixed(rule.lift, 2)} lần so với tỷ lệ bắt gặp ngẫu nhiên).`, 'block-desc'));

    const rows = el('div', undefined, 'metric-rows');
    [
      ['Tỷ lệ đi kèm khi đã có bệnh vế trái (Confidence)', percent(rule.confidence, 1)],
      ['Mức độ gắn kết cao hơn ngẫu nhiên (Lift)', `Gấp ${formatFixed(rule.lift, 2)} lần`],
      ['Số bệnh án kiểm định thực tế có cặp bệnh này', `${format(rule.support_count, 0)} ca (${percent(rule.support, 2)} toàn viện)`]
    ].forEach(([lbl, val]) => {
      const line = el('div', undefined, 'metric-line');
      line.append(el('span', lbl), el('strong', val));
      rows.appendChild(line);
    });
    box.appendChild(rows);

    if (rule.already_recorded) {
      box.appendChild(el('div', 'Cả hai mã bệnh này đều đã có mặt trong danh sách bạn vừa nhập.', 'status-tag tag-calm'));
    }
    target.appendChild(box);
  });

  if (!result.rules.length) {
    const note = el('div', undefined, 'plain-note');
    note.appendChild(el('p', result.total_frozen_rules === 0
      ? 'Khi gộp rộng thành các nhóm chuyên khoa lớn (như toàn bộ bệnh tuần hoàn hay hô hấp), không có cặp nhóm bệnh nào vừa phổ biến lại vừa đi kèm trên 60% số ca. Hãy chuyển mục "Mức độ tra cứu" sang "Theo mã bệnh ICD-9 cụ thể (3 chữ số đầu)" và thử với mã 411 để xem quy luật chi tiết hơn, hoặc xem bảng 8 cặp nhóm bệnh phổ biến nhất ở ngay phía dưới.'
      : 'Hệ thống chỉ hiển thị những cặp chẩn đoán thật sự chặt chẽ (xuất hiện ở ít nhất 2% toàn bệnh viện và đi kèm trên 60% số ca). Các mã bạn vừa nhập không nằm trong danh sách các cặp phổ biến cao đó. Bạn có thể thử với mã 411 để xem ví dụ điển hình, hoặc đối chiếu bảng thống kê cặp bệnh phổ biến ở ngay bên dưới.'));
    target.appendChild(note);
  }

  target.appendChild(el('p', 'Lưu ý y khoa: Kết quả trên phản ánh hai mã bệnh thường được bác sĩ ghi nhận cùng nhau trong một đợt điều trị nội trú, không phải kết luận bệnh này gây ra bệnh kia và không dùng để tự chẩn đoán thêm bệnh.', 'helper'));
}

/* Populate Contextual Reference Charts & Tables Below Each Tab + Overview Tab */
function renderContextualEvidence() {
  const ref = metadata?.reference_stats;
  if (!ref) return;

  // 1. LOS Tab Context: Model MAE improvement chart + table + Mondrian elevated coverage chart & table
  const losCtx = document.getElementById('los-context');
  if (losCtx && ref.los_models?.length) {
    losCtx.replaceChildren();
    const grid = el('div', undefined, 'context-grid-2');

    const s1 = el('div', undefined, 'sheet');
    s1.appendChild(el('h2', `So sánh ${ref.los_models.length} phương pháp dự báo số ngày nằm viện`));
    const dummyRow = ref.los_models.find(m => m.model.startsWith('dummy'));
    const baseMae = dummyRow ? Number(dummyRow.mae_mean) : 2.261;
    s1.appendChild(el('p', `Đo trên 81.613 lượt nhập viện chỉ với 8 thông tin lúc tiếp nhận. Thanh biểu đồ thể hiện mức giảm sai số trung bình so với cách đoán cố định 4 ngày (${formatFixed(baseMae, 4)} ngày):`, 'block-desc'));
    renderHorizontalBars(s1, ref.los_models.map((m, idx) => {
      const gain = Math.max(0, baseMae - Number(m.mae_mean));
      return {
        label: modelFriendlyNames[m.model] || m.model,
        value: gain,
        display: gain > 0.0001
          ? `MAE ${formatFixed(m.mae_mean, 4)} ngày (giảm ${formatFixed(gain, 4)} ngày)`
          : `MAE ${formatFixed(m.mae_mean, 4)} ngày (mốc cơ sở)`,
        active: idx === 0
      };
    }), 0.065);
    renderTable(s1, ref.los_models, [
      ['model', 'Phương pháp dự báo', v => modelFriendlyNames[v] || v],
      ['mae_mean', 'Sai số trung bình MAE (ngày)', v => formatFixed(v, 4)],
      ['rmse_mean', 'Sai số bình phương RMSE (ngày)', v => formatFixed(v, 4)]
    ], (_, idx) => idx === 0);
    grid.appendChild(s1);

    if (ref.mondrian_elevated?.length) {
      const s2 = el('div', undefined, 'sheet');
      s2.appendChild(el('h2', 'Hiệu quả chia tầng khoảng dự báo trên nhóm bệnh nhân nặng'));
      s2.appendChild(el('p', 'Với những ca được dự kiến nằm viện dài (trên 4,1 ngày), cách dùng chung một biên độ toàn viện trước đây bỏ sót khá nhiều ca nằm lâu (chỉ bao phủ đúng 63–67%). Khi tách ngưỡng riêng theo mức độ nặng (Mondrian Conformal), tỷ lệ bao phủ đúng đã tăng lên sát mục tiêu 80%:', 'block-desc'));
      const mondrianBars = ref.mondrian_elevated
        .filter(r => r.model !== 'tabicl_full_e8')
        .map(r => ({
          label: `${modelFriendlyNames[r.model] || r.model} — ${String(r.method).startsWith('mondrian') ? 'Chia tầng Mondrian' : 'Ngưỡng chung cũ'}`,
          value: r.empirical_coverage,
          display: percent(r.empirical_coverage, 1),
          active: String(r.method).startsWith('mondrian'),
          tone: String(r.method).startsWith('mondrian') ? 'teal' : 'amber'
        }));
      if (mondrianBars.length) renderHorizontalBars(s2, mondrianBars, 1.0);
      renderTable(s2, ref.mondrian_elevated, [
        ['model', 'Mô hình', v => modelFriendlyNames[v] || v],
        ['method', 'Cách ước tính khoảng 80%', v => v.startsWith('mondrian') ? 'Chia riêng theo mức độ dự báo (Mondrian)' : 'Dùng chung một ngưỡng toàn viện'],
        ['n', 'Số ca nặng', v => format(v, 0)],
        ['empirical_coverage', 'Tỷ lệ bao phủ đúng thực tế', v => percent(v, 1)],
        ['mean_width_days', 'Độ rộng khoảng (ngày)', v => formatFixed(v, 2) + ' ngày']
      ], r => String(r.method).startsWith('mondrian'));
      grid.appendChild(s2);
    }
    losCtx.appendChild(grid);
  }

  // 2. Readmission Tab Context: Global Top-10 SHAP chart + Age/Gender subgroup table
  const readmCtx = document.getElementById('readmission-context');
  if (readmCtx && (ref.shap_top10?.length || ref.subgroups?.length)) {
    readmCtx.replaceChildren();
    const grid = el('div', undefined, 'context-grid-2');

    if (ref.shap_top10?.length) {
      const s1 = el('div', undefined, 'sheet');
      s1.appendChild(el('h2', '10 yếu tố quyết định mạnh nhất tới nguy cơ tái nhập viện sớm'));
      s1.appendChild(el('p', 'Tổng hợp mức độ đóng góp trung bình (TreeSHAP) trên toàn bộ tập kiểm định — tiền sử từng nằm viện năm trước và nơi chuyển về sau xuất viện có sức nặng vượt trội:', 'block-desc'));
      renderHorizontalBars(s1, ref.shap_top10.map((r, idx) => ({
        label: shapFeatureNames[r.feature] || r.feature,
        value: r.mean_abs_shap_early30,
        display: formatFixed(r.mean_abs_shap_early30, 3),
        active: idx < 2
      })));
      grid.appendChild(s1);
    }

    if (ref.subgroups?.length) {
      const s2 = el('div', undefined, 'sheet');
      s2.appendChild(el('h2', 'Tỷ lệ tái nhập viện thực tế theo độ tuổi & tiền sử nội trú'));
      s2.appendChild(el('p', 'Thống kê trên 79.655 lượt xuất viện đủ điều kiện — cho thấy nguy cơ tăng rất nhanh khi người bệnh đã từng nằm viện nhiều lần trong 12 tháng trước:', 'block-desc'));
      const ageAndPrior = ref.subgroups.filter(r => ['age_band', 'prior_inpatient', 'gender'].includes(r.subgroup_feature));
      const axisName = { age_band: 'Nhóm tuổi', prior_inpatient: 'Số lần nằm viện năm trước', gender: 'Giới tính' };
      const valName = r => {
        if (r.subgroup_feature === 'age_band') return r.subgroup + ' tuổi';
        if (r.subgroup_feature === 'prior_inpatient') return r.subgroup === '0' ? 'Chưa lần nào (0)' : r.subgroup === '1' ? '1 lần' : 'Từ 2 lần trở lên';
        return { Female: 'Nữ', Male: 'Nam' }[r.subgroup] || r.subgroup;
      };
      renderTable(s2, ageAndPrior, [
        ['subgroup_feature', 'Tiêu chí phân nhóm', v => axisName[v] || v],
        ['subgroup', 'Nhóm bệnh nhân', (_, r) => valName(r)],
        ['encounters', 'Số lượt xuất viện', v => format(v, 0)],
        ['early_prevalence', 'Tỷ lệ tái nhập <30 ngày', v => percent(v, 1)],
        ['calibrated_ece', 'Sai số hiệu chỉnh xác suất', v => percent(v, 2)]
      ], r => r.subgroup === '2+');
      grid.appendChild(s2);
    }
    readmCtx.appendChild(grid);
  }

  // 3. Cluster Tab Context: Complete 3-cluster hospital comparison table & chart
  const clusterCtx = document.getElementById('cluster-context');
  if (clusterCtx && ref.cluster_profiles?.length) {
    clusterCtx.replaceChildren();
    const sheet = el('div', undefined, 'sheet');
    sheet.appendChild(el('h2', 'Bảng hồ sơ tổng hợp 3 nhóm bệnh nhân tại bệnh viện (81.613 lượt nhập viện)'));
    sheet.appendChild(el('p', 'Ba nhóm dưới đây được tách tự động từ thông tin lúc mới vào viện. Dù hoàn cảnh tiếp nhận rất khác nhau (cấp cứu so với nhập viện theo lịch hẹn), tỷ lệ tái nhập viện trong 30 ngày giữa 3 nhóm chỉ chênh lệch nhẹ từ 10,8% đến 12,2%:', 'block-desc'));
    renderTable(sheet, ref.cluster_profiles, [
      ['cluster', 'Nhóm bệnh án', v => clusterProfilesInfo[v]?.shortName || `Nhóm ${Number(v) + 1}`],
      ['encounters', 'Số lượt nhập viện', v => format(v, 0)],
      ['patients', 'Số bệnh nhân', v => format(v, 0)],
      ['admission_type_id_mode', 'Hình thức vào viện chủ yếu', v => viMappings.admission_type_id[String(v)] || v],
      ['admission_source_id_mode', 'Nguồn tiếp nhận chủ yếu', v => viMappings.admission_source_id[String(v)] || v],
      ['age_mode', 'Độ tuổi phổ biến', v => humanFeatureValue('age', v)],
      ['number_emergency_mean', 'Số lần cấp cứu năm trước (TB)', v => formatFixed(v, 2) + ' lần'],
      ['number_inpatient_mean', 'Số lần nằm viện năm trước (TB)', v => formatFixed(v, 2) + ' lần'],
      ['early_rate', 'Tỷ lệ tái nhập <30 ngày', v => percent(v, 1)]
    ]);
    clusterCtx.appendChild(sheet);
  }

  // 4. Rules Tab Context: Top 8 Jaccard Comorbidity Pairs Chart & Table
  const rulesCtx = document.getElementById('rules-context');
  if (rulesCtx && ref.jaccard_pairs?.length) {
    rulesCtx.replaceChildren();
    const grid = el('div', undefined, 'context-grid-2');

    const s1 = el('div', undefined, 'sheet');
    s1.appendChild(el('h2', 'Biểu đồ 8 cặp nhóm bệnh hay gặp cùng nhau nhất tại bệnh viện'));
    s1.appendChild(el('p', 'Đo bằng tỷ lệ trùng lặp Jaccard trên 79.827 bệnh án có từ hai chẩn đoán trở lên:', 'block-desc'));
    renderHorizontalBars(s1, ref.jaccard_pairs.map((r, idx) => ({
      label: `${groupNames[r.group_a] || r.group_a} + ${groupNames[r.group_b] || r.group_b}`,
      value: r.jaccard_similarity,
      display: `${percent(r.jaccard_similarity, 1)} (${format(r.intersection, 0)} ca)`,
      active: idx < 2
    })), 0.26);
    grid.appendChild(s1);

    const s2 = el('div', undefined, 'sheet');
    s2.appendChild(el('h2', 'Bảng số liệu chi tiết các cặp nhóm bệnh đồng xuất hiện'));
    s2.appendChild(el('p', 'Bệnh tim mạch / tuần hoàn đi kèm đái tháo đường và bệnh hô hấp chiếm số lượng áp đảo nhất trong các ca nội trú:', 'block-desc'));
    renderTable(s2, ref.jaccard_pairs, [
      ['group_a', 'Nhóm bệnh thứ nhất', v => groupNames[v] || v],
      ['group_b', 'Nhóm bệnh đi kèm', v => groupNames[v] || v],
      ['intersection', 'Số ca cùng ghi nhận cả hai', v => format(v, 0) + ' ca'],
      ['jaccard_similarity', 'Độ trùng lặp (Jaccard)', v => percent(v, 1)]
    ], (_, idx) => idx === 0);
    grid.appendChild(s2);

    rulesCtx.appendChild(grid);
  }

  // 5. Dedicated 6th Tab: Full Overview Gallery of Dataset Charts & Model Tables
  const ov = document.getElementById('overview-content');
  if (ov) {
    ov.replaceChildren();
    const stack = el('div', undefined, 'overview-stack');

    // Top 4 KPI Tiles
    const tiles = el('div', undefined, 'stat-grid-4');
    [
      ['101.766 lượt', 'Tổng số đợt điều trị nội trú tại 130 bệnh viện Hoa Kỳ (1999–2008)'],
      ['71.518 người', 'Số bệnh nhân riêng biệt (tách tập nghiêm ngặt theo từng người bệnh)'],
      ['11,5%', 'Tỷ lệ phải tái nhập viện sớm trong vòng 30 ngày sau khi xuất viện'],
      ['4,0 ngày', 'Thời gian nằm viện trung vị (phạm vi ghi nhận từ 1 đến 14 ngày)']
    ].forEach(([val, desc]) => {
      const tile = el('div', undefined, 'stat-tile');
      tile.append(el('strong', val), el('span', desc));
      tiles.appendChild(tile);
    });
    stack.appendChild(tiles);

    // Side-by-side: Readmission 3-class distribution & LOS 3-band distribution
    const distGrid = el('div', undefined, 'context-grid-2');
    const allReadm = ref.cohort_flow?.find(r => r.split === 'all' && r.cohort === 'readmission');
    if (allReadm) {
      const totR = Number(allReadm.encounters);
      const d1 = el('div', undefined, 'sheet');
      d1.appendChild(el('h2', 'Phân bố kết cục tái nhập viện (99.343 lượt xuất viện sống)'));
      d1.appendChild(el('p', 'Đã loại trừ 2.423 trường hợp tử vong nội viện hoặc chuyển chăm sóc giảm nhẹ cuối đời (hospice):', 'block-desc'));
      renderHorizontalBars(d1, [
        { label: 'Chưa ghi nhận tái nhập viện (NO)', value: allReadm.label_NO / totR, display: `${percent(allReadm.label_NO / totR, 1)} (${format(allReadm.label_NO, 0)} ca)`, active: false },
        { label: 'Tái nhập viện muộn sau 30 ngày (>30)', value: allReadm['label_>30'] / totR, display: `${percent(allReadm['label_>30'] / totR, 1)} (${format(allReadm['label_>30'], 0)} ca)`, active: false },
        { label: 'Tái nhập viện sớm dưới 30 ngày (<30 — nhóm cần can thiệp)', value: allReadm['label_<30'] / totR, display: `${percent(allReadm['label_<30'] / totR, 1)} (${format(allReadm['label_<30'], 0)} ca)`, active: true }
      ], 0.6);
      distGrid.appendChild(d1);
    }

    if (ref.los_distribution?.length) {
      const d2 = el('div', undefined, 'sheet');
      d2.appendChild(el('h2', 'Phân bố độ dài đợt nằm viện (tập phát triển 81.613 ca)'));
      d2.appendChild(el('p', 'Phần lớn bệnh nhân xuất viện trong vòng một tuần đầu; 15% số ca nằm kéo dài từ 8 đến 14 ngày:', 'block-desc'));
      const titlesLos = { '1-3': 'Ngắn ngày (1–3 ngày)', '4-7': 'Trung bình (4–7 ngày)', '8-14': 'Kéo dài (8–14 ngày)' };
      renderHorizontalBars(d2, ref.los_distribution.map(r => ({
        label: titlesLos[r.group] || r.group,
        value: r.share,
        display: `${percent(r.share, 1)} (${format(r.n, 0)} ca)`,
        active: r.group === '1-3'
      })), 0.55);
      distGrid.appendChild(d2);
    }
    stack.appendChild(distGrid);

    // Model Benchmarks Side-by-side: Readmission & LOS
    const modelGrid = el('div', undefined, 'context-grid-2');
    if (ref.readmission_models?.length) {
      const ms1 = el('div', undefined, 'sheet');
      ms1.appendChild(el('h2', `Bảng & biểu đồ đối chiếu ${ref.readmission_models.length} mô hình đánh giá tái nhập viện`));
      ms1.appendChild(el('p', 'Đánh giá chéo 5 phần theo bệnh nhân trên 79.655 lượt xuất viện (chỉ số Macro-F1 và khả năng lọc ca <30 ngày càng cao càng tốt):', 'block-desc'));
      renderHorizontalBars(ms1, ref.readmission_models.map((m, idx) => ({
        label: modelFriendlyNames[m.model] || m.model,
        value: m.macro_f1_mean,
        display: `Macro-F1: ${formatFixed(m.macro_f1_mean, 4)} · AP: ${formatFixed(m.early_ap_mean, 4)}`,
        active: idx === 0
      })), 0.5);
      renderTable(ms1, ref.readmission_models, [
        ['model', 'Mô hình', v => modelFriendlyNames[v] || v],
        ['macro_f1_mean', 'Điểm cân bằng 3 nhóm (Macro-F1)', v => formatFixed(v, 4)],
        ['early_ap_mean', 'Độ nhạy lọc ca <30 ngày (AP)', v => formatFixed(v, 4)],
        ['early_recall_oof', 'Tỷ lệ bắt trúng ca <30', v => percent(v, 1)],
        ['early_precision_oof', 'Tỷ lệ cảnh báo đúng', v => percent(v, 1)]
      ], (_, idx) => idx === 0);
      modelGrid.appendChild(ms1);
    }

    if (ref.los_models?.length) {
      const ms2 = el('div', undefined, 'sheet');
      ms2.appendChild(el('h2', `Bảng & biểu đồ đối chiếu ${ref.los_models.length} mô hình dự báo số ngày nằm viện`));
      const dummyRow = ref.los_models.find(m => m.model.startsWith('dummy'));
      const baseMae = dummyRow ? Number(dummyRow.mae_mean) : 2.261;
      ms2.appendChild(el('p', `Đánh giá chéo 5 phần trên 81.613 lượt tiếp nhận chỉ với 8 thông tin ban đầu (biểu đồ thể hiện mức giảm sai số ngày so với mốc trung vị cố định ${formatFixed(baseMae, 4)} ngày):`, 'block-desc'));
      renderHorizontalBars(ms2, ref.los_models.map((m, idx) => {
        const gain = Math.max(0, baseMae - Number(m.mae_mean));
        return {
          label: modelFriendlyNames[m.model] || m.model,
          value: gain,
          display: gain > 0.0001
            ? `MAE ${formatFixed(m.mae_mean, 4)} ngày (−${formatFixed(gain, 4)})`
            : `MAE ${formatFixed(m.mae_mean, 4)} ngày (mốc cơ sở)`,
          active: idx === 0
        };
      }), 0.065);
      renderTable(ms2, ref.los_models, [
        ['model', 'Mô hình', v => modelFriendlyNames[v] || v],
        ['mae_mean', 'Sai số trung bình MAE (ngày)', v => formatFixed(v, 4)],
        ['rmse_mean', 'Sai số bình phương RMSE (ngày)', v => formatFixed(v, 4)]
      ], (_, idx) => idx === 0);
      modelGrid.appendChild(ms2);
    }
    stack.appendChild(modelGrid);

    // Cohort Flow Table + Full Subgroup Equity Table
    if (ref.cohort_flow?.length) {
      const cfSheet = el('div', undefined, 'sheet');
      cfSheet.appendChild(el('h2', 'Bảng phân chia dữ liệu nghiên cứu (đảm bảo không trùng lặp bệnh nhân giữa các tập)'));
      cfSheet.appendChild(el('p', 'Mỗi người bệnh chỉ xuất hiện ở duy nhất tập phát triển (80%) hoặc tập kiểm thử độc lập (20%) để kết quả đánh giá khách quan:', 'block-desc'));
      const splitNames = { all: 'Toàn bộ dữ liệu gốc', development: 'Tập phát triển mô hình (80%)', test: 'Tập kiểm thử khóa độc lập (20%)' };
      const cohortNames = { LOS_and_clustering: 'Dự báo ngày nằm viện & xếp nhóm', readmission: 'Đánh giá tái nhập viện (đã lọc ca tử vong/hospice)' };
      renderTable(cfSheet, ref.cohort_flow, [
        ['split', 'Phần dữ liệu', v => splitNames[v] || v],
        ['cohort', 'Bài toán áp dụng', v => cohortNames[v] || v],
        ['encounters', 'Số lượt nằm viện', v => format(v, 0)],
        ['patients', 'Số người bệnh', v => format(v, 0)],
        ['label_<30', 'Số ca tái nhập <30 ngày', v => format(v, 0)],
        ['label_>30', 'Số ca tái nhập >30 ngày', v => format(v, 0)],
        ['label_NO', 'Số ca chưa tái nhập', v => format(v, 0)]
      ]);
      stack.appendChild(cfSheet);
    }

    if (ref.subgroups?.length) {
      const sgSheet = el('div', undefined, 'sheet');
      sgSheet.appendChild(el('h2', 'Bảng kiểm tra độ ổn định và công bằng của mô hình trên 15 phân nhóm bệnh nhân'));
      sgSheet.appendChild(el('p', 'Kiểm tra trên từng nhóm tuổi, giới tính, chủng tộc và tiền sử nhập viện để đảm bảo xác suất dự báo sát với tỷ lệ thực tế (sai số hiệu chỉnh càng gần 0% càng chuẩn xác):', 'block-desc'));
      const axisLabels = { age_band: 'Độ tuổi', gender: 'Giới tính', race: 'Chủng tộc trong hồ sơ', prior_inpatient: 'Tiền sử nằm viện năm trước' };
      renderTable(sgSheet, ref.subgroups, [
        ['subgroup_feature', 'Trục phân tích', v => axisLabels[v] || v],
        ['subgroup', 'Nhóm cụ thể', (v, r) => r.subgroup_feature === 'age_band' ? `${v} tuổi` : humanFeatureValue(r.subgroup_feature, v)],
        ['encounters', 'Số lượt khám', v => format(v, 0)],
        ['patients', 'Số người bệnh', v => format(v, 0)],
        ['early_prevalence', 'Tỷ lệ tái nhập <30 thực tế', v => percent(v, 1)],
        ['early_ap', 'Khả năng phân biệt (AP)', v => formatFixed(v, 4)],
        ['calibrated_ece', 'Sai số hiệu chỉnh xác suất', v => percent(v, 2)]
      ]);
      stack.appendChild(sgSheet);
    }

    ov.appendChild(stack);
  }
}

function formatBatchCell(key, value) {
  if (value === null || value === undefined || value === '') return '—';
  if (key === 'predicted_days' || key === 'interval_low_80' || key === 'interval_high_80') return formatFixed(value, 1) + ' ngày';
  if (key === 'calibrated_prob_lt30' || key === 'interval_coverage_oof' || key.startsWith('score_')) return percent(value, 1);
  if (key === 'predicted_readmission') {
    return { '<30': 'Dưới 30 ngày (<30)', '>30': 'Sau 30 ngày (>30)', NO: 'Chưa ghi nhận (NO)' }[value] || String(value);
  }
  return String(value);
}

function renderBatchSummary(target, task, predictions) {
  const n = predictions.length;
  if (!n) return;
  const block = el('div', undefined, 'result-block');
  if (task === 'los') {
    const days = predictions.map(r => Number(r.predicted_days));
    const avg = days.reduce((a, b) => a + b, 0) / n;
    const minD = Math.min(...days), maxD = Math.max(...days);
    const shortN = days.filter(d => d < 3.3).length;
    const midN = days.filter(d => d >= 3.3 && d <= 4.1).length;
    const highN = days.filter(d => d > 4.1).length;

    block.appendChild(el('h3', 'Biểu đồ & thống kê tóm tắt danh sách vừa tính'));
    renderHorizontalBars(block, [
      { label: 'Dự kiến nằm ngắn (dưới 3,3 ngày)', value: shortN / n, display: `${format(shortN, 0)} ca (${percent(shortN / n, 1)})`, active: false },
      { label: 'Dự kiến trung bình (3,3 – 4,1 ngày)', value: midN / n, display: `${format(midN, 0)} ca (${percent(midN / n, 1)})`, active: true },
      { label: 'Dự kiến nằm dài hơn thường lệ (trên 4,1 ngày)', value: highN / n, display: `${format(highN, 0)} ca (${percent(highN / n, 1)})`, active: highN > 0 }
    ], 1.0);
    renderTable(block, [{
      total: format(n, 0) + ' hồ sơ',
      mean: formatFixed(avg, 2) + ' ngày',
      range: `${formatFixed(minD, 1)} – ${formatFixed(maxD, 1)} ngày`,
      elevated: `${format(highN, 0)} hồ sơ`
    }], [
      ['total', 'Tổng số hồ sơ'],
      ['mean', 'Số ngày dự kiến trung bình'],
      ['range', 'Thấp nhất – Cao nhất'],
      ['elevated', 'Số ca dự kiến trên 4,1 ngày']
    ]);
  } else if (predictions[0].calibrated_prob_lt30 !== undefined) {
    const probs = predictions.map(r => Number(r.calibrated_prob_lt30));
    const avgP = probs.reduce((a, b) => a + b, 0) / n;
    const flag15 = probs.filter(p => p >= 0.15).length;
    const tierCounts = [
      ['Nhóm 5% nguy cơ rất cao', predictions.filter(r => String(r.risk_tier).startsWith('Top 5%')).length, 'red'],
      ['Nhóm 10% nguy cơ cao', predictions.filter(r => String(r.risk_tier).startsWith('Top 10%')).length, 'amber'],
      ['Nhóm 20% trên trung bình', predictions.filter(r => String(r.risk_tier).startsWith('Top 20%')).length, 'amber'],
      ['Nhóm 80% nguy cơ thấp – trung bình', predictions.filter(r => !String(r.risk_tier).startsWith('Top')).length, 'teal']
    ];
    block.appendChild(el('h3', 'Biểu đồ phân tầng nguy cơ của danh sách vừa tải lên'));
    renderHorizontalBars(block, tierCounts.map(([lbl, cnt, tone]) => ({
      label: lbl,
      value: cnt / n,
      display: `${format(cnt, 0)} hồ sơ (${percent(cnt / n, 1)})`,
      tone
    })), 1.0);
    renderTable(block, [{
      total: format(n, 0) + ' hồ sơ',
      meanProb: percent(avgP, 1),
      flagged: `${format(flag15, 0)} hồ sơ (${percent(flag15 / n, 1)})`
    }], [
      ['total', 'Tổng số hồ sơ'],
      ['meanProb', 'Nguy cơ tái nhập <30 trung bình'],
      ['flagged', 'Số ca cần hỗ trợ sớm (ngưỡng ≥15%)']
    ]);
  }
  target.appendChild(block);
}

document.querySelectorAll('.nav-button').forEach(button => button.addEventListener('click', () => {
  const page = button.dataset.page;
  document.querySelectorAll('.page').forEach(panel => panel.hidden = panel.id !== 'page-' + page);
  document.querySelectorAll('.nav-button').forEach(b => {
    b.classList.toggle('active', b === button);
    b.setAttribute('aria-pressed', String(b === button));
  });
  document.getElementById('page-title').textContent = titles[page][0];
  document.getElementById('page-description').textContent = titles[page][1];
  if (window.matchMedia('(max-width: 768px)').matches) window.scrollTo({ top: 0, behavior: 'auto' });
}));

document.getElementById('los-form').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget;
  const target = document.getElementById('los-result');
  submit(form, target, async () => renderLos(target, await api('/api/predict', { task: 'los', record: formRecord(form), model: form.elements.namedItem('_model').value })));
});

document.getElementById('readmission-form').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget;
  const target = document.getElementById('readmission-result');
  submit(form, target, async () => renderReadmission(target, await api('/api/predict', { task: 'readmission', record: formRecord(form) })));
});

document.getElementById('cluster-form').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget;
  const target = document.getElementById('cluster-result');
  submit(form, target, async () => renderCluster(target, await api('/api/cluster', { record: formRecord(form) })));
});

document.getElementById('rules-form').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget;
  const target = document.getElementById('rules-result');
  const values = new FormData(form);
  submit(form, target, async () => renderRules(target, await api('/api/rules', { codes: [values.get('code1'), values.get('code2'), values.get('code3')], level: values.get('level') })));
});

document.getElementById('batch-form').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget;
  const target = document.getElementById('batch-result');
  submit(form, target, async () => {
    const file = document.getElementById('batch-file').files[0];
    if (!file) throw new Error('Vui lòng chọn một tệp CSV trước khi bấm xử lý.');
    if (file.size > 2 * 1024 * 1024) throw new Error('Tệp CSV phải nhỏ hơn 2 MB.');
    const task = document.getElementById('batch-task').value;
    const result = await api('/api/batch', { task, model: document.getElementById('batch-model').value, csv: await file.text() });
    target.replaceChildren(
      el('div', 'Hoàn tất xử lý tệp danh sách', 'result-kicker'),
      el('h2', 'Đã tính xong cho ' + format(result.rows, 0) + ' hồ sơ bệnh nhân')
    );
    renderBatchSummary(target, task, result.predictions);

    const tblBlock = el('div', undefined, 'result-block');
    tblBlock.appendChild(el('h3', result.rows > 20 ? `Bảng kết quả chi tiết (xem trước 20 / ${format(result.rows, 0)} dòng)` : 'Bảng kết quả chi tiết theo từng dòng'));
    const cols = Object.keys(result.predictions[0]).map(key => [key, csvColumnLabels[key] || key, v => formatBatchCell(key, v)]);
    renderTable(tblBlock, result.predictions.slice(0, 20), cols);
    target.appendChild(tblBlock);

    downloadButton(target, result, 'ket-qua-du-bao.csv', 'Tải toàn bộ tệp kết quả CSV về máy');
    technicalDetailsDrawer(target, result);
  });
});

document.getElementById('batch-task').addEventListener('change', event => document.getElementById('batch-model-field').hidden = event.target.value !== 'los');
document.getElementById('download-template').addEventListener('click', async () => {
  try {
    const task = document.getElementById('batch-task').value;
    const response=await fetch('/api/template?task='+task);if(!response.ok)throw new Error('Không tải được mẫu CSV.');download(await response.text(), task === 'los' ? 'mau-nhap-vien.csv' : 'mau-xuat-vien.csv');
  } catch (error) {
    errorResult(document.getElementById('batch-result'), error);
  }
});

async function initialize() {
  try {
    metadata = await api('/api/metadata');
    document.querySelectorAll('.admission-fields').forEach(admissionFields);
    const discharge = document.querySelector('.discharge-fields');
    field(discharge, 'medical_specialty', { placeholder: 'Ví dụ: InternalMedicine, Cardiology…' });
    field(discharge, 'discharge_disposition_id', { options: mappingOptions('discharge_disposition_id') });
    ['diag_1', 'diag_2', 'diag_3'].forEach(name => field(discharge, name, { required: false, placeholder: 'Mã ICD-9 (vd: 250.01, 414)' }));
    const treatment = document.querySelector('.treatment-fields');
    ['time_in_hospital', 'num_lab_procedures', 'num_procedures', 'num_medications', 'number_diagnoses'].forEach(name =>
      field(treatment, name, { type: 'number', ...(name === 'time_in_hospital' ? { min: 1, max: 14 } : {}) })
    );
    field(treatment, 'max_glu_serum', { options: [['None', 'Chưa làm xét nghiệm'], ['Norm', 'Bình thường'], ['>200', 'Cao (>200 mg/dL)'], ['>300', 'Rất cao (>300 mg/dL)']] });
    field(treatment, 'A1Cresult', { options: [['None', 'Chưa làm xét nghiệm'], ['Norm', 'Bình thường'], ['>7', 'Tăng (>7%)'], ['>8', 'Tăng cao (>8%)']] });
    field(treatment, 'change', { options: [['No', 'Không thay đổi'], ['Ch', 'Có điều chỉnh thuốc']] });
    field(treatment, 'diabetesMed', { options: [['Yes', 'Có dùng thuốc tiểu đường'], ['No', 'Không dùng thuốc tiểu đường']] });
    metadata.drugs.forEach(name => drugField(document.querySelector(['insulin', 'metformin'].includes(name) ? '.main-drug-fields' : '.other-drug-fields'), name));
    ['los-form', 'cluster-form'].forEach(id => populate(document.getElementById(id), 'los', 0));
    populate(document.getElementById('readmission-form'), 'readmission', 0);
    document.querySelectorAll('.sample-button').forEach(button => button.addEventListener('click', () => {
      const form = document.getElementById(button.dataset.form);
      populate(form, button.dataset.task, Number(form.dataset.sampleIndex || 0) + 1);
    }));
    if (metadata.reports?.final) document.getElementById('link-final-report').hidden = false;
    if (metadata.reports?.slides) document.getElementById('link-slides').hidden = false;
    renderContextualEvidence();
    document.getElementById('connection').textContent = 'Mô hình đã nạp · sẵn sàng';
  } catch (error) {
    const target = document.getElementById('startup-error');
    target.hidden = false;
    const local = location.protocol === 'file:' || ['127.0.0.1', 'localhost'].includes(location.hostname);
    target.textContent=(local?'Chưa kết nối được ứng dụng. Chạy start_demo.cmd rồi mở http://127.0.0.1:8765. ':'Chưa kết nối được máy chủ demo. Thử tải lại trang hoặc báo cho người chia sẻ link. ')+'Chi tiết: '+error.message;
    document.getElementById('connection').textContent = 'Chưa kết nối được máy chủ';
  }
}
initialize();
