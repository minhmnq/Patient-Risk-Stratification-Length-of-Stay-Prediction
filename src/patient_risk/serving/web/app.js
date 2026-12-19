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
    'Tải lên tệp bảng tính CSV để tính hàng loạt và nhận lại tệp kết quả theo từng dòng.'
  ],
  rules: [
    'Tra cứu các chẩn đoán thường gặp cùng nhau',
    'Kiểm tra xem các mã bệnh ICD-9 trong hồ sơ có hay đi kèm với bệnh lý nào khác trong cùng đợt nằm viện hay không.'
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
    title: 'Nhóm 1 — Bệnh nhân vào viện qua khoa cấp cứu (đa số là nam giới lớn tuổi)',
    summary: 'Nhóm này chủ yếu gồm các bệnh nhân nhập viện khẩn từ khoa cấp cứu, độ tuổi phổ biến từ 60 đến 79 tuổi, có tiền sử từng nằm viện rải rác trong năm trước (trung bình khoảng 0,66 lần/năm).'
  },
  1: {
    title: 'Nhóm 2 — Bệnh nhân nhập viện theo lịch hẹn hoặc bác sĩ giới thiệu',
    summary: 'Nhóm này chủ yếu vào viện chủ động theo kế hoạch điều trị hoặc có giấy giới thiệu từ bác sĩ phòng khám, ít phải đi cấp cứu đột xuất trong năm trước hơn hai nhóm còn lại.'
  },
  2: {
    title: 'Nhóm 3 — Bệnh nhân vào viện qua khoa cấp cứu (đa số là nữ giới lớn tuổi)',
    summary: 'Nhóm này chủ yếu nhập viện khẩn qua khoa cấp cứu, độ tuổi thường gặp từ 70 đến 79 tuổi và có tần suất từng phải đi cấp cứu hoặc nằm viện năm trước nhỉnh hơn hai nhóm kia.'
  }
};

