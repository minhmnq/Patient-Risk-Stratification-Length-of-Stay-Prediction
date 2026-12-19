'use strict';

let metadata = null;
const titles = {
  los: ['Dự báo số ngày nằm viện', 'Nhập thông tin có tại thời điểm tiếp nhận, sau đó bấm dự báo.'],
  readmission: ['Dự báo tái nhập viện', 'Dùng hồ sơ cuối đợt điều trị để dự báo một trong ba trạng thái tái nhập viện.'],
  cluster: ['Xếp hồ sơ vào nhóm tương tự', 'Gán cụm mới bằng mô hình Gower và medoid đã học.'],
  batch: ['Dự báo từ tệp CSV', 'Chạy mô hình cho nhiều hồ sơ và tải tệp kết quả theo từng dòng.'],
  rules: ['Tra luật chẩn đoán', 'Tìm các chẩn đoán đồng xuất hiện dựa trên luật đã được kiểm chứng trong dữ liệu.']
};
const names = {
  age:'Nhóm tuổi', gender:'Giới tính', race:'Chủng tộc trong dữ liệu', admission_type_id:'Loại nhập viện',
  admission_source_id:'Nguồn tiếp nhận', number_outpatient:'Lượt ngoại trú năm trước',
  number_emergency:'Lượt cấp cứu năm trước', number_inpatient:'Lượt nội trú năm trước',
  medical_specialty:'Chuyên khoa tiếp nhận', discharge_disposition_id:'Hình thức xuất viện',
  diag_1:'Chẩn đoán chính (ICD-9)', diag_2:'Chẩn đoán 2 (ICD-9)', diag_3:'Chẩn đoán 3 (ICD-9)',
  time_in_hospital:'Số ngày của đợt điều trị', num_lab_procedures:'Số xét nghiệm', num_procedures:'Số thủ thuật',
  num_medications:'Số thuốc trong đợt', number_diagnoses:'Tổng số chẩn đoán',
  max_glu_serum:'Glucose huyết thanh', A1Cresult:'Kết quả HbA1c', change:'Thay đổi thuốc đái tháo đường',
  diabetesMed:'Có dùng thuốc đái tháo đường', insulin:'Insulin', metformin:'Metformin'
};
const groupNames = {Circulatory:'Tuần hoàn',Respiratory:'Hô hấp',Digestive:'Tiêu hóa',Diabetes:'Đái tháo đường',
  Injury:'Chấn thương / ngộ độc',Musculoskeletal:'Cơ xương',Genitourinary:'Tiết niệu / sinh dục',
  Neoplasms:'Khối u',Other:'Khác',Missing:'Thiếu mã'};
const format = (n, digits=2) => Number(n).toLocaleString('vi-VN',{maximumFractionDigits:digits});
const percent = n => format(Number(n)*100,2)+'%';
const el = (tag, text, className) => {const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(className)e.className=className;return e;};

async function api(path, body) {
  const response = await fetch(path, body === undefined ? {} : {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)
  });
  const result = await response.json();
  if(!response.ok) throw new Error(result.error || 'Không xử lý được yêu cầu.');
  return result;
}

function field(container, name, options={}) {
  const form=container.closest('form');const id=form.id+'-'+name;
  const wrapper=el('div',undefined,'field');const label=el('label',names[name]||name);label.htmlFor=id;
  let input;
  if(options.options){
    input=document.createElement('select');
    options.options.forEach(([value,text])=>{const option=el('option',text);option.value=value;input.appendChild(option);});
  }else{
    input=document.createElement('input');input.type=options.type||'text';
    if(input.type==='number'){input.min='0';input.step='1';}
  }
  input.name=name;input.id=id;input.required=options.required!==false;
  if(options.min!==undefined)input.min=String(options.min);
  if(options.max!==undefined)input.max=String(options.max);
  wrapper.append(label,input);
  if(options.help)wrapper.appendChild(el('small',options.help));
  container.appendChild(wrapper);
}

