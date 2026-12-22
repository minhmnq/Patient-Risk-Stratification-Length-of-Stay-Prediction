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
function renderHorizontalBars(container, items, maxOverride = null, minWidth = 2) {
  const maxVal = maxOverride || Math.max(...items.map(i => Number(i.value) || 0), 1e-6);
  const list = el('div', undefined, 'hbar-list');
  items.forEach(item => {
    const row = el('div', undefined, 'hbar-row' + (item.active ? ' is-active' : ''));
    const head = el('div', undefined, 'hbar-head');
    head.append(el('span', item.label, 'hbar-label'), el('span', item.display, 'hbar-val'));
    const track = el('div', undefined, 'hbar-track');
    const fill = el('div', undefined, 'hbar-fill' + (item.tone ? ' tone-' + item.tone : ''));
    const pct = Math.max(minWidth, Math.min(100, (Number(item.value) / maxVal) * 100));
    fill.style.width = pct + '%';
    track.appendChild(fill);
    row.append(head, track);
    list.appendChild(row);
  });
  container.appendChild(list);
}

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
}

/* Interactive Vector SVG Operating Curve synced with Threshold Slider */
function buildOperatingSvgChart(curve, patientProb) {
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
  return httpApi(path, body);
}

async function httpApi(path, body) {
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
  const label = el('label', options.label || names[name] || name);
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

function studyData() {
  const ref = metadata.reference_stats;
  const flow = Array.isArray(ref?.cohort_flow) ? ref.cohort_flow : [];
  const cohort = name => flow.find(r => r.split === 'all' && r.cohort === name);
  return {
    ...ref,
    total: cohort('LOS_and_clustering'),
    readmission: cohort('readmission'),
    admission: metadata.admission_features,
    discharge: metadata.discharge_features
  };
}

function countLabel(n) {
  return Number.isSafeInteger(n) && n > 0 ? format(n, 0) : '—';
}

function statTiles(items) {
  const tiles = el('div', undefined, 'stat-grid-4');
  items.forEach(([val, desc]) => {
    const tile = el('div', undefined, 'stat-tile');
    tile.append(el('strong', val), el('span', desc));
    tiles.appendChild(tile);
  });
  return tiles;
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
    const { total, readmission: allReadm } = studyData();
    const earlyRate = allReadm?.encounters > 0 && Number.isFinite(allReadm['label_<30'])
      ? percent(allReadm['label_<30'] / allReadm.encounters) : '—';
    stack.appendChild(statTiles([
      [countLabel(total?.encounters) + ' lượt', 'Tổng số đợt điều trị nội trú tại 130 bệnh viện Hoa Kỳ (1999–2008)'],
      [countLabel(total?.patients) + ' người', 'Số bệnh nhân riêng biệt (tách tập nghiêm ngặt theo từng người bệnh)'],
      [earlyRate, 'Tỷ lệ tái nhập viện dưới 30 ngày trên các lượt đủ điều kiện'],
      ['4,0 ngày', 'Thời gian nằm viện trung vị (phạm vi ghi nhận từ 1 đến 14 ngày)']
    ]));

    // Side-by-side: Readmission 3-class distribution & LOS 3-band distribution
    const distGrid = el('div', undefined, 'context-grid-2');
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

const labSections = {
  overview: ['Tổng quan', 'Dữ liệu nội trú đái tháo đường tại các bệnh viện Hoa Kỳ · UCI, 1999–2008', 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z'],
  data: ['Dữ liệu', 'Quy mô toàn bộ dữ liệu, phân bố các biến và kiểm tra chất lượng', 'M3 5h18v14H3z M3 10h18 M3 15h18 M9 5v14'],
  clusters: ['Phân cụm', 'So sánh các nhóm bệnh án tương đồng', 'M12 8v4M5 16v-4h14v4 M9 2h6v6H9z M2 16h6v6H2z M16 16h6v6h-6z'],
  rules: ['Luật kết hợp', 'Các chẩn đoán thường xuất hiện cùng nhau', 'M10 13a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-2 2 M14 11a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l2-2'],
  evaluation: ['Đánh giá model', 'Ca thật ẩn danh · OOF trên tập phát triển', 'M3 3v18h18 M8 16v-5 M13 16V5 M18 16V9'],
  shap: ['Giải thích SHAP', '', 'M12 2v20 M12 5h8v3h-8 M12 11H3v3h9 M12 17h5v3h-5'],
  playground: ['Thử nghiệm', 'Hồ sơ giả lập · Không có nhãn thực tế', 'M9 3h6 M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3 M7 15h10']
};

function labDistribution(title, scope, items, expected) {
  const sheet = el('div', undefined, 'sheet');
  sheet.appendChild(el('h2', title));
  const total = items.reduce((sum, [, n]) => sum + n, 0);
  if (!total || (expected != null && total !== expected) || !items.every(([, n]) => Number.isSafeInteger(n) && n >= 0)) {
    sheet.appendChild(el('p', 'Chưa có số liệu phân bố.', 'helper'));
    return sheet;
  }
  sheet.appendChild(el('p', `${scope} · ${format(total, 0)} lượt`, 'block-desc'));
  renderHorizontalBars(sheet, items.map(([label, n, active]) => ({
    label, active, value: n / total, display: `${format(n, 0)} · ${percent(n / total)}`
  })), 1);
  return sheet;
}

function renderLabOverview(target) {
  const data = studyData();
  const { total, readmission } = data;
  if (!total) target.appendChild(el('div', 'Chưa có thống kê toàn bộ dữ liệu trong phiên bản này.', 'helper-banner'));
  target.appendChild(statTiles([
    [countLabel(total?.encounters), 'Lượt điều trị nội trú'],
    [countLabel(total?.patients), 'Bệnh nhân riêng biệt'],
    [countLabel(data.admission?.length), 'Thuộc tính lúc nhập viện'],
    [countLabel(data.discharge?.length), 'Thuộc tính lúc ra viện']
  ]));

  const charts = el('div', undefined, 'context-grid-2');
  const los = Array.isArray(data.los_distribution) ? data.los_distribution : [];
  charts.append(
    labDistribution('Thời gian nằm viện', 'Tập phát triển', los.map(row => [
      row.group.replace('-', '–') + ' ngày', row.n, row.group === '1-3'
    ])),
    labDistribution('Tái nhập viện', 'Các lượt đủ điều kiện', [
      ['Dưới 30 ngày', readmission?.['label_<30'], true],
      ['Trên 30 ngày', readmission?.['label_>30']],
      ['Không ghi nhận', readmission?.label_NO]
    ], readmission?.encounters)
  );
  target.appendChild(charts);

  const explore = el('div', undefined, 'sheet');
  explore.appendChild(el('h2', 'Khám phá Model Lab'));
  const links = el('div', undefined, 'lab-links');
  const summaries = {
    data: 'Phân bố biến, giá trị khuyết và ngoại lệ',
    clusters: data.cluster_profiles?.length && `${countLabel(data.cluster_profiles.length)} nhóm bệnh án trên tập phát triển`,
    evaluation: data.explorer?.evaluation && 'So tài mô hình trên cùng một ca thật',
    shap: shapFeatureNames[data.shap_top10?.[0]?.feature] && `Nổi bật nhất · ${shapFeatureNames[data.shap_top10[0].feature]}`
  };
  for (const key of Object.keys(labSections)) {
    if (key === 'overview') continue;
    links.appendChild(labButton(key, summaries[key] || labSections[key][1]));
  }
  explore.appendChild(links);
  target.appendChild(explore);
}

const splitNames = { all: 'Toàn bộ', development: 'Phát triển', test: 'Kiểm thử' };

function distributionPanel({ distributions, quality }, readmission) {
  const panel = el('div', undefined, 'sheet explorer-distribution');
  const select = el('select');
  select.setAttribute('aria-label', 'Chọn biến để xem phân bố');
  for (const field of Object.keys(distributions)) {
    select.add(new Option(field === 'visits_per_patient' ? 'Số lượt điều trị mỗi bệnh nhân' : names[field] || field, field));
  }
  if (readmission) select.add(new Option('Kết cục tái nhập viện', 'readmitted'));
  const chart = el('div');
  chart.setAttribute('aria-live', 'polite');
  panel.append(el('h2', 'Phân bố biến'), select, chart);
  if (!Object.keys(distributions).length) {
    panel.appendChild(el('p', 'Thiếu bảng tần suất từ dữ liệu gốc. Chỉ hiển thị phân bố có trong báo cáo.', 'helper'));
  }
  function draw() {
    chart.replaceChildren();
    const field = select.value;
    const byPatient = field === 'visits_per_patient';
    const outcome = field === 'readmitted';
    const total = outcome ? readmission.encounters : byPatient ? quality.patients : quality.encounters;
    const unit = byPatient ? 'bệnh nhân' : 'lượt';
    const scope = outcome ? 'Toàn bộ lượt đủ điều kiện đánh giá tái nhập viện' : 'Toàn bộ dữ liệu';
    const labels = { NO: 'Không ghi nhận', '<30': 'Dưới 30 ngày', '>30': 'Trên 30 ngày' };
    const rows = outcome
      ? Object.entries(labels).map(([code, label]) => [label, readmission['label_' + code]])
      : Object.entries(distributions[field] || {});
    if (!rows.length || !total || rows.reduce((sum, [, n]) => sum + n, 0) !== total) {
      chart.appendChild(el('p', 'Chưa đủ dữ liệu để vẽ phân bố.', 'helper'));
      return;
    }
    if (field === 'age') rows.sort(([a], [b]) => parseInt(a.slice(1), 10) - parseInt(b.slice(1), 10));
    else if (!byPatient && field !== 'time_in_hospital') rows.sort((a, b) => b[1] - a[1]);
    const peak = Math.max(...rows.map(([, n]) => n));
    chart.appendChild(el('p', `${scope} · ${format(total, 0)} ${unit}`, 'block-desc'));
    const label = value => {
      if (outcome) return value;
      if (byPatient) return value + ' lượt';
      if (value === '?') return 'Khuyết (?)';
      if (value === 'None') return 'Không chỉ định (None)';
      return humanFeatureValue(field, value);
    };
    renderHorizontalBars(chart, rows.map(([value, n]) => ({
      label: label(value),
      active: n === peak, value: n, display: `${format(n, 0)} · ${percent(n / total, n / total < 0.001 ? 3 : 1)}`
    })), peak, 0);
  }
  select.addEventListener('change', draw);
  draw();
  return panel;
}

function renderLabData(target) {
  const { explorer, cohort_flow: flow, total, readmission } = studyData();
  if (!explorer || !total) {
    target.appendChild(el('div', 'Bản web này chưa có thống kê chất lượng dữ liệu.', 'helper-banner'));
    return;
  }
  const { quality, missing, outliers } = explorer;
  const cohorts = flow.filter(row => row.cohort === 'LOS_and_clustering');
  const splits = cohorts.filter(row => row.split !== 'all');
  if (total.encounters !== quality.encounters || total.patients !== quality.patients ||
      !Object.keys(splitNames).every(key => cohorts.some(row => row.split === key && row.encounters > 0 && missing[key]))) {
    throw new Error('Mẫu số của các bảng thống kê không khớp.');
  }
  const whole = `Toàn bộ dữ liệu · ${format(total.encounters, 0)} lượt`;
  const fraction = (n, base) => `${format(n, 0)} (${percent(n / base, 2)})`;
  target.appendChild(statTiles([
    [countLabel(total.encounters), 'Lượt điều trị nội trú'],
    [countLabel(total.patients), 'Bệnh nhân riêng biệt'],
    [countLabel(quality.columns), 'Cột dữ liệu gốc'],
    [format(quality.duplicate_encounters, 0), 'Mã lượt điều trị trùng']
  ]));

  const grid = el('div', undefined, 'context-grid-2');
  const splitPanel = el('div', undefined, 'sheet');
  splitPanel.append(el('h2', 'Chia tập theo bệnh nhân'),
    el('p', `Toàn bộ dữ liệu · ${format(total.patients, 0)} bệnh nhân`, 'block-desc'));
  renderHorizontalBars(splitPanel, splits.map(row => ({
    label: splitNames[row.split], value: row.patients,
    display: fraction(row.patients, total.patients), active: row.split === 'development'
  })), total.patients);
  renderTable(splitPanel, cohorts, [
    ['split', 'Tập', key => splitNames[key]], ['encounters', 'Lượt điều trị'], ['patients', 'Bệnh nhân']
  ]);
  splitPanel.appendChild(el('p', `Số bệnh nhân xuất hiện ở cả hai tập là ${format(quality.development_test_patient_overlap, 0)}.`, 'helper'));
  if (quality.constant_columns?.length) {
    splitPanel.append(el('h3', 'Cột có giá trị không đổi'),
      el('p', whole, 'block-desc'),
      el('code', quality.constant_columns.join(', ')));
  }
  grid.append(distributionPanel(explorer, readmission), splitPanel);
  target.appendChild(grid);

  const gaps = el('div', undefined, 'sheet explorer-table');
  const missingFields = Object.keys(missing.all).filter(key => missing.all[key] > 0)
    .sort((a, b) => missing.all[b] - missing.all[a]);
  gaps.append(el('h2', 'Giá trị khuyết thực sự (?)'),
    el('p', 'Số lượt và tỷ lệ theo từng tập', 'block-desc'));
  const featureLabels = { weight: 'Cân nặng', payer_code: 'Mã thanh toán', race: 'Chủng tộc' };
  renderTable(gaps, missingFields.map(key => ({ key })), [
    ['key', 'Thuộc tính', key => featureLabels[key] || names[key] || key],
    ...cohorts.map(row => ['key', `${splitNames[row.split]} · ${format(row.encounters, 0)} lượt`,
      key => fraction(missing[row.split][key], row.encounters)])
  ]);
  gaps.append(el('h3', 'Xét nghiệm không được chỉ định (None)'),
    el('p', whole, 'block-desc'));
  renderTable(gaps, Object.entries(quality.lab_None_counts).map(([key, n]) => ({ key, n })), [
    ['key', 'Xét nghiệm', key => names[key] || key],
    ['n', 'Không chỉ định (None)', n => fraction(n, total.encounters)],
    ['key', 'Khuyết (?)', key => fraction(missing.all[key], total.encounters)]
  ]);
  target.appendChild(gaps);

  const review = el('div', undefined, 'sheet explorer-table');
  const dev = splits.find(row => row.split === 'development');
  const { q1, q3, lower, upper, encounters_removed: removed } = outliers;
  review.append(el('h2', 'Ngoại lệ · Xét nghiệm mỗi ngày'),
    el('p', `Ngoài khoảng ${format(lower, 4)} – ${format(upper, 4)} · Ngưỡng từ ${format(dev.encounters, 0)} lượt phát triển`, 'block-desc'));
  renderTable(review, splits, [
    ['split', 'Tập', key => splitNames[key]], ['encounters', 'Tổng số lượt'],
    ['split', 'Lượt được đánh dấu', (key, row) => fraction(outliers[key + '_flagged'], row.encounters)]
  ]);
  review.appendChild(el('p', 'Đã loại do ngoại lệ · ' + countLabel(removed) + ' lượt', 'helper'));
  target.append(review, labDetails('Cách đọc dữ liệu',
    'Dấu ? là giá trị khuyết. None là trạng thái xét nghiệm không được chỉ định. Tỷ lệ khuyết tính theo số lượt của từng tập.',
    `Số xét nghiệm mỗi ngày bằng tổng số xét nghiệm chia cho số ngày nằm viện. Trên tập phát triển, Q1 = ${format(q1, 4)}, Q3 = ${format(q3, 4)}, IQR = ${format(q3 - q1, 4)}.`,
    'Cả hai tập dùng ngưỡng Q1 − 1,5 × IQR và Q3 + 1,5 × IQR của tập phát triển. Ngoại lệ chưa đủ để kết luận dữ liệu sai.'));
  labelLabTables(target);
}

function labelLabTables(target) {
  target.querySelectorAll('.explorer-table table').forEach(table => {
    const headers = table.tHead.rows[0].cells;
    table.querySelectorAll('tbody td:not(:first-child)').forEach(cell => {
      cell.dataset.label = headers[cell.cellIndex].textContent;
    });
  });
}

function labSheet(title, description) {
  const sheet = el('div', undefined, 'sheet explorer-table lab-sheet');
  if (title) sheet.appendChild(el('h2', title));
  if (description) sheet.appendChild(el('p', description, 'block-desc'));
  return sheet;
}

function labControls(id) {
  const form = el('form', undefined, 'lab-controls');
  form.id = id;
  form.addEventListener('submit', event => event.preventDefault());
  return form;
}

const clusterVariants = {
  log1p: 'Đầy đủ · log1p',
  raw: 'Đầy đủ · số đếm gốc',
  without_race: 'Bỏ chủng tộc · log1p',
  without_race_gender: 'Bỏ chủng tộc và giới tính · log1p',
  service_history: 'Tiếp nhận và tiền sử khám · log1p'
};

function labDetails(title, ...lines) {
  const box = el('details', undefined, 'lab-details');
  box.append(el('summary', title), ...lines.map(line => el('p', line, 'helper')));
  return box;
}

function labPlot(label, height) {
  return svgEl('svg', { viewBox: '0 0 480 ' + height, class: 'lab-plot', role: 'group', 'aria-label': label });
}

function plotText(x, y, value, anchor = 'middle') {
  const text = svgEl('text', { x, y, 'text-anchor': anchor });
  text.textContent = value;
  return text;
}

function plotLine(x1, y1, x2, y2, cls = 'grid-line') {
  return svgEl('line', { x1, y1, x2, y2, class: cls });
}

function plotAction(node, label, choose, preview, restore, nativeHint = true) {
  node.setAttribute('aria-label', label);
  node.setAttribute('role', 'button');
  node.setAttribute('tabindex', '0');
  if (nativeHint) {
    const hint = svgEl('title');
    hint.textContent = label;
    node.appendChild(hint);
  }
  node.addEventListener('click', choose);
  node.addEventListener('keydown', event => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      choose();
    }
  });
  if (preview) {
    node.addEventListener('pointerenter', preview);
    node.addEventListener('pointerleave', restore);
    node.addEventListener('focus', preview);
    node.addEventListener('blur', restore);
  }
}

function labLegend(items) {
  const row = el('div', undefined, 'lab-legend');
  for (const [label, color] of items) {
    const item = el('span', label);
    item.style.setProperty('--key', color);
    row.appendChild(item);
  }
  return row;
}

function labNumbers(items) {
  const row = el('div', undefined, 'lab-numbers');
  for (const [label, value] of items) {
    const cell = el('div');
    cell.append(el('small', label), el('strong', value));
    row.appendChild(cell);
  }
  return row;
}

function labChoice(label, options) {
  const select = el('select');
  select.setAttribute('aria-label', label);
  for (const [key, text] of options) select.add(new Option(text, key));
  return select;
}

function meetsClusterCriteria(row, config) {
  return row.ari_mean >= config.minimum_mean_ari && row.min_cluster_fraction >= config.minimum_cluster_fraction;
}

function scoreHint(key, row, config) {
  return [clusterVariants[key] + ' · K = ' + row.k,
    'Silhouette ' + formatFixed(row.silhouette_mean, 4) +
      (row.silhouette_std == null ? '' : ' · Độ lệch chuẩn ' + formatFixed(row.silhouette_std, 4)),
    'ARI ' + formatFixed(row.ari_mean, 4) + ' · Cụm nhỏ nhất ' + percent(row.min_cluster_fraction, 2),
    meetsClusterCriteria(row, config) ? 'Đạt cả hai tiêu chí' : 'Không đạt đủ hai tiêu chí'].join('\n');
}

function scoreDelta(value, base) {
  return (value > base ? '+' : '') + formatFixed(value - base, 4);
}

function clusterComparison(key, score, base, config) {
  const svg = labPlot('So sánh với đầy đủ log1p tại K = ' + score.k, 186);
  const y = n => 158 - 135 * n;
  for (const n of [0, config.minimum_mean_ari, 1]) {
    svg.append(plotLine(38, y(n), 465, y(n)), plotText(32, y(n) + 4, format(n), 'end'));
  }
  for (const [field, title, x] of [['silhouette_mean', 'Silhouette', 144], ['ari_mean', 'ARI', 358]]) {
    svg.appendChild(plotText(x, 177, title));
    for (const [row, series, cx, color] of [[base, 'log1p', x - 35, 'var(--blue)'], [score, key, x + 35, 'var(--teal)']]) {
      const top = y(row[field]);
      const bar = svgEl('rect', { x: cx - 23, y: top, height: y(0) - top, width: 46, rx: 3, fill: color });
      const hint = svgEl('title');
      hint.textContent = scoreHint(series, row, config);
      bar.appendChild(hint);
      svg.append(bar, plotText(cx, top - 6, row === base ? formatFixed(row[field], 4) : 'Δ ' + scoreDelta(row[field], base[field])));
    }
  }
  svg.appendChild(plotLine(253, y(config.minimum_mean_ari), 465, y(config.minimum_mean_ari), 'cut-line'));
  return svg;
}

function clusterLines(variants, key, score, config, compare, choose) {
  const threshold = config.minimum_mean_ari;
  const svg = labPlot('Silhouette và ARI theo K. Chọn điểm để xem cụm.', 186);
  const wrapper = el('div', undefined, 'score-plot');
  const tooltip = el('div', undefined, 'score-tip');
  tooltip.hidden = true;
  wrapper.append(svg, tooltip);
  const keys = variants[key].scores.map(s => s.k);
  const x = k => 44 + 414 * keys.indexOf(k) / (keys.length - 1);
  const y = value => 154 - 140 * value;
  const metrics = [['silhouette_mean', 'Silhouette', 'var(--amber)'], ['ari_mean', 'ARI', 'var(--teal)']];
  for (const value of [0, 0.25, threshold, 0.75, 1]) {
    svg.append(plotLine(38, y(value), 465, y(value), value === threshold ? 'cut-line' : 'grid-line'),
      plotText(32, y(value) + 4, format(value), 'end'));
  }
  svg.append(plotLine(x(score.k), 8, x(score.k), 159, 'cursor-line'));
  for (const k of keys) {
    const label = plotText(x(k), 177, 'K=' + k);
    if (score.k === k) label.setAttribute('class', 'active-label');
    svg.appendChild(label);
  }
  const other = key === 'log1p' ? 'raw' : 'log1p';
  for (const series of compare ? [other, key] : [key]) {
    const rows = variants[series].scores;
    for (const [metric, , color] of metrics) {
      const line = svgEl('g', { class: series === key ? 'series' : 'series compare', color });
      line.appendChild(svgEl('polyline', { points: rows.map(r => x(r.k) + ',' + y(r[metric])).join(' ') }));
      for (const row of rows) {
        const point = svgEl('circle', { cx: x(row.k), cy: y(row[metric]),
          r: series === key && row.k === score.k ? 6 : 4.5, 'data-k': row.k, 'data-series': series });
        const label = scoreHint(series, row, config);
        plotAction(point, label, () => choose(series, row.k), () => {
          tooltip.textContent = label;
          tooltip.style.left = x(row.k) > 240 ? '0' : 'auto';
          tooltip.hidden = false;
        }, () => { tooltip.hidden = true; }, false);
        line.appendChild(point);
      }
      svg.appendChild(line);
    }
  }
  return wrapper;
}

const historyFields = [
  ['number_outpatient_mean', 'Ngoại trú'],
  ['number_emergency_mean', 'Cấp cứu'],
  ['number_inpatient_mean', 'Nội trú']
];

function shortAdmission(value) {
  return humanFeatureValue('admission_type_id', value).replace('Nhập viện cấp cứu', 'Cấp cứu')
    .replace('Nhập viện khẩn', 'Khẩn').replace('Nhập viện theo lịch hẹn', 'Theo hẹn')
    .replace('Trung tâm chấn thương', 'Chấn thương');
}

function clusterCards(panel, rows, total, highlight, selected) {
  const cards = el('div', undefined, 'cluster-cards');
  const description = el('div', undefined, 'cluster-description');
  let pinned = rows.find(r => r.cluster === selected) || rows[0];
  const markers = [];
  const fields = ['gender', 'admission_type_id', 'age', 'admission_source_id', 'race'];
  function modeLabel(row, field) {
    const key = field + '_mode';
    const count = row.mode_counts?.[key];
    return humanFeatureValue(field, row[key]) + (count == null ? '' : ' (' + percent(count / row.encounters) + ')');
  }
  function show(row) {
    for (const [r, card] of markers) {
      card.classList.toggle('active', r === row);
      card.setAttribute('aria-pressed', String(r === pinned));
    }
    const modes = fields.filter(f => f + '_mode' in row).map(f => modeLabel(row, f));
    description.replaceChildren(
      el('strong', 'Cụm ' + row.cluster + ' · ' + format(row.patients, 0) + ' bệnh nhân'),
      el('div', modes.join(' · '), 'helper'),
      el('small', 'Mỗi lượt · Trung bình 12 tháng trước'),
      labNumbers(historyFields.map(([field, label]) => [label, formatFixed(row[field], 3)]))
    );
    highlight(row.cluster);
  }
  function choose(id) {
    pinned = rows.find(r => r.cluster === id);
    show(pinned);
  }
  for (const row of rows) {
    const label = 'Cụm ' + row.cluster;
    const card = el('button', undefined, 'cluster-card');
    card.type = 'button';
    card.append(el('span', label), el('strong', format(row.encounters, 0)), el('small', percent(row.encounters / total)));
    const tags = el('div', undefined, 'cluster-tags');
    for (const field of fields.filter(f => f + '_mode' in row).slice(0, 2)) {
      const value = row[field + '_mode'];
      const tag = el('span', field === 'admission_type_id' ? shortAdmission(value)
        : field === 'admission_source_id' ? 'Nguồn ' + value : humanFeatureValue(field, value));
      tag.title = modeLabel(row, field);
      tags.appendChild(tag);
    }
    if (row.cluster === selected) tags.appendChild(el('b', 'Ca đang theo dấu'));
    card.appendChild(tags);
    const pin = () => { choose(row.cluster); highlight(row.cluster, true); };
    const preview = () => show(row);
    const restore = () => show(pinned);
    card.addEventListener('click', pin);
    card.addEventListener('pointerenter', preview);
    card.addEventListener('pointerleave', restore);
    card.addEventListener('focus', preview);
    card.addEventListener('blur', restore);
    markers.push([row, card]);
    cards.appendChild(card);
  }
  panel.append(cards, description);
  show(pinned);
  return choose;
}

function labSwitch(entries, selected, choose) {
  const group = el('div', undefined, 'lab-switch');
  for (const [key, label] of entries) {
    const button = el('button', label);
    button.type = 'button';
    button.dataset.key = key;
    button.setAttribute('aria-pressed', String(key === selected));
    button.addEventListener('click', () => choose(key));
    group.appendChild(button);
  }
  return group;
}

function clusterFlow(content, flows, usesGender, selectCluster, traced) {
  const admissionCounts = new Map();
  for (const [, code, , n] of flows) admissionCounts.set(code, (admissionCounts.get(code) || 0) + n);
  const main = [...admissionCounts.keys()].sort((a, b) => admissionCounts.get(b) - admissionCounts.get(a)).slice(0, 3);
  const category = (gender, code, cluster) => [
    ['Female', 'Male'].includes(gender) ? gender : 'other', main.includes(code) ? code : 'other', cluster
  ];
  const grouped = new Map();
  for (const [gender, code, cluster, n] of flows) {
    const values = category(gender, code, cluster);
    const key = values.join('/');
    if (!grouped.has(key)) grouped.set(key, { values, count: 0 });
    grouped.get(key).count += n;
  }
  const rows = [...grouped.values()];
  const total = rows.reduce((sum, row) => sum + row.count, 0);
  const labels = [v => humanFeatureValue('gender', v), shortAdmission, v => 'Cụm ' + v];
  const name = (v, i) => v === 'other' ? 'Khác' : labels[i](v);
  const columns = labels.map((_, i) => {
    const counts = new Map();
    for (const { values, count } of rows) counts.set(values[i], (counts.get(values[i]) || 0) + count);
    return new Map([...counts].sort(([a, n], [b, m]) => i === 2 ? a - b : m - n));
  });
  const gap = 28, height = 214, width = 900;
  const unit = (height - gap * (Math.max(...columns.map(c => c.size)) - 1)) / total;
  const xs = [90, 450, 810];
  const board = el('div', undefined, 'flow-board');
  const svg = svgEl('svg', { viewBox: '0 0 ' + width + ' ' + height, preserveAspectRatio: 'none',
    role: 'group', 'aria-label': 'Luồng lượt nhập viện trên tập phát triển' });
  board.appendChild(svg);
  const reading = el('span');
  const reset = caseButton('Bỏ chọn', () => lock(null));
  const footer = el('div', undefined, 'flow-reading');
  footer.append(reading, reset);
  const items = [];
  const clusters = new Map();
  let pinned;
  function show(item) {
    const selected = item?.rows;
    for (const entry of items) {
      const hit = selected && entry.rows.some(r => selected.includes(r));
      entry.node.classList.toggle('faded', !!selected && !hit);
      entry.node.classList.toggle('traced', !!hit);
      entry.node.setAttribute('aria-pressed', String(entry === pinned));
    }
    reading.textContent = item?.text || 'Phát triển · ' + countLabel(total) + ' lượt · Chọn khối hoặc luồng';
    reset.disabled = !pinned;
  }
  function lock(item) {
    pinned = pinned === item ? null : item;
    if (pinned?.cluster != null) selectCluster(pinned.cluster);
    show(pinned);
  }
  function bind(node, title, subset, cluster, isPath) {
    const count = subset.reduce((sum, row) => sum + row.count, 0);
    const text = title + ' · ' + countLabel(count) + ' lượt · ' + percent(count / total, 2);
    const item = { node, text, rows: subset, cluster };
    items.push(item);
    const preview = () => { if (!pinned) show(item); };
    const restore = () => show(pinned);
    if (isPath) plotAction(node, text, () => lock(item), preview, restore);
    else {
      node.title = text;
      node.addEventListener('click', () => lock(item));
      node.addEventListener('pointerenter', preview);
      node.addEventListener('pointerleave', restore);
      node.addEventListener('focus', preview);
      node.addEventListener('blur', restore);
    }
    return item;
  }
  const titles = el('div', undefined, 'flow-titles');
  ['Giới tính', 'Hình thức vào viện', 'Cụm'].forEach((title, i) => {
    const heading = el('span', title);
    if (!i && !usesGender) heading.appendChild(el('small', '(đã loại khỏi đầu vào)'));
    titles.appendChild(heading);
    const column = columns[i];
    let y = (height - unit * total - gap * (column.size - 1)) / 2;
    for (const [value, count] of column) {
      const h = count * unit;
      const button = el('button', name(value, i), 'flow-node');
      button.type = 'button';
      button.style.left = xs[i] / width * 100 + '%';
      button.style.top = (y + h / 2) / height * 100 + '%';
      button.style.setProperty('--size', Math.max(5, h) + 'px');
      button.dataset.column = i;
      const title = !i && value === 'other' ? 'Giới tính chưa xác định' : button.textContent;
      const item = bind(button, title, rows.filter(r => r.values[i] === value), i === 2 ? value : null);
      if (i === 2) clusters.set(value, item);
      board.appendChild(button);
      column.set(value, y);
      y += h + gap;
    }
  });
  const colors = { Female: 'var(--teal)', Male: 'var(--blue)' };
  for (const row of rows) {
    const h = row.count * unit;
    const [a, b, c] = columns.map((col, i) => {
      const v = row.values[i], y = col.get(v);
      col.set(v, y + h);
      return y;
    });
    const [x, m, z] = xs, l = (x + m) / 2, r = (m + z) / 2;
    const d = `M${x},${a} C${l},${a} ${l},${b} ${m},${b} S${r},${c} ${z},${c}
      v${h} C${r},${c+h} ${r},${b+h} ${m},${b+h} S${l},${a+h} ${x},${a+h} Z`;
    const path = svgEl('path', { d, class: 'flow-link', fill: colors[row.values[0]] || 'var(--amber)' });
    row.item = bind(path, row.values.map(name).join(' → '), [row], row.values[2], true);
    svg.appendChild(path);
  }
  content.append(titles, board, footer);
  if (traced) pinned = grouped.get(category(traced.gender, traced.admission_type_id, traced.cluster).join('/'))?.item;
  show(pinned);
  return id => { pinned = clusters.get(id); show(pinned); };
}

function clusterRates(content, rows) {
  const sum = field => rows.reduce((n, row) => n + row[field], 0);
  const mean = sum('events') / sum('eligible_encounters');
  const limit = 0.2;
  const x = n => 55 + 229 * n / limit;
  const svg = labPlot('Tái nhập dưới 30 ngày theo cụm', 49 + rows.length * 27);
  svg.append(plotText(2, 13, 'Cụm', 'start'), plotText(328, 13, 'Tỷ lệ'), plotText(420, 13, 'KTC 95%'));
  const bottom = 23 + rows.length * 27;
  for (const value of [0, limit / 2, limit]) {
    svg.append(plotLine(x(value), 21, x(value), bottom), plotText(x(value), bottom + 16, percent(value, 0)));
  }
  rows.forEach((row, i) => {
    const y = 36 + i * 27;
    const group = svgEl('g', { class: 'rate-bar', 'data-cluster': row.cluster });
    const hint = svgEl('title');
    hint.textContent = format(row.events, 0) + ' ca / ' + format(row.eligible_encounters, 0) + ' lượt đủ điều kiện';
    const ci = row.lower_95 != null && row.upper_95 != null;
    group.append(hint, plotText(16, y + 4, row.cluster),
      svgEl('rect', { x: x(0), y: y - 6, height: 12, width: x(row.risk) - x(0), rx: 3 }),
      plotText(328, y + 4, percent(row.risk, 2)),
      plotText(420, y + 4, ci ? percent(row.lower_95, 2) + '–' + percent(row.upper_95, 2) : '—'));
    svg.appendChild(group);
  });
  svg.appendChild(plotLine(x(mean), 17, x(mean), bottom, 'cut-line'));
  content.append(svg, el('small', 'Nét đứt · Trung bình ' + percent(mean, 2) + ' trên ' +
    format(sum('eligible_encounters'), 0) + ' lượt đủ điều kiện'));
}

function clusterEvidence(panel, score, current, state, mainK, reset, selectCluster, traced) {
  const content = el('div', undefined, 'mini-evidence');
  let active, selectFlow;
  function highlight(id, pin) {
    active = id;
    if (pin) selectFlow?.(id);
    content.querySelectorAll('[data-cluster]').forEach(node =>
      node.classList.toggle('is-active', Number(node.dataset.cluster) === id));
  }
  function draw() {
    const tabs = labSwitch([['flow', 'Dòng chảy cụm (Sankey)'], ['rates', 'Tái nhập <30 ngày'], ['nmi', 'NMI']],
      state.view, key => { state.view = key; draw(); });
    panel.replaceChildren(tabs, content);
    content.replaceChildren();
    selectFlow = null;
    if (state.view === 'flow') {
      if (score.profile?.flows?.length) selectFlow = clusterFlow(content, score.profile.flows, current.fields.includes('gender'), selectCluster, traced);
      else content.appendChild(el('p', 'Chưa có bảng đếm dòng chảy cho cấu hình này.', 'helper'));
    } else if (state.view === 'nmi' && Object.keys(score.nmi || {}).length) {
      const fields = { gender: 'Giới tính', race: 'Chủng tộc', admission_type_id: 'Hình thức vào viện', admission_source_id: 'Nguồn tiếp nhận' };
      renderHorizontalBars(content, Object.entries(score.nmi).map(([key, value]) =>
        ({ label: fields[key] || key, value, display: formatFixed(value, 4), tone: 'teal' })), 1, 0);
      content.appendChild(el('small', 'NMI · Tập phát triển · Thang 0–1'));
    } else if (state.view === 'rates' && score.rates?.development?.length) {
      const splits = [['development', 'Phát triển'], ['test', 'Kiểm thử']].filter(([key]) => score.rates[key]?.length);
      content.appendChild(labSwitch(splits, state.split, key => { state.split = key; draw(); }));
      clusterRates(content, score.rates[state.split]);
    } else {
      const metric = state.view === 'nmi' ? 'NMI' : 'tỷ lệ tái nhập';
      const link = el('button', 'Về log1p · K = ' + mainK, 'secondary sample-button');
      link.addEventListener('click', reset);
      content.append(el('p', 'Chưa có ' + metric + ' cho cấu hình này.', 'helper'), link);
    }
    highlight(active);
  }
  draw();
  return highlight;
}

function renderClusteringLab(target) {
  const data = studyData();
  const labData = data.explorer?.clustering;
  if (!labData) {
    target.appendChild(el('div', 'Chưa có báo cáo K-Medoids.', 'helper-banner'));
    return;
  }
  const { config, variants } = labData;
  const total = data.cohort_flow.find(r => r.split === 'development' && r.cohort === 'LOS_and_clustering')?.encounters;
  const controls = labControls('lab-clusters');
  const variant = labChoice('Biến thể đầu vào', Object.keys(clusterVariants).filter(v => variants[v]).map(v => [v, clusterVariants[v]]));
  variant.name = 'variant';
  const k = labChoice('Số cụm K', []);
  k.name = 'k';
  const compare = el('input');
  compare.type = 'checkbox';
  const toggle = el('label', undefined, 'compare-check');
  toggle.append(compare, 'So sánh log1p và Gốc');
  controls.append(variant, k, toggle);
  const grid = el('div', undefined, 'lab-dashboard');
  target.append(controls, grid);

  const state = { view: 'flow', split: 'development' };
  const mainK = variants.log1p.selected;
  function draw() {
    state.split = 'development';
    const current = variants[variant.value];
    const score = current.scores.find(row => row.k === Number(k.value));
    const profile = score.profile;
    const rows = profile?.rows;
    const evaluation = current.evaluation_size || config.evaluation_size;
    const threshold = config.minimum_mean_ari;
    const main = labSheet('Độ tách biệt và ổn định');
    const ablation = current.scores.length === 1;
    const base = variants.log1p.scores.find(r => r.k === score.k);
    const criteria = 'ARI ≥ ' + formatFixed(threshold, 2) + ' và cụm nhỏ nhất ≥ ' + percent(config.minimum_cluster_fraction);
    const conclusion = ablation
      ? 'So với đầy đủ log1p cùng K · Δ Silhouette ' + scoreDelta(score.silhouette_mean, base.silhouette_mean) +
        ' · Δ ARI ' + scoreDelta(score.ari_mean, base.ari_mean)
      : current.fallback ? 'Không K nào đạt cả hai tiêu chí · Chọn dự phòng K = ' + current.selected + ' theo Silhouette.'
      : score.k === current.selected ? 'Silhouette cao nhất trong các K có ' + criteria
      : (meetsClusterCriteria(score, config) ? 'Đạt' : 'Không đạt đủ') + ' hai tiêu chí · K được chọn = ' + current.selected;
    document.getElementById('lab-description').textContent = trace && variant.value === 'log1p' && score.k === mainK
      ? traceTitle() + ' → Cụm ' + trace.cluster + ' · ' + humanFeatureValue('age', trace.admission.age) + ' · ' + shortAdmission(trace.admission.admission_type_id)
      : 'K = ' + score.k + ' · ' + conclusion;
    const legend = labLegend(ablation ? [['Đầy đủ · log1p', 'var(--blue)'], ['Bỏ biến', 'var(--teal)']]
      : [['Silhouette', 'var(--amber)'], ['ARI', 'var(--teal)']]);
    legend.appendChild(el('span', 'Ngưỡng ARI ' + formatFixed(threshold, 2), 'dash-key'));
    const paired = !compare.disabled && compare.checked;
    main.append(legend, ablation ? clusterComparison(variant.value, score, base, config)
      : clusterLines(variants, variant.value, score, config, paired, changeVariant),
      labNumbers([['Silhouette', formatFixed(score.silhouette_mean, 4)], ['ARI', formatFixed(score.ari_mean, 4)],
        ['Cụm nhỏ nhất', percent(score.min_cluster_fraction, 2)], ['Mẫu đánh giá', format(evaluation, 0)]]));
    const comparison = variant.value === 'log1p' ? 'Gốc' : 'log1p';
    if (paired || ablation) main.appendChild(el('small', paired ? 'Nét đứt · ' + comparison : 'Chỉ đo K = ' + score.k));
    const deployed = variant.value === 'log1p' && score.k === mainK;
    const tracked = trace && deployed ? { ...trace.admission, cluster: trace.cluster } : null;
    const panel = labSheet('Hồ sơ cụm', 'Phát triển · ' + countLabel(total) + ' lượt');
    if (trace && !deployed) panel.appendChild(caseButton('Về cụm của ca · log1p K = ' + mainK, () => changeVariant('log1p', mainK)));
    const evidence = labSheet();
    evidence.classList.add('wide-evidence');
    let choose;
    const highlight = clusterEvidence(evidence, score, current, state, mainK, () => changeVariant('log1p', mainK),
      id => choose?.(id), tracked);
    if (rows?.length === score.k && rows.reduce((n, r) => n + r.encounters, 0) === total) {
      choose = clusterCards(panel, rows, total, highlight, tracked?.cluster);
    } else {
      panel.appendChild(el('p', 'Chưa có hồ sơ đã xác minh cho K này.', 'helper'));
    }
    const details = labDetails('Chi tiết phương pháp & lưu ý',
      'K-Medoids · Khoảng cách Gower · ' + current.fields.length + ' thuộc tính lúc nhập viện. Log1p biến đổi số lần ngoại trú, cấp cứu và nội trú. Gốc giữ nguyên số đếm.',
      'Silhouette đo độ tách biệt. ARI đo độ ổn định giữa các cặp của ' + (current.seeds || config.seeds).length + ' seed (' + (current.seeds || config.seeds).join(', ') + ') trên cùng mẫu phát triển. Độ lệch chuẩn Silhouette của K đang xem là ' + formatFixed(score.silhouette_std, 4) + '.',
      'Chọn Silhouette cao nhất trong các K có ' + criteria + '. Nếu không có K đạt, chọn theo Silhouette. Các biến thể bỏ biến chỉ đo ở K đã chọn của log1p.',
      'Dòng chảy dùng lượt phát triển. Khác gồm các hình thức ngoài ba nhóm đông nhất, hoặc giới tính chưa xác định. Theo dấu dùng cấu hình web log1p và chỉ dùng biến nhập viện.',
      'Tái nhập <30 ngày tính trên các lượt đủ điều kiện sau khi loại ' + (labData.excluded_discharges?.length || '') +
        ' mã ra viện do tử vong hoặc chăm sóc cuối đời. KTC 95% lấy từ báo cáo bootstrap.',
      'Thẻ cụm hiển thị số lượt, tỷ trọng, các giá trị phổ biến nhất và số lần sử dụng dịch vụ trung bình. Một bệnh nhân có thể thuộc nhiều cụm qua các lượt khác nhau. Nhãn bắt đầu từ 0 và không xếp hạng rủi ro.',
      'NMI đo mức liên hệ giữa nhãn cụm và từng thuộc tính trên tập phát triển. Có thể đo cả thuộc tính đã bỏ khỏi đầu vào. Tỷ lệ tái nhập tính trên các lượt đủ điều kiện theo từng cụm. Cấu trúc ổn định không đảm bảo phân tách rủi ro lâm sàng.');
    if (profile) details.appendChild(el('p', (profile.published ? 'Hồ sơ báo cáo gốc' : 'Hồ sơ tái lập bằng K-Medoids') + ' · Seed đại diện ' + profile.seed + '.', 'helper'));
    grid.replaceChildren(main, panel, evidence, details);
  }
  function changeVariant(key, chosen) {
    variant.value = key;
    const current = variants[key];
    k.replaceChildren(...current.scores.map(row => new Option('K = ' + row.k, row.k)));
    k.value = String(chosen ?? current.selected ?? current.scores[0].k);
    k.disabled = current.scores.length === 1;
    compare.disabled = k.disabled || !variants.raw || !variants.log1p;
    toggle.hidden = compare.disabled;
    draw();
  }
  variant.addEventListener('change', () => changeVariant(variant.value));
  k.addEventListener('change', draw);
  compare.addEventListener('change', draw);
  changeVariant(variant.value);
}

const ruleLevels = { icd3: 'Mã ICD-9 ba chữ số', group: 'Nhóm bệnh' };

const shortGroupNames = { Circulatory: 'Tim mạch', Diabetes: 'Đái tháo đường', Respiratory: 'Hô hấp',
  Genitourinary: 'Tiết niệu', Digestive: 'Tiêu hóa', Musculoskeletal: 'Cơ xương', Injury: 'Chấn thương' };

function ruleLabel(rule, names = groupNames) {
  const side = items => items.split('|').map(item => names[item] || item).join(' + ');
  return side(rule.antecedent) + ' → ' + side(rule.consequent);
}

async function explainGrouping(panel, rule) {
  const codes = [...rule.antecedent.split('|'), ...rule.consequent.split('|')];
  try {
    const mapped = await api('/api/rules', { codes, level: 'group' });
    if (mapped.basket.length === 1 && mapped.mapping.every(item => item.group === mapped.basket[0])) {
      const group = groupNames[mapped.basket[0]] || mapped.basket[0];
      panel.appendChild(el('p', `Ví dụ từ luật đã chốt ${ruleLabel(rule)}. Các mã này cùng thuộc nhóm “${group}”. Sau khi gộp, giỏ chỉ giữ một mục nên cặp này không còn tạo được luật giữa hai nhóm.`, 'plain-note'));
    }
  } catch {
    panel.appendChild(el('p', 'Chưa tra được ánh xạ nhóm của luật ví dụ.', 'helper'));
  }
}


function labSlider(form, key, label, min, max, initial, suffix, display = n => format(n, 2) + suffix) {
  const wrapper = el('label');
  const head = el('span', undefined, 'slider-header');
  const value = el('strong');
  const slider = el('input', undefined, 'threshold-slider');
  Object.assign(slider, { type: 'range', name: key, min, max, step: 0.01, defaultValue: initial });
  slider.setAttribute('aria-label', label);
  function update() {
    value.textContent = display(slider.valueAsNumber);
    slider.setAttribute('aria-valuetext', value.textContent);
    slider.style.setProperty('--progress', (slider.valueAsNumber - min) / (max - min) * 100 + '%');
  }
  head.append(label, value);
  wrapper.append(head, slider);
  form.appendChild(wrapper);
  slider.addEventListener('input', update);
  update();
  return slider;
}

function ruleScatter(candidates, selectRule, restore) {
  const svg = labPlot('Support và Confidence theo luật. Kích thước theo Lift.', 223);
  const y = value => 184 - value * 164;
  const left = 53, width = 411;
  const ticks = [];
  for (let i = 0; i <= 4; i++) {
    const cy = y(i / 4);
    svg.append(plotLine(left, cy, left + width, cy), plotText(left - 6, cy + 4, i * 25 + '%', 'end'));
    const tick = plotText(left + width * i / 4, 201, '');
    ticks.push(tick);
    svg.appendChild(tick);
  }
  svg.append(plotText(left, 12, 'Confidence', 'start'), plotText(260, 220, 'Support'));
  const accepted = svgEl('rect', { fill: 'var(--teal)', opacity: 0.065, y: y(1) });
  const vertical = plotLine(0, y(1), 0, y(0), 'cut-line');
  const horizontal = plotLine(left, 0, left + width, 0, 'cut-line');
  svg.append(accepted, vertical, horizontal);
  const maxSupport = Math.max(...candidates.map(r => r.support * 100));
  const dots = candidates.map((rule, i) => {
    const dot = svgEl('circle', { cy: y(rule.confidence), r: 3 + 2.5 * Math.sqrt(rule.lift),
      class: 'bubble ' + rule.level, 'data-rule': i });
    plotAction(dot, ruleLabel(rule) + ' · ' + percent(rule.support, 3) + ' · ' + percent(rule.confidence, 3) +
      ' · Lift ' + formatFixed(rule.lift, 4), () => selectRule(i, true), () => selectRule(i), restore);
    svg.appendChild(dot);
    return dot;
  });
  function update(support, confidence, passing) {
    const end = Math.max(5, Math.ceil(maxSupport / 5) * 5, support);
    const x = pct => left + width * pct / end;
    ticks.forEach((tick, i) => tick.textContent = format(end * i / 4, 1) + '%');
    for (const attr of ['x1', 'x2']) vertical.setAttribute(attr, x(support));
    for (const attr of ['y1', 'y2']) horizontal.setAttribute(attr, y(confidence / 100));
    accepted.setAttribute('x', x(support));
    accepted.setAttribute('width', x(end) - x(support));
    accepted.setAttribute('height', y(confidence / 100) - y(1));
    dots.forEach((dot, i) => {
      dot.setAttribute('cx', x(candidates[i].support * 100));
      dot.classList.toggle('passed', passing.has(candidates[i]));
    });
  }
  return { svg, update, dots };
}

function ruleInspector(levels, panel, plot, controls, lower, resetThresholds) {
  const candidates = Object.keys(ruleLevels).flatMap(level =>
    levels[level].candidates.map(row => ({ ...row, level }))).sort((a, b) => b.lift - a.lift || b.confidence - a.confidence);
  const pick = labChoice('Chọn luật ứng viên', candidates.map((row, i) => [i, ruleLabel(row, shortGroupNames)]));
  const detail = el('div', undefined, 'rule-reading');
  panel.append(pick, detail);
  const { support, confidence, lift } = controls.elements;
  const thresholds = [support, confidence, lift];
  const metrics = ['Support', 'Confidence', 'Lift'];
  const values = row => [percent(row.support, 3), percent(row.confidence, 3), formatFixed(row.lift, 4)];
  const checks = row => [row.support * 100 >= support.valueAsNumber,
    row.confidence * 100 >= confidence.valueAsNumber, row.lift > lift.valueAsNumber];
  let pinned = 0;
  let level = 'icd3';
  let original;
  let passing;
  const chart = ruleScatter(candidates, show, () => show(pinned));
  const legend = labLegend([['ICD-9', 'var(--teal)'], ['Nhóm bệnh', 'var(--amber)']]);
  plot.append(legend, chart.svg,
    el('small', 'Cỡ chấm theo Lift · Chấm đặc đạt cả ba ngưỡng'));
  const list = el('div', undefined, 'rule-list');
  const footer = el('div', undefined, 'rule-footer');
  const reset = el('button', 'Ngưỡng gốc', 'secondary sample-button');
  reset.type = 'button';
  reset.addEventListener('click', resetThresholds);
  footer.append(el('small', 'Đang lọc trên tập phát triển · Kiểm thử chỉ ở ngưỡng gốc'), reset);

  function show(index, pin = false) {
    const row = candidates[index];
    if (pin) {
      pinned = index;
      if (!original && level !== row.level) {
        level = row.level;
        renderList();
      }
    }
    pick.value = String(index);
    chart.dots.forEach((dot, i) => dot.classList.toggle('selected', index === i));
    if (!original) {
      for (const item of list.querySelectorAll('button')) {
        const active = Number(item.dataset.rule) === index;
        item.setAttribute('aria-pressed', String(active));
        if (pin && active) {
          const y = item.offsetTop;
          if (y < list.scrollTop || y + item.offsetHeight > list.scrollTop + list.clientHeight)
            list.scrollTop = y - (list.clientHeight - item.offsetHeight) / 2;
        }
      }
    }
    const name = items => items.split('|').map(code => describeIcdCode(code)).join(' + ');
    const numbers = values(row);
    const stats = labNumbers(metrics.map((label, i) => [label, numbers[i]]));
    const passed = checks(row);
    passed.forEach((ok, i) => {
      stats.children[i].appendChild(el('span', ok ? '✓ Đạt' : '✕ Trượt', ok ? 'filter-pass' : 'filter-fail'));
    });
    detail.replaceChildren(
      el('strong', row.level === 'group' ? ruleLabel(row) : name(row.antecedent) + ' → ' + name(row.consequent)),
      el('small', format(row.support_count, 0) + ' / ' + format(levels[row.level].summary.eligible_transactions, 0) + ' giỏ phát triển'),
      stats
    );
  }

  function renderList() {
    const tabs = Object.keys(ruleLevels).map(key => {
      const count = passing.filter(r => r.level === key).length;
      const label = key === 'icd3' ? 'Mã ICD-9' : ruleLevels[key];
      return [key, label + ' (' + count + '/' + levels[key].candidates.length + ')'];
    });
    const switcher = labSwitch(tabs, level, key => {
      level = key;
      const first = passing.find(row => row.level === level);
      renderList();
      if (first) show(candidates.indexOf(first), true);
    });
    const rows = passing.filter(row => row.level === level);
    const head = el('div', undefined, 'rule-cols');
    for (const title of ['Luật', 'Support', 'Confidence', 'Lift ↓']) head.appendChild(el('span', title));
    list.replaceChildren();
    for (const row of rows) {
      const item = el('button', undefined, 'rule-cols');
      const index = candidates.indexOf(row);
      item.type = 'button';
      item.dataset.rule = index;
      item.setAttribute('aria-pressed', String(index === pinned));
      item.append(el('strong', ruleLabel(row, shortGroupNames)), ...values(row).map(value => el('span', value)));
      item.title = ruleLabel(row);
      item.addEventListener('click', () => show(index, true));
      list.appendChild(item);
    }
    if (!rows.length) {
      const all = levels[level].candidates;
      const maxima = {};
      for (const key of ['support', 'confidence', 'lift']) maxima[key] = Math.max(...all.map(row => row[key]));
      list.append(el('strong', 'Không có luật đạt cả ba ngưỡng.'));
      if (all.length) {
        const numbers = values(maxima);
        list.appendChild(el('small', 'Thử hạ ngưỡng. Tối đa từng chỉ số · ' +
          metrics.map((label, i) => label + ' ' + numbers[i]).join(' · ')));
      }
    }
    lower.replaceChildren(el('h2', 'Luật đạt cấu hình hiện tại · Phát triển'), switcher, head, list, footer);
  }

  function filter() {
    original = thresholds.every(input => input.valueAsNumber === Number(input.defaultValue));
    passing = candidates.filter(row => checks(row).every(Boolean));
    chart.update(support.valueAsNumber, confidence.valueAsNumber, new Set(passing));
    Object.keys(ruleLevels).forEach((key, i) => {
      const label = key === 'icd3' ? 'ICD-9' : ruleLevels[key];
      legend.children[i].textContent = label + (original ? ' · ' + passing.filter(row => row.level === key).length + ' luật đạt' : '');
    });
    if (original) {
      frozenPanel(lower, levels.icd3);
      level = 'icd3';
      const first = passing.find(row => row.level === level);
      if (first) pinned = candidates.indexOf(first);
    } else {
      renderList();
    }
    show(pinned);
  }
  pick.addEventListener('change', () => show(Number(pick.value), true));
  controls.addEventListener('input', filter);
  filter();
  return { candidates, passes: row => passing.includes(row), select: row => show(candidates.indexOf(row), true) };
}

function frozenPanel(panel, level) {
  panel.replaceChildren(el('h2', 'Luật đã chốt · ICD-9'));
  const test = level.frozen[0];
  if (!test) return;
  const original = level.candidates.find(r => r.antecedent === test.antecedent && r.consequent === test.consequent);
  const names = { '411': 'Thiếu máu cơ tim cấp và bán cấp khác', '414': 'Bệnh tim thiếu máu cục bộ mạn tính' };
  const path = el('div', undefined, 'rule-arrow');
  for (const code of [test.antecedent, test.consequent]) {
    if (path.childElementCount) path.appendChild(el('span', '→'));
    const box = el('div');
    box.append(el('strong', code), el('span', names[code] || describeIcdCode(code)));
    path.appendChild(box);
  }
  panel.appendChild(path);
  const pair = el('div', undefined, 'frozen-pair');
  for (const [title, row, total] of [['Phát triển', original, level.summary.eligible_transactions], ['Kiểm thử · Đã khóa', test, level.test_total]]) {
    if (!row) continue;
    const box = el('div');
    box.append(el('strong', title), el('small', format(row.support_count, 0) + ' / ' + format(total, 0) + ' giỏ'));
    for (const [label, value] of [['Support', percent(row.support, 3)], ['Confidence', percent(row.confidence, 3)], ['Lift', formatFixed(row.lift, 4)]]) {
      const line = el('div');
      line.append(label, el('b', value));
      box.appendChild(line);
    }
    pair.appendChild(box);
  }
  panel.appendChild(pair);
}

function groupNetwork(pairs, counts, inspector, controls) {
  const box = el('div', undefined, 'group-network');
  const svg = labPlot('Các cặp nhóm bệnh trong tập phát triển', 183);
  const footer = el('div', undefined, 'network-reading');
  const status = el('small');
  const hint = el('small');
  footer.append(status, hint);
  box.append(svg, footer);
  const edges = [];
  const label = key => shortGroupNames[key] || key;
  for (const row of inspector.candidates) {
    const { antecedent: a, consequent: b, support_count: n } = row;
    if (row.level !== 'group' || a.includes('|') || b.includes('|') || a >= b) continue;
    const pair = pairs.find(p => p.group_a === a && p.group_b === b || p.group_a === b && p.group_b === a);
    const union = pair?.union ?? (counts?.[a] + counts?.[b] - n);
    if (!union || pair && pair.intersection !== n) continue;
    const reverse = inspector.candidates.find(r => r.level === 'group' && r.antecedent === b && r.consequent === a);
    edges.push({ a, b, n, j: n / union, rules: [row, reverse].filter(Boolean).sort((x, y) => y.confidence - x.confidence) });
  }
  if (!edges.length) return el('small', 'Chưa có cặp đủ số liệu.');
  const incident = (edge, name) => edge.a === name || edge.b === name;
  const groups = [...new Set(edges.flatMap(e => [e.a, e.b]))];
  const degree = name => edges.filter(e => incident(e, name)).length;
  groups.sort((a, b) => degree(b) - degree(a));
  const topSize = Math.ceil((groups.length - 2) / 2);
  if (topSize > 1) groups.splice(2 + Math.floor(topSize / 2), 0, groups.splice(2, 1)[0]);
  const positions = new Map();
  const max = Math.max(...edges.map(e => e.j));
  let selected;
  const nodes = groups.map((name, index) => {
    const hub = index < 2;
    const top = index - 2 < topSize;
    const count = top ? topSize : groups.length - 2 - topSize;
    const column = index - 2 - (top ? 0 : topSize);
    const x = hub ? 145 + index * 190 : 240 + (column - (count - 1) / 2) * 330 / Math.max(1, count - 1);
    const y = hub ? 91 : top ? 20 : 163;
    positions.set(name, { x, y });
    const node = svgEl('g', { class: 'network-node', 'data-group': name, transform: 'translate(' + x + ' ' + y + ')' });
    const width = Math.max(86, label(name).length * 7.6 + 16);
    node.append(svgEl('rect', { x: -width / 2, y: -15, width, height: 30, rx: 15 }), plotText(0, 5, label(name)));
    plotAction(node, groupNames[name] || name, () => {
      selected = selected === name ? null : name;
      refresh();
    });
    return node;
  });
  for (const edge of edges) {
    const { a, b, n, j } = edge;
    const start = positions.get(a), end = positions.get(b);
    const link = svgEl('g', { class: 'network-edge', 'data-pair': a + '|' + b });
    const coords = [start.x, start.y, end.x, end.y];
    const line = plotLine(...coords, 'network-line');
    line.setAttribute('stroke-width', 1 + 8 * j / max);
    link.append(line, plotLine(...coords, 'network-hit'));
    const title = label(a) + ' × ' + label(b) + ' · J = ' + formatFixed(j, 4) + ' · ' + countLabel(n) + ' lượt';
    const detail = () => { hint.textContent = title; };
    plotAction(link, title, () => {
      inspector.select(edge.passing[0] || edge.rules[0]);
      detail();
    }, detail, refresh);
    edge.link = link;
    svg.appendChild(link);
  }
  svg.append(...nodes);
  function refresh() {
    const related = new Set();
    let total = 0, passed = 0;
    for (const edge of edges) {
      edge.passing = edge.rules.filter(inspector.passes);
      const match = !selected || incident(edge, selected);
      if (match) {
        total++;
        if (edge.passing.length) passed++;
        related.add(edge.a);
        related.add(edge.b);
      }
      edge.link.classList.toggle('muted', !match);
      edge.link.classList.toggle('focused', !!selected && match);
      edge.link.classList.toggle('passing', !!edge.passing.length);
    }
    nodes.forEach((node, i) => {
      node.classList.toggle('muted', !related.has(groups[i]));
      node.setAttribute('aria-pressed', String(groups[i] === selected));
    });
    status.textContent = (selected ? label(selected) + ' · ' : '') + passed + '/' + total + ' cặp có luật đạt';
    hint.textContent = 'Độ dày theo Jaccard · Xanh lá khi đạt ít nhất một chiều';
  }
  controls.addEventListener('input', refresh);
  refresh();
  return box;
}

function jaccardPanel(pairs, counts, inspector, controls) {
  const panel = labSheet();
  const head = el('div', undefined, 'network-head');
  const network = groupNetwork(pairs, counts, inspector, controls);
  const matrix = el('div');
  const toggle = labSwitch([['matrix', 'Ma trận'], ['network', 'Mạng lưới']], 'matrix', key => {
    for (const button of toggle.children) button.setAttribute('aria-pressed', String(button.dataset.key === key));
    matrix.hidden = key !== 'matrix';
    network.hidden = !matrix.hidden;
  });
  network.hidden = true;
  head.append(el('h2', 'Jaccard · Nhóm bệnh'), toggle);
  panel.append(head, matrix, network);
  const labels = shortGroupNames;
  const groups = [...new Set(pairs.flatMap(p => [p.group_a, p.group_b]))];
  const heat = el('div', undefined, 'jaccard-grid');
  heat.style.setProperty('--groups', groups.length);
  const reading = el('div', undefined, 'jaccard-reading');
  const max = Math.max(...pairs.map(p => p.jaccard_similarity));
  let pinned = pairs[0];
  function display(pair) {
    const cells = heat.querySelectorAll('button');
    cells.forEach(cell => cell.classList.toggle('chosen', pairs[cell.dataset.index] === pair));
    reading.replaceChildren(el('strong', (labels[pair.group_a] || pair.group_a) + ' × ' + (labels[pair.group_b] || pair.group_b)),
      el('small', format(pair.intersection, 0) + ' / ' + format(pair.union, 0) + ' · J = ' + formatFixed(pair.jaccard_similarity, 4)));
  }
  heat.appendChild(el('span'));
  groups.forEach((group, i) => heat.appendChild(el('span', i + 1)));
  groups.forEach((group, i) => {
    heat.appendChild(el('span', (i + 1) + ' ' + (labels[group] || group), 'heat-name'));
    for (const other of groups) {
      const pair = pairs.find(p => (p.group_a === group && p.group_b === other) || (p.group_b === group && p.group_a === other));
      if (!pair) {
        heat.appendChild(el('span', group === other ? '–' : '', 'empty-cell'));
        continue;
      }
      const cell = el('button');
      cell.type = 'button';
      cell.dataset.index = pairs.indexOf(pair);
      cell.style.backgroundColor = 'rgba(24,113,101,' + pair.jaccard_similarity / max + ')';
      cell.title = [groupNames[group], groupNames[other], formatFixed(pair.jaccard_similarity, 4)].join(' · ');
      cell.setAttribute('aria-label', cell.title);
      cell.addEventListener('pointerenter', () => display(pair));
      cell.addEventListener('pointerleave', () => display(pinned));
      cell.addEventListener('focus', () => display(pair));
      cell.addEventListener('blur', () => display(pinned));
      cell.addEventListener('click', () => { pinned = pair; display(pair); });
      heat.appendChild(cell);
    }
  });
  display(pinned);
  matrix.append(el('small', 'Phát triển · Độc lập với ngưỡng lọc luật'), heat, reading);
  return panel;
}

function renderAssociationLab(target) {
  const data = studyData();
  const levels = data.explorer?.association;
  if (!levels?.icd3 || !levels?.group) {
    target.appendChild(el('div', 'Chưa có đủ bảng ứng viên cho hai cấp chẩn đoán.', 'helper-banner'));
    return;
  }
  const thresholds = Object.values(levels).map(level => level.summary.thresholds);
  const floor = Math.max(...thresholds.map(t => t.min_support)) * 100;
  const controls = labControls('lab-rules');
  const maxLift = Math.max(...Object.values(levels).flatMap(level => level.candidates.map(row => row.lift)));
  labSlider(controls, 'support', 'Support ≥', floor, 100, floor, '%');
  labSlider(controls, 'confidence', 'Confidence ≥', 0, 100, 100 * thresholds[0].min_confidence, '%');
  labSlider(controls, 'lift', 'Lift >', 0, Math.ceil(maxLift), thresholds[0].min_lift, '');
  const reset = el('button', 'Ngưỡng gốc', 'secondary sample-button');
  reset.type = 'button';
  function resetThresholds() {
    controls.reset();
    controls.querySelectorAll('input').forEach(input => input.dispatchEvent(new Event('input')));
    controls.dispatchEvent(new Event('input'));
  }
  reset.addEventListener('click', resetThresholds);
  controls.appendChild(reset);
  const grid = el('div', undefined, 'lab-dashboard');
  const plot = labSheet('Support × Confidence');
  const panel = labSheet('Chi tiết luật · Phát triển');
  const lower = labSheet();
  const inspector = ruleInspector(levels, panel, plot, controls, lower, resetThresholds);
  grid.append(plot, panel, lower);
  const pairs = data.explorer.jaccard || data.jaccard_pairs;
  if (pairs?.length) grid.appendChild(jaccardPanel(pairs, levels.group.counts, inspector, controls));
  const summary = Object.entries(ruleLevels).map(([key, label]) => {
    const level = levels[key];
    return label + ' · ' + format(level.summary.eligible_transactions, 0) + ' giỏ phát triển hợp lệ, ' +
      format(level.summary.empty_transactions, 0) + ' giỏ rỗng.';
  });
  const groups = levels.group.candidates;
  const details = labDetails('Chi tiết phương pháp',
    'Luật phản ánh đồng xuất hiện, không chứng minh quan hệ nhân quả.',
    'Mạng lưới dùng các cặp nhóm bệnh có trong FP-Growth tập phát triển. Độ dày theo Jaccard, tính từ số lượt giao và hợp. Màu xanh lá cần ít nhất một chiều đạt cả ba ngưỡng. Bấm cạnh để xem chiều đạt có Confidence cao nhất, hoặc chiều cao nhất nếu cả hai trượt. Luật ba nhóm không được tách thành cặp.',
    'Bộ lọc dùng các ứng viên FP-Growth có Support từ ' + format(floor) + '% trên tập phát triển. Các chấm trùng hoặc gần nhau có thể chọn riêng trong danh sách. So sánh dùng số liệu trước khi làm tròn.',
    'Support là tỷ lệ giỏ chứa A và B. Confidence là tỷ lệ có B trong các giỏ chứa A. Lift bằng Confidence chia cho tỷ lệ xuất hiện của B.',
    'Mỗi lượt có tối đa ba mã. ICD-9 giữ phần nguyên của mã bắt đầu bằng chữ số. Khi gộp nhóm, loại Other và Missing, bỏ mục trùng và loại giỏ rỗng. Mẫu số và tần suất nền vì vậy có thể thay đổi.',
    ...summary);
  if (groups.length) details.appendChild(el('p', 'Trong các ứng viên cấp nhóm, Confidence tối đa ' +
    percent(Math.max(...groups.map(row => row.confidence)), 2) + ', Lift tối đa ' +
    formatFixed(Math.max(...groups.map(row => row.lift)), 4) + '.', 'helper'));
  const example = levels.icd3.candidates.find(row => row.support >= thresholds[0].min_support &&
    row.confidence >= thresholds[0].min_confidence && row.lift > thresholds[0].min_lift);
  if (example) explainGrouping(details, example);
  if (pairs?.length) details.appendChild(el('p', 'Jaccard = số giỏ chứa cả hai nhóm / số giỏ chứa ít nhất một nhóm. Hiển thị ' +
    pairs.length + ' cặp cao nhất trên tập phát triển trong ma trận. Ô trống là cặp ngoài bảng đã xuất, không phải giá trị 0.', 'helper'));
  grid.appendChild(details);
  target.append(controls, grid);
}

const demoNames = {
  catboost_depth7: 'CatBoost', catboost_depth5: 'CatBoost', decision_tree: 'Decision Tree',
  random_forest_balanced: 'Random Forest cân bằng', random_forest: 'Random Forest',
  lgbm_full: 'LightGBM', ridge_1: 'Ridge', dummy: 'Dummy', hgb_absolute_15: 'HistGradientBoosting'
};

function caseButton(text, action, cls = 'secondary sample-button') {
  const button = el('button', text, cls);
  button.type = 'button';
  button.addEventListener('click', action);
  return button;
}

function caseProfile(sample, cls, admission) {
  const card = el('div', undefined, 'case-profile');
  const facts = el('div');
  const prior = ['number_inpatient', 'number_emergency', 'number_outpatient'];
  const history = ['nội trú', 'cấp cứu', 'ngoại trú'].map((label, i) =>
    (admission?.[prior[i]] ?? (sample.history[i] === 2 ? '2+' : sample.history[i])) + ' ' + label);
  facts.append(el('strong', humanFeatureValue('age', sample.age) + ' · ' + shortAdmission(sample.admission)),
    el('small', '12 tháng trước · ' + history.join(' · ')));
  const answer = el('div', undefined, 'case-answer');
  answer.append(el('small', 'Thực tế'), el('strong', sample.actual + (cls ? '' : ' ngày')));
  card.append(facts, answer);
  return card;
}

function modelLabel(key, web) {
  const label = el('span', demoNames[key] || key, 'case-model');
  if (key === web) label.appendChild(el('b', 'Web'));
  return label;
}

function classDuel(data, sample, focus, select) {
  const group = el('div', undefined, 'duel-grid');
  data.models.forEach((key, i) => {
    const correct = sample.predictions[i] === sample.actual;
    const button = caseButton(undefined, () => select(key), 'duel-card');
    button.dataset.model = key;
    button.setAttribute('aria-pressed', String(key === focus));
    button.title = 'Xem ma trận của ' + demoNames[key];
    button.append(modelLabel(key, data.web), el('strong', sample.predictions[i]),
      el('span', correct ? '✓ Đúng' : '× Sai', correct ? 'case-good' : 'case-miss'));
    const score = sample.scores?.[i];
    if (score != null) {
      const meter = el('span', undefined, 'duel-score');
      const track = el('span');
      track.style.setProperty('--score', score * 100 + '%');
      meter.append(track, 'Điểm ' + percent(score, 1));
      meter.title = 'Điểm thô của lớp ' + sample.predictions[i] + ' · Chưa hiệu chỉnh';
      button.appendChild(meter);
    }
    group.appendChild(button);
  });
  return group;
}

function caseMatrix(data, sample, focus, choose) {
  const panel = labSheet('Ma trận · ' + demoNames[focus], countLabel(data.n) + ' lượt OOF · Bấm ô để xem ca');
  const grid = el('div', undefined, 'confusion-grid');
  const predicted = sample.predictions[data.models.indexOf(focus)];
  grid.append(el('span', 'Nhãn'), ...data.labels.map(label => el('strong', label)));
  data.matrices[focus].forEach((values, i) => {
    const actual = data.labels[i];
    const total = values.reduce((s, n) => s + n, 0);
    grid.appendChild(el('strong', actual));
    values.forEach((n, j) => {
      const guess = data.labels[j];
      const key = focus + ':' + i + ':' + j;
      const cell = caseButton(format(n, 0), () => choose(key), 'matrix-cell');
      cell.disabled = !data.pools[key]?.length;
      cell.dataset.pool = key;
      cell.setAttribute('aria-pressed', String(sample.actual === actual && predicted === guess));
      cell.title = 'Thực tế ' + actual + ' → đoán ' + guess + ' · ' + percent(n / total, 2);
      cell.setAttribute('aria-label', cell.title + ' · ' + format(n, 0) + ' lượt');
      cell.style.backgroundColor = 'rgba(' + (i === j ? '24,113,101,' : '212,136,48,') + (0.06 + 0.58 * n / total) + ')';
      grid.appendChild(cell);
    });
  });
  panel.appendChild(grid);
  return panel;
}

function caseThreshold(data, sample, state, choose) {
  const panel = labSheet('Cảnh báo <30 ngày · ' + demoNames[data.web]);
  const controls = labControls('eval-threshold');
  const slider = labSlider(controls, 'threshold', 'Ngưỡng cảnh báo', 0, data.curve.length - 1, state.step, '',
    i => percent(data.curve[i].threshold, 0));
  slider.step = 1;
  const first = data.curve[0].threshold, last = data.curve.at(-1).threshold;
  if (sample.probability >= first && sample.probability <= last) {
    const mark = el('span', undefined, 'case-probability');
    mark.style.left = (sample.probability - first) / (last - first) * 100 + '%';
    slider.parentElement.appendChild(mark);
  }
  const result = el('div', undefined, 'alert-result');
  result.setAttribute('aria-live', 'polite');
  const stats = el('div');
  const near = caseButton('Ca sát ngưỡng', () => choose('edge:' + data.curve[state.step].threshold));
  const row = el('div', undefined, 'case-head');
  row.append(el('small', 'Platt theo fold · ' + countLabel(data.n) + ' lượt OOF'), near);
  function update() {
    state.step = slider.valueAsNumber;
    const r = data.curve[state.step];
    const alert = sample.probability >= r.threshold;
    const early = sample.actual === '<30';
    const status = alert ? (early ? 'Cảnh báo đúng' : 'Cảnh báo nhầm') : (early ? 'Bỏ sót' : 'Không cảnh báo');
    const digits = Math.abs(sample.probability - r.threshold) < 0.00005 ? 5 : 2;
    result.replaceChildren(el('span', 'Ca này · Platt web ' + percent(sample.probability, digits)),
      el('strong', status, alert === early ? 'case-good' : 'case-miss'));
    stats.replaceChildren(labNumbers([['Cảnh báo', percent(r.flagged_rate)], ['Recall', percent(r.recall)], ['Precision', percent(r.precision)]]));
  }
  slider.addEventListener('input', update);
  panel.append(controls, result, row, stats);
  update();
  return panel;
}

function losDuel(data, sample, focus, select) {
  const plot = el('div', undefined, 'los-duel');
  const { actual, predictions } = sample;
  const max = Math.ceil(Math.max(...data.cases.map(r => Math.max(r.actual, ...r.predictions))));
  plot.style.setProperty('--actual', actual / max * 100 + '%');
  const nearest = Math.min(...predictions.map(p => Math.abs(p - actual)));
  const header = el('div', undefined, 'los-axis');
  header.append(el('span', 'Mô hình'), el('span', 'Dự báo (ngày)'), el('span', 'Chênh lệch'));
  plot.appendChild(header);
  data.models.forEach((key, i) => {
    const predicted = predictions[i];
    const delta = predicted - actual;
    const best = Math.abs(delta) === nearest;
    const line = caseButton(undefined, () => select(key), 'los-line');
    line.dataset.model = key;
    line.setAttribute('aria-pressed', String(focus === key));
    const rail = el('span', undefined, 'los-rail');
    const fill = el('span');
    fill.style.width = predicted / max * 100 + '%';
    rail.appendChild(fill);
    const label = modelLabel(key, data.web);
    const digits = delta !== 0 && Math.abs(delta) < 0.01 ? 4 : 2;
    const error = el('strong', (delta > 0 ? '+' : '') + formatFixed(delta, digits));
    if (best) {
      error.className = 'case-good';
      error.title = 'Gần thực tế nhất';
    }
    line.title = demoNames[key] + ' · ' + formatFixed(predicted, 4) + ' ngày';
    line.append(label, rail, el('b', formatFixed(predicted, digits)), error);
    plot.appendChild(line);
  });
  return plot;
}

function renderEvaluationLab(target) {
  const report = studyData().explorer?.evaluation;
  if (!report?.readmission?.cases?.length || !report?.los?.cases?.length) {
    target.appendChild(el('div', 'Chưa có mẫu dự đoán OOF.', 'helper-banner'));
    return;
  }
  const controls = labControls('lab-evaluation');
  const grid = el('div', undefined, 'lab-dashboard demo-grid');
  target.append(controls, grid);
  const tasks = labTasks;
  function start(task) {
    const data = report[task], cls = task === 'readmission';
    if (trace) scenarios.task = task;
    let focus = data.web, pool = trace ? 'trace' : cls ? 'split' : 'long', cursor = 0;
    const state = { step: Math.floor(data.curve?.length / 2) || 0 };
    const filters = cls ? [['split', 'Bất đồng'], ['miss', 'Web bỏ sót <30'], ['correct', 'Cùng đúng']]
      : [['close', 'Đoán sát nhất'], ['far', 'Sai xa nhất'], ['long', '8–14 ngày'], ['split', 'Lệch nhau nhất']];
    const taskSwitch = labSwitch(tasks, task, start);
    grid.classList.toggle('los-mode', !cls);
    const keyFor = key => key === 'close' || key === 'far' ? key + ':' + focus : key;
    function choose(key) {
      const next = keyFor(key);
      if (next === pool) return move(1);
      pool = next;
      cursor = 0;
      draw();
    }
    function move(step) {
      const size = data.pools[pool].length;
      cursor = (cursor + step + size) % size;
      draw();
    }
    function select(key) {
      if (focus === key) return;
      focus = key;
      draw();
    }
    function draw() {
      const pinned = pool === 'trace';
      const indices = data.pools[pool];
      const sample = pinned ? traceSample(task) : data.cases[indices[cursor]];
      const [mode, i, j] = pool.split(':');
      const label = filters.find(([key]) => key === mode)?.[1];
      const title = pinned ? traceTitle() + ' · Đang theo dấu' : label ? label + (i ? ' · ' + demoNames[i] : '')
        : mode === 'edge' ? 'Sát ngưỡng ' + percent(Number(i), 0)
        : demoNames[mode] + ' · ' + data.labels[i] + ' → ' + data.labels[j];
      const filterSwitch = labSwitch(filters, keyFor(mode) === pool ? mode : '', choose);
      controls.replaceChildren(taskSwitch, filterSwitch);
      const head = el('div', undefined, 'case-head');
      const pager = el('div', undefined, 'case-pager');
      if (pinned) {
        pager.appendChild(caseButton('Xem SHAP →', () => showLabSection('shap')));
      } else {
        const previous = caseButton('←', () => move(-1));
        previous.setAttribute('aria-label', 'Ca trước');
        pager.append(previous, el('span', (cursor + 1) + ' / ' + indices.length), caseButton('Đổi ca →', () => move(1)));
      }
      head.append(el('h2', title), pager);
      const main = labSheet();
      main.classList.add('case-stage');
      const profile = caseProfile(sample, cls, pinned ? trace.admission : null);
      if (!pinned && metadata.lab_live && report.pairs) {
        if (sample.trace != null) {
          const button = caseButton(trace ? 'Ghim ca này →' : 'Theo dấu lượt khám →', () => startTrace(sample.trace, 'clusters'));
          button.classList.add('follow-case');
          profile.firstChild.appendChild(button);
        } else {
          profile.firstChild.appendChild(el('small', 'Chỉ có OOF nằm viện'));
        }
      }
      main.append(head, profile);
      if (cls) {
        const correct = sample.predictions.filter(p => p === sample.actual).length;
        main.append(el('h2', 'So tài · ' + correct + '/' + data.models.length + ' mô hình đúng'),
          classDuel(data, sample, focus, select));
        grid.replaceChildren(main, caseMatrix(data, sample, focus, choose), caseThreshold(data, sample, state, choose));
      } else {
        const predicted = sample.predictions[data.models.indexOf(focus)];
        const delta = predicted - sample.actual;
        const reading = el('div', undefined, 'los-reading');
        reading.append(el('strong', demoNames[focus] + ' · ' + (delta === 0 ? 'Đúng số ngày' :
          (delta > 0 ? 'Dự báo thừa ' : 'Dự báo thiếu ') + formatFixed(Math.abs(delta), Math.abs(delta) < 0.01 ? 4 : 2) + ' ngày')),
          el('span', 'Vạch đứt · Thực tế ' + sample.actual + ' ngày'));
        main.append(losDuel(data, sample, focus, select), reading);
        grid.replaceChildren(main);
      }
    }
    draw();
    target.replaceChildren(controls, grid, labDetails('Cách đọc kết quả',
      cls ? 'Chọn thẻ để đổi ma trận. Hàng là thực tế, cột là dự đoán. Viền đậm đánh dấu ca này. NO là chưa ghi nhận tái nhập viện trong dữ liệu. Điểm trên thẻ là điểm thô của lớp được dự đoán, chưa hiệu chỉnh.'
        : 'Chọn mô hình để lọc ca sát nhất hoặc sai xa nhất. Màu xanh lá đánh dấu sai số nhỏ nhất trên ca này.',
      'Theo dấu nối hai bài toán theo cùng lượt khám. Các bước SHAP và Thử nghiệm chạy lại mô hình web trên hồ sơ đó, nên có thể khác OOF.',
      'Mỗi ca là một lượt trong tập phát triển, dự đoán khi lượt đó ở ngoài fold huấn luyện. Các ca được chọn theo tình huống, không đại diện cho tỷ lệ toàn tập.',
      cls ? 'Dự đoán ba lớp giữ nguyên khi kéo ngưỡng. Cảnh báo trên ca dùng điểm OOF CatBoost và hệ số Platt cố định của web. Các tỷ lệ toàn tập lấy từ báo cáo Platt hiệu chỉnh theo từng fold.'
        : 'Dummy lấy trung vị LOS của các fold còn lại. Chênh lệch = dự báo trừ thực tế. Lệch nhau nhất xét khoảng cách giữa dự báo cao nhất và thấp nhất.'));
  }
  start(trace ? scenarios.task : 'readmission');
}

const labTasks = [['readmission', 'Tái nhập viện'], ['los', 'Thời gian nằm viện']];
const demoScenarios = { task: 'readmission' };
let scenarios = demoScenarios;

const traceSteps = [['clusters', 'Phân cụm'], ['evaluation', 'Đánh giá'], ['shap', 'SHAP'], ['playground', 'Thử nghiệm']];
const traceBar = el('div', undefined, 'trace-bar');
document.getElementById('lab-title').after(traceBar);
let trace = null;
let traceRequest = 0;

function traceSample(task) {
  const report = studyData().explorer.evaluation;
  return report[task].cases[report.pairs[trace.index][task]];
}

function traceTitle() {
  return 'Ca ' + (trace.index + 1);
}

async function startTrace(index, section) {
  const token = ++traceRequest;
  traceBar.setAttribute('aria-busy', 'true');
  try {
    const record = await httpApi('/api/lab/case', { index });
    const admission = Object.fromEntries(metadata.admission_features.map(k => [k, record[k]]));
    const { cluster } = await api('/api/cluster', { record: admission });
    if (token !== traceRequest) return;
    trace = { index, cluster, admission };
    scenarios = { task: section === 'clusters' ? 'los' : scenarios.task };
    for (const [task] of labTasks) {
      const original = task === 'los' ? admission : record;
      scenarios[task] = { original, base: { ...original }, current: { ...original }, axis: 'number_inpatient' };
    }
    showLabSection(section);
  } catch (error) {
    if (token === traceRequest) {
      traceBar.querySelector('.error')?.remove();
      traceBar.appendChild(el('small', error.message, 'error'));
    }
  } finally {
    if (token === traceRequest) traceBar.removeAttribute('aria-busy');
  }
}

function renderTrace(section) {
  ++traceRequest;
  traceBar.removeAttribute('aria-busy');
  traceBar.replaceChildren();
  const report = studyData().explorer?.evaluation;
  if (!metadata.lab_live || !report?.pairs?.length) return;
  if (!trace) {
    if (['overview', 'clusters'].includes(section)) {
      const first = report.readmission.cases[report.readmission.pools.split[0]].trace;
      traceBar.appendChild(caseButton('Theo dấu một lượt khám →', () => startTrace(first ?? 0, 'clusters')));
    }
    return;
  }
  const next = traceSteps.some(([key]) => key === section) ? section : 'clusters';
  const name = el('strong', traceTitle() + ' · OOF');
  name.title = 'Lượt khám ẩn danh trên tập phát triển';
  const nav = labSwitch(traceSteps, section, showLabSection);
  const change = caseButton('Đổi ca', () => startTrace((trace.index + 1) % report.pairs.length, next));
  const stop = caseButton('×', () => {
    trace = null;
    scenarios = demoScenarios;
    showLabSection(section);
  });
  stop.setAttribute('aria-label', 'Dừng theo dấu');
  stop.title = 'Dừng theo dấu';
  traceBar.append(name, nav, change, stop);
}

function scenarioLabel(state) {
  if (!state.original) return 'Mẫu giả lập ' + (state.index + 1) + ' · Không có nhãn thực tế';
  const modified = Object.keys(state.original).some(k => state.current[k] !== state.original[k]);
  return modified ? 'Giả lập từ ' + traceTitle() + ' · Không có nhãn thực tế' : traceTitle() + ' · Hồ sơ gốc · Web dự đoán lại';
}


function scenario(task) {
  if (!scenarios[task]) scenarios[task] = newScenario(task, 0);
  return scenarios[task];
}

function newScenario(task, index) {
  const fields = task === 'los' ? metadata.admission_features : metadata.discharge_features;
  const source = metadata.examples[task][index];
  const base = Object.fromEntries(fields.map(k => [k, String(source[k] ?? '')]));
  return { index, base, current: { ...base }, axis: 'number_inpatient' };
}

function liveModels(task, records, explain = false, view) {
  return httpApi('/api/lab', { task, records, explain, view });
}

function webBatch(task, records, model = 'extension') {
  const columns = Object.keys(records[0]);
  const rows = records.map(record => columns.map(k => '"' + String(record[k]).replaceAll('"', '""') + '"').join(','));
  return api('/api/batch', { task, model, csv: [columns.join(','), ...rows].join('\n') }).then(r => r.predictions);
}

function labScore(row, cls) {
  return cls ? row.calibrated_prob_lt30 ?? row.score_lt30 : row.predicted_days;
}

function scoreUnit(row, cls) {
  if (!cls) return 'ngày';
  return row.calibrated_prob_lt30 == null ? 'điểm thô <30' : 'xác suất Platt <30';
}

function scenarioModels(panel, task, predictions, models, dummy) {
  const cls = task === 'readmission';
  const web = metadata.models[cls ? 'readmission' : 'los_extension'].model;
  const rows = { [web]: predictions.map(p => ({ value: cls ? p.score_lt30 : p.predicted_days, label: p.predicted_readmission })) };
  for (const [key, values] of Object.entries(models || {})) {
    if (key !== web) rows[key] = values;
  }
  if (dummy) rows.dummy = dummy.map(p => ({ value: p.predicted_days }));
  const chart = el('div', undefined, 'sim-comparison');
  const max = cls ? 1 : Math.ceil(Math.max(...Object.values(rows).flatMap(pair => pair.map(r => r.value))));
  for (const [key, [a, b]] of Object.entries(rows)) {
    const line = el('div', undefined, 'sim-result');
    const rail = el('div', undefined, 'sim-rail');
    const bar = el('div');
    bar.style.width = b.value / max * 100 + '%';
    rail.style.setProperty('--baseline', a.value / max * 100 + '%');
    rail.appendChild(bar);
    const value = n => cls ? percent(n, 1) : formatFixed(n, 2);
    const before = el('span', value(a.value) + ' → ' + value(b.value));
    line.append(modelLabel(key, web), before);
    if (cls) {
      const flip = a.label !== b.label;
      line.appendChild(el('b', flip ? a.label + ' → ' + b.label : b.label, flip ? 'changed' : ''));
    } else {
      const delta = b.value - a.value;
      line.appendChild(el('b', (delta > 0 ? '+' : '') + formatFixed(delta, 2), Math.abs(delta) >= 0.005 ? 'changed' : ''));
    }
    line.appendChild(rail);
    chart.appendChild(line);
  }
  panel.replaceChildren(el('h2', cls ? 'Điểm thô <30 và nhãn dự đoán' : 'Dự báo và chênh lệch · ngày'),
    el('small', 'Mốc → hiện tại · Vạch đen là mốc'), chart);
  if (!models) panel.appendChild(el('small', 'Chế độ trình duyệt · Chạy bản local để so thêm mô hình Python.'));
}

function scenarioCurve(panel, axis, fields, points, cls, current, change) {
  const pick = labChoice('Biến cần quét', fields.map(([key, title]) => [key, title]));
  pick.value = axis;
  pick.addEventListener('change', () => change(pick.value));
  const heading = el('div', undefined, 'case-head');
  heading.append(el('h2', 'Quét biến · Web'), pick);
  const svg = labPlot('Dự đoán của web khi thay đổi một biến. Bấm để áp dụng.', 165);
  const ys = points.map(p => labScore(p, cls));
  const top = Math.max(...ys) * 1.12 || 1;
  const x = i => 52 + 409 * i / (points.length - 1);
  const y = v => 135 - 115 * v / top;
  const display = v => cls ? percent(v, 1) : format(v, 2);
  for (const tick of [0, top / 2, top]) {
    svg.append(plotLine(48, y(tick), 470, y(tick)), plotText(43, y(tick) + 4, display(tick), 'end'));
  }
  const start = fields.find(f => f[0] === axis)[2];
  const line = svgEl('g', { class: 'series', color: 'var(--teal)' });
  line.appendChild(svgEl('polyline', { points: ys.map((v, i) => x(i) + ',' + y(v)).join(' ') }));
  const note = el('small');
  function read(i) {
    note.textContent = (start + i) + ' → ' + display(ys[i]) + ' ' + scoreUnit(points[i], cls) + ' · Bấm điểm để áp dụng';
  }
  const active = Number(current[axis]) - start;
  ys.forEach((v, i) => {
    const dot = svgEl('circle', { cx: x(i), cy: y(v), r: i === active ? 6 : 4, 'data-value': start + i });
    plotAction(dot, (start + i) + ' → ' + display(v), () => change(axis, start + i), () => read(i), () => read(active));
    if (i === active) dot.style.fill = 'var(--amber)';
    line.append(dot, plotText(x(i), 155, start + i));
  });
  svg.appendChild(line);
  read(active);
  const candidates = points.map((p, i) => i).filter(i => cls
    ? points[i].predicted_readmission !== points[active].predicted_readmission
    : Math.abs(ys[i] - ys[active]) > 0.00001);
  const distance = i => cls ? Math.abs(i - active) : -Math.abs(ys[i] - ys[active]);
  const best = candidates.sort((a, b) => distance(a) - distance(b))[0];
  const action = caseButton(cls ? 'Đổi nhãn gần nhất' : 'Lệch nhiều nhất', () => change(axis, start + best));
  action.disabled = best == null;
  if (action.disabled) action.textContent = cls ? 'Nhãn không đổi' : 'Dự báo không đổi';
  heading.insertBefore(action, pick);
  panel.replaceChildren(heading, svg, note);
}

function treeHeading(title, result) {
  const head = el('div', undefined, 'case-head tree-heading');
  head.append(el('h2', title), el('strong', result));
  return head;
}

function decisionPath(panel, data) {
  const { path, labels, scores, leaf } = data;
  const winner = scores.indexOf(Math.max(...scores));
  const head = treeHeading('Decision Tree', 'Lá ' + leaf + ' → ' + labels[winner] + ' · ' + percent(scores[winner], 1));
  const svg = labPlot('Đường đi từ gốc đến lá của Decision Tree', 26 + path.length * 27);
  svg.classList.add('tree-path');
  const previous = panel.querySelectorAll('.tree-step');
  const titles = { number_inpatient: 'Nội trú', number_outpatient: 'Ngoại trú', number_emergency: 'Cấp cứu',
    time_in_hospital: 'Ngày nằm viện', number_diagnoses: 'Chẩn đoán', num_lab_procedures: 'Xét nghiệm',
    num_procedures: 'Thủ thuật', num_medications: 'Số thuốc', discharge_disposition_id: 'Ra viện',
    admission_type_id: 'Vào viện', admission_source_id: 'Nguồn tiếp nhận', medical_specialty: 'Chuyên khoa',
    race: 'Chủng tộc', max_glu_serum: 'Glucose', A1Cresult: 'HbA1c' };
  svg.append(plotText(26, 12, 'Gốc'), plotText(57, 12, 'Điều kiện', 'start'),
    plotText(358, 12, 'Đi qua'), plotText(445, 12, 'Bỏ qua'));
  path.forEach(({ node, field, category, value, threshold, left }, i) => {
    const y = 21 + i * 27, side = left ? -1 : 1;
    const step = svgEl('g', { class: 'tree-step', 'data-route': node + '-' + side });
    if (previous[i] && previous[i].dataset.route !== step.dataset.route) step.classList.add('rerouted');
    const title = titles[field] || factorName(field);
    const tip = svgEl('title');
    const age = field === 'age';
    const boundary = (Math.floor(threshold) + 1) * 10;
    let caption = title + ' · ' + (age ? value * 10 + '–' + (value * 10 + 9) + ' tuổi' : value);
    let branches = age ? ['< ' + boundary, '≥ ' + boundary] : ['≤ ' + format(threshold), '> ' + format(threshold)];
    if (category) {
      const text = humanFeatureValue(field, category);
      const label = shortGroupNames[category] || (field === 'admission_type_id' ? shortAdmission(category)
        : field.endsWith('_id') && text.length + title.length > 33 ? 'mã ' + category : text);
      caption = title + ' = ' + label + '?';
      tip.textContent = title + ' · ' + text + ' · ';
      branches = ['Không', 'Có'];
    }
    tip.textContent += field + (category ? '_' + category : '') + ' = ' + value + (left ? ' ≤ ' : ' > ') + threshold;
    const active = left ? 0 : 1;
    const name = plotText(57, y + 14, caption, 'start');
    if (caption.length > 36) {
      name.setAttribute('textLength', 250);
      name.setAttribute('lengthAdjust', 'spacingAndGlyphs');
    }
    const chosen = plotText(358, y + 14, branches[active]);
    chosen.classList.add('active-label');
    step.append(tip, svgEl('rect', { x: 49, y, width: 428, height: 21, rx: 5, class: 'tree-bg' }),
      svgEl('path', { d: `M26 ${y-3} l${-side*17} 13 v6`, class: 'tree-off' }),
      svgEl('path', { d: `M26 ${y-3} l${side*17} 13 l${-side*17} 14`, class: 'tree-on' }),
      svgEl('circle', { cx: 26, cy: y - 3, r: 3, fill: 'var(--teal)' }),
      name, svgEl('rect', { x: 319, y, width: 78, height: 21, rx: 5, fill: 'var(--primary-soft)' }),
      chosen, plotText(445, y + 14, branches[1 - active]));
    svg.appendChild(step);
  });
  svg.appendChild(svgEl('circle', { cx: 26, cy: 18 + path.length * 27, r: 5, fill: 'var(--amber)' }));
  panel.replaceChildren(head, svg);
}

function forestVotes(panel, data) {
  const { labels, scores, winners, mean } = data;
  const winner = mean.indexOf(Math.max(...mean));
  let grid = panel.querySelector('.forest-grid');
  if (!grid) {
    grid = el('div', undefined, 'forest-grid');
    const read = el('div', undefined, 'forest-reading');
    panel.replaceChildren(treeHeading('Random Forest · Phân lớp', ''), el('div', undefined, 'forest-summary'), grid, read);
    const point = i => {
      grid.querySelector('.selected')?.classList.remove('selected');
      const dot = grid.children[i];
      dot.classList.add('selected');
      read.textContent = dot.title;
    };
    scores.forEach((_, i) => {
      const dot = caseButton('', () => point(i), 'forest-dot');
      dot.tabIndex = i ? -1 : 0;
      dot.addEventListener('pointerenter', () => point(i));
      dot.addEventListener('focus', () => point(i));
      grid.appendChild(dot);
    });
    grid.addEventListener('keydown', event => {
      const delta = { ArrowUp: -20, ArrowDown: 20, ArrowLeft: -1, ArrowRight: 1 }[event.key];
      if (!delta) return;
      event.preventDefault();
      const index = [...grid.children].indexOf(event.target);
      const next = grid.children[index + delta];
      if (next) {
        grid.querySelector('[tabindex="0"]').tabIndex = -1;
        next.tabIndex = 0;
        next.focus();
      }
    });
  }
  panel.querySelector('.tree-heading strong').textContent = 'TB xác suất → ' + labels[winner] + ' · ' + percent(mean[winner], 2);
  const totals = labels.map((label, i) => {
    const box = el('div');
    box.dataset.vote = label;
    box.append(el('b', label), ' · ' + winners.filter(w => w === i).length + ' cây', el('strong', percent(mean[i], 2)));
    return box;
  });
  panel.querySelector('.forest-summary').replaceChildren(...totals);
  scores.forEach((row, i) => {
    const dot = grid.children[i];
    dot.dataset.vote = labels[winners[i]];
    dot.title = 'Cây ' + (i + 1) + ' · ' + labels.map((label, j) => label + ' ' + percent(row[j], 2)).join(' · ');
    dot.setAttribute('aria-label', dot.title);
  });
  const selected = grid.querySelector('.selected');
  panel.querySelector('.forest-reading').textContent = selected?.title || 'Màu theo lớp mạnh nhất · Kết quả theo xác suất trung bình của ' + scores.length + ' cây';
}

function forestDays(panel, { days, mean }) {
  const low = Math.min(...days), high = Math.max(...days);
  const start = Math.floor(low), end = Math.max(start + 1, Math.ceil(high));
  const x = v => 21 + (v - start) / (end - start) * 438;
  const ticks = end - start === 1 ? .2 : end - start <= 3 ? .5 : Math.ceil((end - start) / 8);
  const svg = labPlot('Dự đoán từng cây theo số ngày nằm viện', 168);
  svg.classList.add('forest-days');
  for (let i = 0; i <= Math.ceil((end - start) / ticks); i++) {
    const n = Math.min(end, start + i * ticks);
    svg.append(plotLine(x(n), 9, x(n), 144), plotText(x(n), 161, format(n, 1)));
  }
  const reading = el('div', undefined, 'forest-reading');
  const note = 'Mỗi chấm là một cây · Nét đứt là trung bình ' + days.length + ' cây';
  reading.textContent = note;
  const points = days.map((v, i) => ({ v, i })).sort((a, b) => a.v - b.v);
  // Keep exact horizontal positions and stack nearby predictions without overlap.
  let spacing = 9;
  while (true) {
    const lanes = [];
    for (const point of points) {
      const lane = lanes.findIndex(last => x(point.v) - last >= spacing);
      point.lane = lane < 0 ? lanes.length : lane;
      lanes[point.lane] = x(point.v);
    }
    if (spacing * lanes.length <= 138 || spacing <= 1) break;
    spacing *= .91;
  }
  const meanLine = plotLine(x(mean), 4, x(mean), 145, 'cut-line');
  for (const { v, i, lane } of points) {
    const dot = svgEl('circle', { cx: x(v), cy: 140 - lane * spacing, r: spacing * .45,
      fill: v === low || v === high ? 'var(--amber)' : 'var(--teal)', 'data-tree': i });
    const title = 'Cây ' + (i + 1) + ' · ' + formatFixed(v, 3) + ' ngày';
    const read = () => { reading.textContent = title; };
    plotAction(dot, title, read, read, () => { reading.textContent = note; });
    svg.appendChild(dot);
  }
  svg.appendChild(meanLine);
  panel.replaceChildren(treeHeading('Random Forest · Hồi quy', formatFixed(mean, 2) + ' ngày'),
    labNumbers([['Thấp nhất', formatFixed(low, 2)], ['Trung bình', formatFixed(mean, 2)], ['Cao nhất', formatFixed(high, 2)]]),
    svg, reading);
}

function renderPlayground(target) {
  const controls = labControls('lab-simulation');
  const grid = el('div', undefined, 'lab-dashboard demo-grid sim-grid');
  target.append(controls, grid, labDetails('Cách đọc kết quả',
    'Decision Tree chỉ hiển thị đường từ gốc đến lá. Với biến phân loại, “Có” là khớp giá trị sau mã hóa. Rê lên dòng để xem ngưỡng gốc.',
    'Mỗi ô RF mang màu của lớp có điểm cao nhất trong một cây. Rừng chọn lớp có xác suất trung bình cao nhất, chưa hiệu chỉnh. Với hồi quy, trục ngày tự thu phóng theo các cây.',
    'Tiền sử là số lần trong 12 tháng trước. Vạch đen đánh dấu mốc. NO là chưa ghi nhận tái nhập viện trong dữ liệu.',
    'Điểm thô chưa hiệu chỉnh. Xác suất Platt chỉ dành cho tái nhập dưới 30 ngày. Nhãn cụm không xếp hạng rủi ro.',
    'Hồ sơ gốc được dự đoán lại bằng mô hình web. Mọi thay đổi tạo kịch bản giả lập, không có nhãn thực tế.'));
  let version = 0, timer;
  const modes = {}, sizes = {};
  function draw(task) {
    scenarios.task = task;
    const cls = task === 'readmission', state = scenario(task);
    const { base, current } = state;
    const examples = metadata.examples[task];
    const fields = [['number_inpatient', 'Nội trú', 0, 10], ['number_emergency', 'Cấp cứu', 0, 10],
      ['number_outpatient', 'Ngoại trú', 0, 10]];
    if (cls) fields.push(['time_in_hospital', 'Ngày nằm viện', 1, 14], ['number_diagnoses', 'Chẩn đoán', 1, 16]);
    const editor = labSheet(cls ? 'Hồ sơ lúc xuất viện' : 'Hồ sơ lúc nhập viện');
    const results = labSheet();
    const output = el('div', undefined, 'model-output');
    results.appendChild(output);
    function showModes() {
      if (results.firstChild !== output) return;
      const options = [['compare', 'So tài']];
      if (cls) options.push(['dt', 'Cây quyết định (DT)']);
      options.push(['rf', sizes[task] + ' cây (RF)']);
      const tabs = labSwitch(options, modes[task] || 'compare', key => {
        modes[task] = key === 'compare' ? undefined : key;
        for (const button of tabs.children) button.setAttribute('aria-pressed', String(button.dataset.key === key));
        schedule();
      });
      tabs.classList.add('model-modes');
      results.prepend(tabs);
    }
    if (sizes[task]) showModes();
    const summary = labSheet('Thay đổi trên web');
    const curve = labSheet('Thử cả dải giá trị');
    const form = labControls('scenario-fields');
    const sliders = {};
    const status = el('small');
    const tasks = labSwitch(labTasks, task, draw);
    const next = caseButton(trace ? 'Về ca gốc' : 'Đổi mẫu', () => {
      if (trace) {
        state.current = { ...state.original };
        state.base = { ...state.original };
      } else scenarios[task] = newScenario(task, (state.index + 1) % examples.length);
      draw(task);
    });
    const pin = caseButton('Ghim làm mốc', () => { state.base = { ...current }; draw(task); });
    const reset = caseButton('Khôi phục', () => { state.current = { ...base }; draw(task); });
    controls.replaceChildren(tasks, next, pin, reset);
    for (const [key, title, min, max] of fields) {
      const slider = labSlider(form, key, title, min, Math.max(max, Number(base[key])), current[key], '');
      slider.step = 1;
      sliders[key] = slider;
    }
    const extra = labDetails('Thêm thuộc tính');
    const extraFields = el('div', undefined, 'sim-extra');
    extra.appendChild(extraFields);
    form.appendChild(extra);
    const selects = ['age', 'admission_type_id', 'admission_source_id', 'gender', 'race'];
    if (cls) selects.push('discharge_disposition_id', 'A1Cresult', 'insulin');
    for (const key of selects) {
      const source = document.getElementById(task + '-form').elements.namedItem(key);
      const options = [...source.options].map(o => [o.value, o.textContent]);
      const visible = key === 'age' || (!cls && key.startsWith('admission_'));
      field(visible ? form : extraFields, key, { options, label: key === 'race' ? 'Chủng tộc' : names[key] });
      const select = form.elements.namedItem(key);
      if (!options.some(([value]) => value === current[key])) select.add(new Option(humanFeatureValue(key, current[key]), current[key]));
      select.value = current[key];
    }
    editor.append(form, status);
    grid.replaceChildren(editor, results, summary, curve);
    function change(key, value) {
      state.axis = key;
      if (value !== undefined) {
        sliders[key].value = String(value);
        sliders[key].dispatchEvent(new Event('input', { bubbles: true }));
      } else schedule();
    }
    form.addEventListener('input', event => {
      const input = event.target;
      current[input.name] = input.value;
      if (sliders[input.name]) state.axis = input.name;
      schedule();
    });
    function schedule() {
      clearTimeout(timer);
      const token = ++version;
      const diff = Object.keys(base).filter(k => base[k] !== current[k]);
      document.getElementById('lab-description').textContent = scenarioLabel(state);
      status.textContent = 'Đang dự đoán…';
      grid.setAttribute('aria-busy', 'true');
      timer = setTimeout(async () => {
        if (!grid.isConnected || token !== version) return;
        try {
          const records = [base, { ...current }];
          const mode = modes[task];
          const axis = state.axis;
          const min = Number(sliders[axis].min), max = Number(sliders[axis].max);
          const sweep = Array.from({ length: max - min + 1 }, (_, i) => ({ ...current, [axis]: String(i + min) }));
          const [web, models, dummy, clusters] = await Promise.all([
            webBatch(task, [...records, ...sweep]),
            metadata.lab_live ? liveModels(task, mode ? records.slice(1) : records, false, mode) : null,
            cls || mode ? null : webBatch(task, records, 'initial'),
            cls ? null : Promise.all(records.map(record => api('/api/cluster', { record })))
          ]);
          if (token !== version || !grid.isConnected) return;
          const [a, b] = web;
          if (mode === 'dt') decisionPath(output, models);
          else if (mode === 'rf') (cls ? forestVotes : forestDays)(output, models);
          else {
            const forest = models?.[cls ? 'random_forest_balanced' : 'random_forest'];
            if (forest?.at(-1).trees) {
              sizes[task] = forest.at(-1).trees;
              showModes();
            }
            scenarioModels(output, task, [a, b], models, dummy);
          }
          scenarioCurve(curve, axis, fields, web.slice(2), cls, current, change);
          const value = r => cls ? percent(labScore(r, cls), 2) : formatFixed(labScore(r, cls), 2);
          const subtitle = cls ? 'Nhãn ba lớp' : 'Cụm khi nhập viện';
          const movement = cls ? a.predicted_readmission + ' → ' + b.predicted_readmission
            : clusters.map(c => c.cluster).join(' → ');
          const link = caseButton('Giải thích dự đoán →', () => showLabSection('shap'));
          const webName = metadata.models[cls ? 'readmission' : 'los_extension'].model;
          summary.replaceChildren(el('h2', (demoNames[webName] || webName) + ' (Web) · ' + scoreUnit(b, cls)),
            labNumbers([['Mốc', value(a)], ['Hiện tại', value(b)], [subtitle, movement]]), link);
          status.textContent = diff.length ? diff.length + ' biến khác mốc' : 'Đang ở mốc';
        } catch (error) {
          if (token !== version || !grid.isConnected) return;
          status.textContent = 'Hãy kiểm tra lại hồ sơ.';
          errorResult(output, error);
          curve.replaceChildren();
          summary.replaceChildren();
        } finally {
          if (token === version) grid.setAttribute('aria-busy', 'false');
        }
      }, 110);
    }
    schedule();
  }
  draw(scenarios.task);
}

function factorName(feature) {
  if (shapFeatureNames[feature]) return shapFeatureNames[feature];
  const key = feature.replace(/^number__/, '');
  if (key.startsWith('category__')) {
    const encoded = key.slice('category__'.length);
    const field = ['diag_1_group', 'diag_2_group', 'diag_3_group', ...metadata.discharge_features]
      .find(k => encoded.startsWith(k + '_'));
    if (field) return factorName(field) + ' · ' + humanFeatureValue(field, encoded.slice(field.length + 1));
  }
  if (/^diag_[123]_group$/.test(key)) return 'Chẩn đoán ' + key[5];
  return names[key] || key;
}

function impactItem(key, value, raw, encoded) {
  const label = factorName(key).replace(' (12 tháng qua)', '').replace(' (theo hồ sơ gốc)', '');
  return { label, value, actual: humanFeatureValue(key, raw), encoded };
}

function impactPlot(items, formatValue) {
  const list = el('div', undefined, 'impact-plot');
  const max = Math.max(...items.map(r => Math.abs(r.value))) || 1;
  for (const { label, value, actual, encoded } of items) {
    const item = el('div', undefined, 'impact-row');
    const rail = el('div', undefined, 'impact-rail');
    const fill = el('span', undefined, value >= 0 ? 'positive' : 'negative');
    fill.style.width = Math.abs(value) * 50 / max + '%';
    rail.appendChild(fill);
    const number = el('b', (value > 0 ? '+' : '') + formatValue(value));
    const caption = el('span', label);
    if (actual) caption.appendChild(el('span', actual, 'impact-value'));
    if (encoded) item.title = 'Cột sau mã hóa · ' + factorName(encoded);
    item.append(caption, rail, number);
    list.appendChild(item);
  }
  return list;
}

function globalImportance(report, cls, importance) {
  const panel = labSheet('Độ quan trọng toàn cục');
  const options = [];
  if (cls && report?.shap?.global?.length) options.push(['shap', 'SHAP']);
  if (cls && report?.permutation?.rows?.length) options.push(['permutation', 'Hoán vị · RF']);
  if (importance) options.push(['weight', 'CatBoost']);
  function draw(mode, expanded = false) {
    const weight = mode === 'weight', perm = mode === 'permutation';
    const rows = weight ? Object.entries(importance).sort((a, b) => b[1] - a[1])
      : (perm ? report.permutation.rows : report.shap.global).map(r => [r.feature, perm ? r.f1_decrease_mean : r.mean_abs_shap_early30]);
    const desc = weight ? 'PredictionValuesChange · CatBoost'
      : perm ? 'Δ Macro-F1 · ' + countLabel(report.permutation.sample_encounters) + ' lượt · Fold ' + report.permutation.validation_fold
      : 'CatBoost · Trung bình |SHAP| lớp <30 · Fold 0';
    const chart = el('div', undefined, 'importance-bars');
    const limit = 6;
    const values = rows.slice(0, expanded ? rows.length : limit).map(([key, value]) => ({ label: factorName(key), value }));
    if (perm) chart.appendChild(impactPlot(values, v => formatFixed(v, 4)));
    else renderHorizontalBars(chart, values.map(r => ({ ...r, tone: 'teal',
      display: weight ? formatFixed(r.value, 2) + '%' : formatFixed(r.value, 4) })), null, 0);
    panel.replaceChildren(panel.firstChild);
    if (options.length > 1) panel.appendChild(labSwitch(options, mode, draw));
    panel.append(el('small', desc), chart);
    if (rows.length > limit) {
      const toggle = caseButton(expanded ? 'Thu gọn' : 'Xem đủ ' + rows.length + ' biến', () => draw(mode, !expanded));
      toggle.setAttribute('aria-expanded', String(expanded));
      panel.appendChild(toggle);
    }
  }
  if (options.length) draw(options[0][0]);
  else panel.appendChild(el('small', 'Chưa có báo cáo độ quan trọng.'));
  return panel;
}

async function sensitivity(task, current, result) {
  if (task === 'readmission') {
    const local = result.local_explanation;
    if (!local) return null;
    const calibrated = local.unit === 'prob_delta' && result.predictions[0].calibrated_prob_lt30 != null;
    return {
      items: local.factors.map(f => impactItem(f.feature, f.impact * 100, f.value)),
      note: calibrated ? 'So với tham chiếu · Platt (điểm %)' : 'So với tham chiếu · Điểm thô × 100'
    };
  }
  const fields = ['number_inpatient', 'number_emergency', 'number_outpatient'];
  const altered = await webBatch(task, fields.map(k => ({ ...current, [k]: String(Number(current[k]) + 1) })));
  return { items: fields.map((k, i) => impactItem(k, altered[i].predicted_days - result.predictions[0].predicted_days, current[k])),
    note: 'Độ nhạy · Chênh số ngày khi tăng riêng từng loại tiền sử thêm một lượt.' };
}

function renderShapLab(target) {
  const report = studyData().explorer;
  const cases = report?.shap?.cases || {};
  const labels = { true_positive_early30: 'Bắt đúng <30', false_positive_early30: 'Báo nhầm', false_negative_early30: 'Bỏ sót <30' };
  const toolbar = labControls('lab-shap');
  const source = labChoice('Hồ sơ cần giải thích', [['live', trace ? traceTitle() + ' · Web' : 'Hồ sơ thử nghiệm'],
    ...Object.keys(cases).map(k => [k, 'Ca thật · ' + (labels[k] || k)])]);
  source.addEventListener('change', () => show(source.value));
  const grid = el('div', undefined, 'lab-dashboard demo-grid explain-grid');
  const local = labSheet();
  const body = el('div', undefined, 'explain-body');
  const controls = el('div', undefined, 'explain-controls');
  local.append(controls, body);
  grid.append(local);
  target.append(toolbar, grid, labDetails('Cách đọc kết quả',
    'Web dự đoán lại bằng mô hình đã huấn luyện trên tập phát triển. Kết quả này có thể khác OOF của cùng lượt khám. Số lần sử dụng dịch vụ tính trong 12 tháng trước.',
    'Độ nhạy tái nhập so sánh với từng giá trị tham chiếu. Thanh bên trái kéo giảm và thanh bên phải kéo tăng đầu ra. Với biến phân loại, rê chuột để xem cột mã hóa của ca tính sẵn.',
    'Các ca bắt đúng, báo nhầm và bỏ sót lấy từ fold 0 trên tập phát triển. TreeSHAP tính sẵn giữ các biến sau mã hóa và chỉ hiển thị đóng góp lớn nhất. NO là chưa ghi nhận tái nhập trong dữ liệu.',
    'TreeSHAP trực tiếp cộng các cột mã hóa theo biến gốc. Đóng góp cộng với giá trị nền cho ra điểm thô lớp <30 trước softmax hoặc số ngày trước giới hạn LOS. Độ nhạy thay từng biến riêng lẻ, không có tính cộng này.',
    'Hoán vị đo mức giảm Macro-F1 khi xáo trộn một biến của Random Forest. Biến tương quan có thể che lấp nhau. Các chỉ số mô tả hành vi mô hình, không chứng minh nguyên nhân.'));
  let version = 0;
  const importance = {};
  let method = metadata.lab_live ? 'tree' : 'sensitivity';
  function show(key) {
    const token = ++version;
    const task = scenarios.task, state = scenario(task);
    const cls = task === 'readmission';
    toolbar.replaceChildren(labSwitch(labTasks, task, k => { scenarios.task = k; show('live'); }));
    if (cls && source.options.length > 1) {
      source.value = key;
      toolbar.appendChild(source);
    }
    grid.replaceChildren(local, globalImportance(report, cls, importance[task]));
    controls.replaceChildren();
    body.replaceChildren();
    if (key !== 'live') {
      const r = cases[key];
      const values = report.evaluation?.shap_values?.[key] || {};
      const items = r.top_contributions.map(c => {
        const encoded = c.feature.split('__')[1];
        const field = Object.keys(values).find(k => encoded === k || encoded.startsWith(k + '_'));
        return field ? impactItem(field, c.shap_value, values[field], c.feature)
          : { label: factorName(c.feature), value: c.shap_value };
      });
      body.append(labNumbers([['Thực tế', r.true_label], ['Dự đoán', r.predicted_label], ['Điểm thô <30', percent(r.early30_score, 2)]]),
        el('small', 'Ca thật · TreeSHAP tính sẵn · CatBoost fold 0'),
        impactPlot(items, v => formatFixed(v, 4)));
      return;
    }
    const header = el('div', undefined, 'case-head');
    if (metadata.lab_live) {
      header.appendChild(labSwitch([['tree', 'TreeSHAP'], ['sensitivity', 'Độ nhạy']], method, k => { method = k; show('live'); }));
    } else header.appendChild(el('h2', 'Độ nhạy'));
    header.appendChild(caseButton('Chỉnh hồ sơ →', () => showLabSection('playground')));
    controls.append(header, el('small', scenarioLabel(state)));
    const record = { ...state.current };
    startResult(body);
    async function explain() {
      const [result, tree] = await Promise.all([api('/api/predict', { task, record }),
        metadata.lab_live && (method === 'tree' || !importance[task]) ? liveModels(task, [record], true) : null]);
      if (!body.isConnected || version !== token) return;
      const p = result.predictions[0];
      const headline = cls ? [['Nhãn web', p.predicted_readmission], ['Điểm thô <30', percent(p.score_lt30, 2)]]
        : [['Dự báo web', formatFixed(p.predicted_days, 2) + ' ngày']];
      if (cls && p.calibrated_prob_lt30 != null) headline.push(['Xác suất Platt <30', percent(p.calibrated_prob_lt30, 2)]);
      if (tree && !importance[task]) {
        importance[task] = tree.importance;
        grid.lastElementChild.replaceWith(globalImportance(report, cls, tree.importance));
      }
      if (method === 'tree') {
        const items = Object.entries(tree.impacts).map(([k, value]) => impactItem(k, value, tree.groups[k] ?? record[k]))
          .sort((a, b) => Math.abs(b.value) - Math.abs(a.value)).filter(r => r.value !== 0);
        const top = items.slice(0, 6);
        if (items.length > top.length) top.push({ label: 'Các biến còn lại', value: items.slice(6).reduce((s, r) => s + r.value, 0) });
        const unit = cls ? 'biên thô lớp <30' : 'ngày trước giới hạn';
        const caption = 'TreeSHAP · ' + demoNames[tree.model] + ' · Nền ' + formatFixed(tree.base, 3) +
          ' → ' + formatFixed(tree.raw, 3) + ' (' + unit + ')';
        body.replaceChildren(labNumbers(headline), el('small', caption), impactPlot(top, v => formatFixed(v, 3)));
      } else {
        const info = await sensitivity(task, record, result);
        if (!body.isConnected || version !== token) return;
        body.replaceChildren(labNumbers(headline), el('small', info?.note || 'Chưa có giải thích cho mô hình này.'));
        if (info) body.appendChild(impactPlot(info.items, v => formatFixed(v, 3)));
      }
    }
    explain().catch(error => { if (token === version) errorResult(body, error); });
  }
  show('live');
}

function labButton(key, detail) {
  const [title, , path] = labSections[key];
  const button = el('button', undefined, 'lab-button');
  button.type = 'button';
  button.dataset.lab = key;
  const icon = svgEl('svg', { viewBox: '0 0 24 24', 'aria-hidden': true });
  icon.appendChild(svgEl('path', { d: path }));
  const label = el('span', title);
  if (detail) label.appendChild(el('small', detail));
  button.append(icon, label);
  button.addEventListener('click', () => showLabSection(key));
  return button;
}

const lab = document.getElementById('model-lab');
const labNav = document.getElementById('lab-nav');
const openLab = document.getElementById('open-lab');
for (const key of Object.keys(labSections)) labNav.appendChild(labButton(key));

function showLabSection(key) {
  const [title, description] = labSections[key];
  const heading = document.getElementById('lab-title');
  const target = document.getElementById('lab-content');
  const active = labNav.querySelector(`[data-lab="${key}"]`);
  lab.classList.toggle('dashboard-view', ['clusters', 'rules', 'evaluation', 'shap', 'playground'].includes(key));
  markActive(active);
  heading.textContent = title;
  renderTrace(key);
  document.getElementById('lab-description').textContent = description;
  target.replaceChildren();
  const render = {
    overview: renderLabOverview, data: renderLabData, clusters: renderClusteringLab, rules: renderAssociationLab,
    evaluation: renderEvaluationLab, shap: renderShapLab, playground: renderPlayground
  }[key];
  try {
    render(target);
  } catch (error) {
    errorResult(target, error);
  }
  heading.focus({ preventScroll: true });
  window.scrollTo({ top: 0, behavior: 'instant' });
  if (labNav.scrollWidth > labNav.clientWidth) {
    labNav.scrollLeft = active.offsetLeft - (labNav.clientWidth - active.offsetWidth) / 2;
  }
}

let applicationScroll = 0;
function toggleLab(open) {
  if (open) applicationScroll = window.scrollY;
  document.querySelector('.site-header').hidden = open;
  document.getElementById('application').hidden = open;
  lab.hidden = !open;
  if (open) {
    showLabSection('overview');
  } else {
    openLab.focus({ preventScroll: true });
    window.scrollTo({ top: applicationScroll, behavior: 'instant' });
  }
}

openLab.addEventListener('click', () => toggleLab(true));
document.getElementById('close-lab').addEventListener('click', () => toggleLab(false));

function markActive(button) {
  button.parentElement.querySelectorAll('button').forEach(b => {
    b.classList.toggle('active', b === button);
    b.setAttribute('aria-pressed', String(b === button));
  });
}

document.querySelectorAll('.nav-button').forEach(button => button.addEventListener('click', () => {
  const page = button.dataset.page;
  document.querySelectorAll('.page').forEach(panel => panel.hidden = panel.id !== 'page-' + page);
  markActive(button);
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
    openLab.disabled = false;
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