const modelFriendlyNames = {
  dummy: 'Mức trung vị tham chiếu cố định (4 ngày)',
  hgb_absolute_15: 'Mô hình cây tăng cường Gradient Boosting (tối ưu sai số tuyệt đối)',
  random_forest_balanced: 'Mô hình rừng ngẫu nhiên cân bằng nhóm bệnh (Random Forest)',
  catboost_depth5: 'Mô hình CatBoost hồi quy số ngày nằm viện',
  catboost_depth7: 'Mô hình CatBoost phân tầng tái nhập viện'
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
  if (!v || v === 'Missing' || v === '?' || v === 'null' || v === 'None' && !['max_glu_serum', 'A1Cresult'].includes(feature)) {
    return 'Chưa ghi nhận';
  }
  if (feature === 'age') {
    const m = v.match(/^\[(\d+)-(\d+)\)$/);
    if (m) return `${m[1]}–${Number(m[2]) - 1} tuổi`;
    return v;
  }
  if (feature === 'gender') {
    return { Female: 'Nữ', Male: 'Nam', 'Unknown/Invalid': 'Chưa xác định' }[v] || v;
  }
  if (feature === 'race') {
    return { Other: 'Nhóm khác', '?': 'Chưa ghi nhận', Missing: 'Chưa ghi nhận' }[v] || v;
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

async function submit(form, target, action, autoRun = false) {
  if (!metadata) { errorResult(target, new Error('Mô hình chưa sẵn sàng. Kiểm tra cửa sổ chạy ứng dụng.')); return; }
  const button = form.querySelector('button[type=submit]');
  const label = button.textContent;
  button.disabled = true;
  button.textContent = 'Đang tính…';
  startResult(target);
  try {
    await action();
    if (!autoRun) scrollResultIntoView(target);
  } catch (error) {
    errorResult(target, error);
    if (!autoRun) scrollResultIntoView(target);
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

function renderTable(target, rows, columns) {
  const wrap = el('div', undefined, 'table-wrap');
  const table = document.createElement('table');
  const head = table.createTHead().insertRow();
  columns.forEach(([, label]) => head.appendChild(el('th', label)));
  const body = table.createTBody();
  rows.forEach(row => {
    const tr = body.insertRow();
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
    ticks.append(el('span', '1 ngày'), el('span', '7 ngày'), el('span', '14 ngày (mức tối đa trong dữ liệu)'));
    block.appendChild(ticks);

    const covPct = p.interval_coverage_oof !== undefined ? Math.round(Number(p.interval_coverage_oof) * 100) : 80;
    block.appendChild(el('p', `Trong dữ liệu lịch sử, khoảng ${covPct}% bệnh nhân có thông tin tiếp nhận tương tự đã xuất viện trong khung từ ${formatFixed(p.interval_low_80, 1)} đến ${formatFixed(p.interval_high_80, 1)} ngày (chấm tròn đậm là mức trọng tâm ${formatFixed(value, 1)} ngày). Nếu phát sinh biến chứng nội viện, thời gian điều trị thực tế có thể kéo dài hơn dự kiến ban đầu.`, 'block-desc'));
    target.appendChild(block);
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

    if (calMeta?.operating_curve?.length) {
      const tblock = el('div', undefined, 'result-block');
      tblock.appendChild(el('h3', 'Gợi ý kế hoạch chăm sóc sau xuất viện'));
      tblock.appendChild(el('p', 'Mỗi bệnh viện có nguồn lực nhân sự khác nhau để gọi điện hỏi thăm hoặc hẹn tái khám sớm. Kéo thanh trượt dưới đây để chọn mức ngưỡng rủi ro mà bệnh viện muốn chủ động can thiệp:', 'block-desc'));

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

      const rowsBox = el('div', undefined, 'metric-rows');
      const updateSlider = () => {
        const th = Number(slider.value) / 100;
        slabel.textContent = `Chọn hỗ trợ sớm khi nguy cơ từ ${slider.value}% trở lên`;
        const flagged = prob >= th;
        sbadge.textContent = flagged ? 'Hồ sơ này: Nên hỗ trợ sớm' : 'Hồ sơ này: Theo dõi thường quy';
        sbadge.className = 'status-tag ' + (flagged ? 'tag-high' : 'tag-calm');

        const pt = nearestOperatingPoint(calMeta.operating_curve, th);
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
      tblock.append(shead, slider, rowsBox);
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

  const cmpBlock = el('div', undefined, 'result-block');
  cmpBlock.appendChild(el('h3', 'So sánh mức độ gần với cả 3 nhóm bệnh án trong bệnh viện'));
  renderTable(
    cmpBlock,
    result.distances.map((distance, idx) => ({
      group: `Nhóm ${idx + 1}` + (idx === result.cluster ? ' (Gần nhất)' : ''),
      desc: idx === 1 ? 'Nhập viện theo lịch hẹn / bác sĩ giới thiệu' : idx === 0 ? 'Vào từ khoa cấp cứu (đa số nam)' : 'Vào từ khoa cấp cứu (đa số nữ)',
      sim: formatFixed(Math.max(0, (1 - Number(distance)) * 100), 1) + '%',
      distance
    })),
    [
      ['group', 'Nhóm'],
      ['desc', 'Đặc trưng chính'],
      ['sim', 'Độ tương đồng'],
      ['distance', 'Khoảng cách Gower', v => formatFixed(v, 3)]
    ]
  );
  target.appendChild(cmpBlock);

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
      ? 'Khi gộp rộng thành các nhóm chuyên khoa lớn (như toàn bộ bệnh tuần hoàn hay hô hấp), không có cặp nhóm bệnh nào vừa phổ biến lại vừa đi kèm trên 60% số ca. Hãy chuyển mục "Mức độ tra cứu" sang "Theo mã bệnh ICD-9 cụ thể (3 chữ số đầu)" và thử với mã 411 để xem quy luật chi tiết hơn.'
      : 'Hệ thống chỉ hiển thị những cặp chẩn đoán thật sự chặt chẽ (xuất hiện ở ít nhất 2% toàn bệnh viện và đi kèm trên 60% số ca). Các mã bạn vừa nhập không nằm trong danh sách các cặp phổ biến cao đó. Bạn có thể thử với mã 411 để xem ví dụ điển hình.'));
    target.appendChild(note);
  }

  target.appendChild(el('p', 'Lưu ý y khoa: Kết quả trên phản ánh hai mã bệnh thường được bác sĩ ghi nhận cùng nhau trong một đợt điều trị nội trú, không phải kết luận bệnh này gây ra bệnh kia và không dùng để tự chẩn đoán thêm bệnh.', 'helper'));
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
    const result = await api('/api/batch', { task: document.getElementById('batch-task').value, model: document.getElementById('batch-model').value, csv: await file.text() });
    target.replaceChildren(
      el('div', 'Hoàn tất xử lý tệp danh sách', 'result-kicker'),
      el('h2', 'Đã tính xong cho ' + format(result.rows, 0) + ' hồ sơ bệnh nhân')
    );
    if (result.rows > 20) {
      target.appendChild(el('p', 'Bảng dưới đây hiển thị xem trước 20 dòng đầu tiên. Bấm nút tải về để nhận đầy đủ toàn bộ ' + format(result.rows, 0) + ' dòng.', 'block-desc'));
    }
    const cols = Object.keys(result.predictions[0]).map(key => [key, csvColumnLabels[key] || key, v => formatBatchCell(key, v)]);
    renderTable(target, result.predictions.slice(0, 20), cols);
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