function mappingOptions(name){
  const vi = {
    admission_type_id:{'1':'Cấp cứu','2':'Khẩn','3':'Theo kế hoạch','4':'Sơ sinh','5':'Chưa có thông tin','6':'Không xác định','7':'Trung tâm chấn thương','8':'Chưa ánh xạ'},
    admission_source_id:{'1':'Bác sĩ chuyển đến','2':'Phòng khám chuyển đến','4':'Chuyển từ bệnh viện','5':'Chuyển từ cơ sở điều dưỡng','6':'Chuyển từ cơ sở y tế khác','7':'Khoa cấp cứu','9':'Chưa có thông tin','17':'Không xác định'},
    discharge_disposition_id:{'1':'Xuất viện về nhà','2':'Chuyển bệnh viện ngắn hạn','3':'Chuyển cơ sở điều dưỡng','6':'Về nhà có chăm sóc y tế','7':'Tự rời viện'}
  };
  return Object.entries(metadata.mapping[name]).filter(([code])=>name!=='discharge_disposition_id'||!['11','19','20','21','13','14'].includes(code))
    .sort((a,b)=>Number(a[0])-Number(b[0])).map(([code,text])=>[code,code+' · '+(vi[name]?.[code]||text)]);
}

function admissionFields(container){
  field(container,'age',{options:Array.from({length:10},(_,i)=>['['+(i*10)+'-'+((i+1)*10)+')',i*10+'–'+((i+1)*10-1)+' tuổi'])});
  field(container,'gender',{options:[['Female','Nữ'],['Male','Nam'],['Unknown/Invalid','Chưa xác định']]});
  field(container,'race',{options:[['Caucasian','Caucasian'],['AfricanAmerican','AfricanAmerican'],['Hispanic','Hispanic'],['Asian','Asian'],['Other','Khác'],['?','Thiếu thông tin']]});
  field(container,'admission_type_id',{options:mappingOptions('admission_type_id')});
  field(container,'admission_source_id',{options:mappingOptions('admission_source_id')});
  ['number_outpatient','number_emergency','number_inpatient'].forEach(name=>field(container,name,{type:'number'}));
}

function drugField(container,name){
  field(container,name,{options:[['No','Không dùng'],['Steady','Giữ liều'],['Up','Tăng liều'],['Down','Giảm liều']]});
}

function populate(form, task, index){
  const record=metadata.examples[task][index % metadata.examples[task].length];
  for(const [name,value] of Object.entries(record)){
    const input=form.elements.namedItem(name);if(input)input.value=value;
  }
  form.dataset.sampleIndex=String(index);
}

function formRecord(form){
  return Object.fromEntries([...new FormData(form).entries()].filter(([name])=>!name.startsWith('_')));
}

function startResult(target){target.replaceChildren(el('div','Đang chạy mô hình…','busy'));}
function errorResult(target,error){target.replaceChildren(el('h2','Chưa thực hiện được'),el('div',error.message,'error'));}

function scrollResultIntoView(target){
  if(!window.matchMedia('(max-width: 1140px)').matches)return;
  const reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  requestAnimationFrame(()=>target.scrollIntoView({behavior:reduced?'auto':'smooth',block:'start'}));
}

async function submit(form,target,action){
  if(!metadata){errorResult(target,new Error('Mô hình chưa sẵn sàng. Kiểm tra cửa sổ chạy ứng dụng.'));return;}
  const button=form.querySelector('button[type=submit]');const label=button.textContent;
  button.disabled=true;button.textContent='Đang xử lý…';startResult(target);
  try{await action();scrollResultIntoView(target);}catch(error){errorResult(target,error);scrollResultIntoView(target);}finally{button.disabled=false;button.textContent=label;}
}

function download(content,name){
  const url=URL.createObjectURL(new Blob(['\ufeff',content],{type:'text/csv;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function downloadButton(target,result,name){
  const button=el('button','Tải kết quả CSV','download');button.type='button';button.addEventListener('click',()=>download(result.csv,name));target.appendChild(button);
}
function modelDetails(target,result){
  const details=document.createElement('details');details.appendChild(el('summary','Mô hình và nguồn kết quả'));
  details.appendChild(el('p','Mô hình: '+result.model.model,'result-note'));
  details.appendChild(el('p',result.model.evaluation_note||(result.model.extension_id?'Mô hình LOS mở rộng, được chọn trên development; chưa đánh giá test độc lập.':'Mô hình được chọn trong lượt thực nghiệm ban đầu.'),'result-note'));
  target.appendChild(details);
}
function renderTable(target,rows,columns){
  const wrap=el('div',undefined,'table-wrap');const table=document.createElement('table');const head=table.createTHead().insertRow();
  columns.forEach(([key,label])=>head.appendChild(el('th',label)));
  const body=table.createTBody();rows.forEach(row=>{const tr=body.insertRow();columns.forEach(([key])=>{const value=row[key];tr.insertCell().textContent=value===null||value===undefined?'—':typeof value==='number'?format(value,4):String(value);});});
  wrap.appendChild(table);target.appendChild(wrap);
}

function renderLos(target,result){
  const p=result.predictions[0];const value=p.predicted_days;target.replaceChildren(el('div','Đã tính dự báo','result-eyebrow'));
  const big=el('div',format(value,1)+' ','big-result');big.appendChild(el('span','ngày'));target.appendChild(big);
  target.appendChild(el('h2','Thời gian nằm viện ước lượng'));
  if(p.interval_low_80!==undefined&&p.interval_high_80!==undefined){
    const box=el('div',undefined,'conformal-box');
    const head=el('div',undefined,'conformal-head');
    head.append(el('strong','Khoảng dự báo Conformal Mondrian 80%'),el('span',format(p.interval_low_80,1)+' – '+format(p.interval_high_80,1)+' ngày','conformal-range'));
    box.appendChild(head);
    const bar=el('div',undefined,'range-bar');
    const pctPos=v=>Math.max(0,Math.min(100,((Number(v)-1)/13)*100));
    const band=el('div',undefined,'range-band');
    const left=pctPos(p.interval_low_80);const right=pctPos(p.interval_high_80);
    band.style.left=left+'%';band.style.width=Math.max(2,right-left)+'%';
    const dot=el('div',undefined,'range-dot');dot.style.left=pctPos(value)+'%';dot.title='Dự báo điểm: '+format(value,1)+' ngày';
    bar.append(band,dot);box.appendChild(bar);
    const ticks=el('div',undefined,'range-ticks');ticks.append(el('span','1 ngày'),el('span','7 ngày'),el('span','14 ngày'));box.appendChild(ticks);
    const cov=p.interval_coverage_oof!==undefined?percent(p.interval_coverage_oof):'~80%';
    box.appendChild(el('small','Khoảng dự báo ước lượng bằng Mondrian Conformal theo tầng dự báo trên 5-fold development OOF (độ phủ thực nghiệm tầng này: '+cov+'). Chú ý: các ca biến chứng phát sinh sau nhập viện vẫn khó dự báo sớm chỉ từ 8 biến ban đầu.'));
    target.appendChild(box);
  }
  target.appendChild(el('p','Dự báo dùng tám biến nhập viện. Số ngày được giữ trong phạm vi 1–14 của bộ dữ liệu.','result-note'));
  if(result.model.model==='dummy')target.appendChild(el('p','Bạn đang dùng baseline trung vị: mô hình này trả cùng một giá trị cho mọi hồ sơ.','result-callout'));
  downloadButton(target,result,'du-bao-ngay-nam-vien.csv');modelDetails(target,result);
}

function tierClassName(tier){
  if(!tier)return 'tier-pill tier-base';
  if(tier.startsWith('Top 5%'))return 'tier-pill tier-5';
  if(tier.startsWith('Top 10%'))return 'tier-pill tier-10';
  if(tier.startsWith('Top 20%'))return 'tier-pill tier-20';
  return 'tier-pill tier-base';
}

function nearestOperatingPoint(curve, threshold){
  if(!curve||!curve.length)return null;
  let best=curve[0];let bestDiff=Math.abs(curve[0].threshold-threshold);
  for(const pt of curve){
    const d=Math.abs(pt.threshold-threshold);
    if(d<bestDiff){best=pt;bestDiff=d;}
  }
  return best;
}

function renderReadmission(target,result){
  const p=result.predictions[0];const labels={'<30':'Tái nhập viện dưới 30 ngày','>30':'Tái nhập viện trên 30 ngày','NO':'Chưa ghi nhận tái nhập viện'};
  target.replaceChildren(el('div','Đã chạy phân lớp & hiệu chỉnh rủi ro','result-eyebrow'),el('h2',labels[p.predicted_readmission],'result-title'));

  const calMeta=metadata?.calibration?.readmission||null;
  if(p.calibrated_prob_lt30!==undefined){
    const hero=el('div',undefined,'cal-hero');
    const top=el('div',undefined,'cal-hero-top');
    const left=el('div');
    left.append(el('div','Xác suất hiệu chỉnh Platt (<30 ngày)','cal-label'),el('div',percent(p.calibrated_prob_lt30),'cal-prob'));
    top.append(left,el('span',p.risk_tier||'Cơ bản',tierClassName(p.risk_tier)));
    hero.appendChild(top);
    if(calMeta?.platt){
      hero.appendChild(el('small','Hiệu chỉnh Platt 5-fold OOF trên development (ECE giảm từ '+format(calMeta.platt.oof_ece_before,4)+' xuống '+format(calMeta.platt.oof_ece_after,4)+', Brier '+format(calMeta.platt.oof_brier_after,4)+').'));
    }
    target.appendChild(hero);

    if(calMeta?.operating_curve?.length){
      const tbox=el('div',undefined,'threshold-box');
      const thead=el('div',undefined,'threshold-head');
      const tlabel=el('strong','Ngưỡng cảnh báo can thiệp: 15%');
      const badge=el('span','','decision-badge');
      thead.append(tlabel,badge);
      const slider=document.createElement('input');
      slider.type='range';slider.min='5';slider.max='40';slider.step='1';slider.value='15';slider.className='threshold-slider';
      slider.setAttribute('aria-label','Ngưỡng xác suất can thiệp tái nhập viện dưới 30 ngày');
      const kpiGrid=el('div',undefined,'kpi-4');
      const updateThreshold=()=>{
        const th=Number(slider.value)/100;
        tlabel.textContent='Ngưỡng cảnh báo can thiệp: '+slider.value+'%';
        const flagged=Number(p.calibrated_prob_lt30)>=th;
        badge.textContent=flagged?'CẢNH BÁO CAN THIỆP':'THEO DÕI THƯỜNG QUY';
        badge.className='decision-badge '+(flagged?'decision-flag':'decision-ok');
        const pt=nearestOperatingPoint(calMeta.operating_curve,th);
        kpiGrid.replaceChildren();
        if(pt){
          [[percent(pt.recall),'Recall (<30) OOF'],[percent(pt.precision),'Precision (<30) OOF'],
           [percent(pt.flagged_rate),'Tỷ lệ hồ sơ gắn cờ'],[format(pt.lift,2)+'× · tránh '+format(pt.interventions_avoided_per_100,1)+'/100','Lift & Lợi ích ròng (DCA)']]
          .forEach(([v,lbl])=>{const c=el('div',undefined,'kpi-card');c.append(el('strong',v),el('span',lbl));kpiGrid.appendChild(c);});
        }
      };
      slider.addEventListener('input',updateThreshold);
      updateThreshold();
      tbox.append(thead,slider,kpiGrid,el('small','Kéo thanh trượt để mô phỏng điểm vận hành theo năng lực chăm sóc sau xuất viện của bệnh viện (dữ liệu Decision Curve 5-fold OOF).'));
      target.appendChild(tbox);
    }
  }

  target.appendChild(el('h3','Điểm thô của mô hình theo 3 lớp'));
  [['<30','score_lt30'],['>30','score_gt30'],['NO','score_no']].forEach(([label,key])=>{
    const row=el('div',undefined,'score-row'+(label===p.predicted_readmission?' winner':''));const heading=el('div',undefined,'score-label');
    heading.append(el('span',labels[label]),el('strong',percent(p[key])));const track=el('div',undefined,'score-track');const bar=el('div',undefined,'score-fill');bar.style.width=(100*p[key])+'%';track.appendChild(bar);row.append(heading,track);target.appendChild(row);
  });

  if(result.local_explanation?.factors?.length){
    const fsec=el('div',undefined,'factor-section');
    fsec.appendChild(el('h3','Top yếu tố ảnh hưởng đến rủi ro <30 của hồ sơ này'));
    const maxAbs=Math.max(...result.local_explanation.factors.map(f=>Math.abs(f.impact)),1e-4);
    const isProb=result.local_explanation.unit==='prob_delta';
    result.local_explanation.factors.forEach(f=>{
      const r=el('div',undefined,'factor-row');
      const m=el('div',undefined,'factor-meta');
      const left=el('span');left.append(document.createTextNode(f.label+' '),el('span','('+f.value+')','factor-val'));
      const sign=f.impact>=0?'+':'';
      const numText=isProb?(sign+format(f.impact*100,2)+' đ%'):(sign+format(f.impact,3));
      const dir=f.direction==='increase'?'up':'down';
      m.append(left,el('span',numText,'factor-num '+dir));
      const track=el('div',undefined,'factor-track');const bar=el('div',undefined,'factor-bar '+dir);
      bar.style.width=Math.max(4,Math.min(100,(Math.abs(f.impact)/maxAbs)*100))+'%';
      track.appendChild(bar);r.append(m,track);fsec.appendChild(r);
    });
    fsec.appendChild(el('small','Phương pháp: '+result.local_explanation.method+'. Thanh đỏ đẩy rủi ro <30 tăng lên; thanh xanh kéo rủi ro giảm xuống.'));
    target.appendChild(fsec);
  }

  target.appendChild(el('p','Điểm 3 lớp ở trên là đầu ra thô từ mô hình (đã cân bằng lớp); xác suất hiệu chỉnh Platt phía trên là ước lượng 5-fold development OOF, không phải chẩn đoán lâm sàng. NO chỉ nghĩa là chưa ghi nhận tái nhập viện trong nguồn.','result-note'));
  downloadButton(target,result,'du-bao-tai-nhap-vien.csv');modelDetails(target,result);
}

function renderCluster(target,result){
  const profile=result.profile;target.replaceChildren(el('div','Đã so sánh với các medoid','result-eyebrow'),el('h2','Hồ sơ thuộc cụm '+result.cluster,'result-title'));
  target.appendChild(el('p','Khoảng cách tới hồ sơ đại diện: '+format(result.distance,4)+'. Khoảng cách càng nhỏ, hồ sơ càng gần.','result-note'));
  const box=el('div',undefined,'result-callout');box.appendChild(el('strong','Đặc điểm lịch sử của cụm'));
  box.appendChild(el('p',format(profile.early_events,0)+' / '+format(profile.eligible_readmission_encounters,0)+' lượt đủ điều kiện có nhãn <30 ('+percent(profile.early_rate)+').'));
  box.appendChild(el('p','Đây là tỷ lệ của nhóm trong development, không phải xác suất của hồ sơ bạn nhập.'));target.appendChild(box);
  renderTable(target,result.distances.map((distance,cluster)=>({cluster,distance})),[['cluster','Cụm'],['distance','Khoảng cách Gower']]);
  const details=document.createElement('details');details.appendChild(el('summary','Xem hồ sơ đại diện của cụm'));
  renderTable(details,Object.entries(result.representative).map(([key,value])=>({feature:names[key]||key,value})),[['feature','Thông tin'],['value','Giá trị']]);target.appendChild(details);
  target.appendChild(el('p',result.interpretation,'result-note'));
}

function renderRules(target,result){
  target.replaceChildren(el('div','Đã tra các luật cố định','result-eyebrow'),el('h2',result.rules.length?'Tìm thấy '+result.rules.length+' luật liên quan':'Chưa có luật phù hợp','result-title'));
  renderTable(target,result.mapping.map(row=>({code:row.code,group:groupNames[row.group]||row.group})),[['code','Mã đã nhập'],['group','Nhóm bệnh']]);
  result.rules.forEach(rule=>{
    const box=el('div',undefined,'rule-box');box.appendChild(el('div',rule.antecedent+' → '+rule.consequent,'rule-code'));
    const metrics=el('div',undefined,'mini-grid');
    [[percent(rule.support),'Support'],[percent(rule.confidence),'Confidence'],[format(rule.lift,2),'Lift']].forEach(([v,label])=>{const card=el('div');card.append(el('strong',v),el('span',label));metrics.appendChild(card);});
    box.append(metrics,el('p','Số lượt hỗ trợ trên test: '+format(rule.support_count,0)+'.'));
    if(rule.already_recorded)box.appendChild(el('p','Mã ở vế phải đã có trong các mã bạn nhập.','helper'));target.appendChild(box);
  });
  if(!result.rules.length)target.appendChild(el('p',result.total_frozen_rules===0?'Cấp nhóm bệnh không có luật đạt đồng thời các ngưỡng trong thực nghiệm.':'Không có luật đã chốt nào có vế trái nằm trong các mã bạn nhập.'));
  target.appendChild(el('p','Luật mô tả các mã được ghi cùng lượt trong dữ liệu lịch sử. Đây không phải chẩn đoán bổ sung cho người bệnh và không chứng minh quan hệ nhân quả.','result-note'));
}

document.querySelectorAll('.nav-button').forEach(button=>button.addEventListener('click',()=>{
  const page=button.dataset.page;document.querySelectorAll('.page').forEach(panel=>panel.hidden=panel.id!=='page-'+page);
  document.querySelectorAll('.nav-button').forEach(b=>{b.classList.toggle('active',b===button);b.setAttribute('aria-pressed',String(b===button));});
  document.getElementById('page-title').textContent=titles[page][0];document.getElementById('page-description').textContent=titles[page][1];
  if(window.matchMedia('(max-width: 820px)').matches)window.scrollTo({top:0,behavior:'auto'});
}));

document.getElementById('los-form').addEventListener('submit',event=>{
  event.preventDefault();const form=event.currentTarget;const target=document.getElementById('los-result');
  submit(form,target,async()=>renderLos(target,await api('/api/predict',{task:'los',record:formRecord(form),model:form.elements.namedItem('_model').value})));
});
document.getElementById('readmission-form').addEventListener('submit',event=>{
  event.preventDefault();const form=event.currentTarget;const target=document.getElementById('readmission-result');
  submit(form,target,async()=>renderReadmission(target,await api('/api/predict',{task:'readmission',record:formRecord(form)})));
});
document.getElementById('cluster-form').addEventListener('submit',event=>{
  event.preventDefault();const form=event.currentTarget;const target=document.getElementById('cluster-result');
  submit(form,target,async()=>renderCluster(target,await api('/api/cluster',{record:formRecord(form)})));
});
document.getElementById('rules-form').addEventListener('submit',event=>{
  event.preventDefault();const form=event.currentTarget;const target=document.getElementById('rules-result');const values=new FormData(form);
  submit(form,target,async()=>renderRules(target,await api('/api/rules',{codes:[values.get('code1'),values.get('code2'),values.get('code3')],level:values.get('level')})));
});
document.getElementById('batch-form').addEventListener('submit',event=>{
  event.preventDefault();const form=event.currentTarget;const target=document.getElementById('batch-result');
  submit(form,target,async()=>{
    const file=document.getElementById('batch-file').files[0];if(!file)throw new Error('Chọn một tệp CSV trước.');
    if(file.size>2*1024*1024)throw new Error('Tệp CSV phải nhỏ hơn 2 MB.');
    const result=await api('/api/batch',{task:document.getElementById('batch-task').value,model:document.getElementById('batch-model').value,csv:await file.text()});
    target.replaceChildren(el('div','Dự báo theo lô hoàn tất','result-eyebrow'),el('h2','Đã xử lý '+format(result.rows,0)+' hồ sơ','result-title'));
    downloadButton(target,result,'ket-qua-du-bao.csv');
    if(result.rows>20)target.appendChild(el('p','Xem trước 20 dòng. Tệp tải xuống chứa toàn bộ kết quả.','result-note'));
    renderTable(target,result.predictions.slice(0,20),Object.keys(result.predictions[0]).map(key=>[key,key]));modelDetails(target,result);
  });
});
document.getElementById('batch-task').addEventListener('change',event=>document.getElementById('batch-model-field').hidden=event.target.value!=='los');
document.getElementById('download-template').addEventListener('click',async()=>{
  try{const task=document.getElementById('batch-task').value;const response=await fetch('/api/template?task='+task);if(!response.ok)throw new Error('Không tải được mẫu CSV.');download(await response.text(),task==='los'?'mau-nhap-vien.csv':'mau-xuat-vien.csv');}
  catch(error){errorResult(document.getElementById('batch-result'),error);}
});

async function initialize(){
  try{
    metadata=await api('/api/metadata');
    document.querySelectorAll('.admission-fields').forEach(admissionFields);
    const discharge=document.querySelector('.discharge-fields');field(discharge,'medical_specialty');
    field(discharge,'discharge_disposition_id',{options:mappingOptions('discharge_disposition_id')});
    ['diag_1','diag_2','diag_3'].forEach(name=>field(discharge,name,{required:false}));
    const treatment=document.querySelector('.treatment-fields');
    ['time_in_hospital','num_lab_procedures','num_procedures','num_medications','number_diagnoses'].forEach(name=>field(treatment,name,{type:'number',...(name==='time_in_hospital'?{min:1,max:14}:{})}));
    field(treatment,'max_glu_serum',{options:[['None','Chưa làm xét nghiệm'],['Norm','Bình thường'],['>200','Trên 200'],['>300','Trên 300']]});
    field(treatment,'A1Cresult',{options:[['None','Chưa làm xét nghiệm'],['Norm','Bình thường'],['>7','Trên 7'],['>8','Trên 8']]});
    field(treatment,'change',{options:[['No','Không'],['Ch','Có']]});field(treatment,'diabetesMed',{options:[['Yes','Có'],['No','Không']]});
    metadata.drugs.forEach(name=>drugField(document.querySelector(['insulin','metformin'].includes(name)?'.main-drug-fields':'.other-drug-fields'),name));
    ['los-form','cluster-form'].forEach(id=>populate(document.getElementById(id),'los',0));populate(document.getElementById('readmission-form'),'readmission',0);
    document.querySelectorAll('.sample-button').forEach(button=>button.addEventListener('click',()=>{const form=document.getElementById(button.dataset.form);populate(form,button.dataset.task,Number(form.dataset.sampleIndex||0)+1);}));
    if(metadata.reports?.final){document.getElementById('link-final-report').hidden=false;const mf=document.getElementById('m-link-final');if(mf)mf.hidden=false;}
    if(metadata.reports?.slides){document.getElementById('link-slides').hidden=false;const ms=document.getElementById('m-link-slides');if(ms)ms.hidden=false;}
    document.getElementById('connection').textContent='Mô hình đã nạp · sẵn sàng';
  }catch(error){
    const target=document.getElementById('startup-error');target.hidden=false;
    const local=location.protocol==='file:'||['127.0.0.1','localhost'].includes(location.hostname);
    target.textContent=(local?'Chưa kết nối được ứng dụng. Chạy start_demo.cmd rồi mở http://127.0.0.1:8765. ':'Chưa kết nối được máy chủ demo. Thử tải lại trang hoặc báo cho người chia sẻ link. ')+'Chi tiết: '+error.message;
    document.getElementById('connection').textContent='Chưa kết nối được máy chủ';
  }
}
initialize();
