// Portable inference for the fitted sklearn models. No fitting or network calls.
const missing = value => value === null || value === undefined || value === '' || value === '?';
const clip = (x, low, high) => Math.max(low, Math.min(high, x));
const fail = message => { throw new Error(message); };
const own = (object, key) => Object.hasOwn(object, key);
const recordObject = r => r && typeof r === 'object' && !Array.isArray(r);

export function diagnosisGroup(value) {
  if (missing(value)) return 'Missing';
  const text = String(value).trim().toUpperCase();
  if (/^[VE]/.test(text)) return 'Other';
  if (!/^\d{1,3}(?:\.\d+)?$/.test(text)) fail('Mã ICD-9 không hợp lệ: '+text);
  const number = Number(text.split('.')[0]);
  if (number === 250) return 'Diabetes';
  for (const [low, high, special, name] of [[390,459,785,'Circulatory'],[460,519,786,'Respiratory'],
    [520,579,787,'Digestive'],[800,999,null,'Injury'],[710,739,null,'Musculoskeletal'],
    [580,629,788,'Genitourinary'],[140,239,null,'Neoplasms']]) {
    if ((number >= low && number <= high) || number === special) return name;
  }
  return 'Other';
}

function integer(value, name) {
  const decimal = typeof value==='number' || (typeof value==='string' && /^\s*[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?\s*$/.test(value));
  if (missing(value) || !decimal || !Number.isSafeInteger(Number(value)) || Number(value) < 0) fail(name+' phải là số nguyên không âm hợp lệ.');
  return Number(value);
}

export function validate(record, task, spec) {
  if (!['los','readmission'].includes(task)) fail('Chọn chức năng los hoặc readmission.');
  if (!recordObject(record)) fail('Hồ sơ phải là một đối tượng dữ liệu.');
  const required = task === 'los' ? spec.metadata.admission_features : spec.metadata.discharge_features;
  const absent = required.filter(key => !own(record, key));
  if (absent.length) fail('Thiếu cột đầu vào: '+absent.join(', '));
  const clean = Object.fromEntries(required.map(key=>[key, missing(record[key]) ? null : record[key]]));
  if (!/^\[(?:0|[1-9]0)-(?:[1-9]0|100)\)$/.test(String(clean.age)) ||
      Number(String(clean.age).split('-')[1].slice(0,-1)) !== Number(String(clean.age).slice(1).split('-')[0])+10) {
    fail('age phải là nhóm tuổi như [60-70).');
  }
  clean.age = Number(clean.age.slice(1).split('-')[0])/10;
  for (const name of task === 'los' ? spec.prior : spec.counts) clean[name] = integer(clean[name], name);
  for (const name of ['admission_type_id','admission_source_id',...(task==='readmission'?['discharge_disposition_id']:[])]) {
    clean[name] = String(integer(clean[name],name));
  }
  if (task === 'readmission') {
    if (clean.time_in_hospital < 1 || clean.time_in_hospital > 14) fail('time_in_hospital phải từ 1 đến 14.');
    if (spec.excluded_discharges.includes(clean.discharge_disposition_id)) fail('Hồ sơ tử vong/hospice nằm ngoài cohort huấn luyện.');
    const levels = {max_glu_serum:['None','Norm','>200','>300'],A1Cresult:['None','Norm','>7','>8'],
      change:['Ch','No'],diabetesMed:['Yes','No'],
      ...Object.fromEntries(spec.metadata.drugs.map(name=>[name,['No','Steady','Up','Down']]))};
    for (const [name, allowed] of Object.entries(levels)) if (!allowed.includes(clean[name])) fail('Giá trị không hợp lệ: '+name);
    for (const key of ['diag_1','diag_2','diag_3']) clean[key+'_group'] = diagnosisGroup(clean[key]);
  }
  return clean;
}

function preprocess(record, model) {
  const result = model.numeric.map((name,i) => missing(record[name]) ? model.medians[i] : Number(record[name]));
  model.categorical.forEach((name,i) => {
    const value = missing(record[name]) ? 'Missing' : record[name];
    model.categories[i].forEach(category=>result.push(value===category ? 1 : 0));
  });
  return result;
}

export function infer(record, model, buffer) {
  if (model.kind === 'constant') return model.constant;
  // sklearn RF prediction converts inputs to float32. HGB keeps float64.
  const x = preprocess(record,model).map(v=>['random_forest','catboost'].includes(model.kind)?Math.fround(v):v);
  const data = new DataView(buffer);
  if (model.kind==='catboost') {
    const values=Array(model.outputs).fill(0);
    for(const tree of model.trees) {
      let leaf=0;
      for(let level=0;level<tree.features.length;level++)if(x[tree.features[level]]>tree.borders[level])leaf+=2**level;
      for(let i=0;i<model.outputs;i++)values[i]+=data.getFloat64(8*(tree.offset+leaf*model.outputs+i),true);
    }
    for(let i=0;i<values.length;i++)values[i]=model.scale*values[i]+model.bias[i];
    if(!model.classes.length)return clip(values[0],1,14);
    const maximum=Math.max(...values);const exponentials=values.map(v=>Math.exp(v-maximum));const sum=exponentials.reduce((a,b)=>a+b,0);
    return exponentials.map(v=>v/sum);
  }
  let prediction = model.baseline ?? 0;
  const scores = [0,0,0];
  for (const root of model.roots) {
    let index = root;
    while (true) {
      const offset = index * model.stride;
      const feature = data.getInt32(offset,true);
      if (feature < 0) {
        if (model.kind==='random_forest') for(let i=0;i<3;i++) scores[i]+=data.getFloat64(offset+24+8*i,true);
        else prediction+=data.getFloat64(offset+24,true);
        break;
      }
      const value = x[feature];
      const left = Number.isNaN(value) ? data.getUint32(offset+12,true)!==0 : value<=data.getFloat64(offset+16,true);
      index=root+data.getUint32(offset+(left?4:8),true);
    }
  }
  return model.kind==='random_forest' ? scores.map(v=>v/model.roots.length) : clip(prediction,1,14);
}

export function toCSV(rows) {
  if (!rows.length) return '';
  const fields = Object.keys(rows[0]);
  const quote = value => {const text=String(value ?? '');return /[",\r\n]/.test(text)?'"'+text.replaceAll('"','""')+'"':text;};
  return [fields,...rows.map(row=>fields.map(key=>row[key]))].map(row=>row.map(quote).join(',')).join('\n')+'\n';
}

export function parseCSV(text) {
  if (typeof text!=='string' || new TextEncoder().encode(text).length>2*1024*1024) fail('CSV phải nhỏ hơn 2 MB.');
  text=text.replace(/^\uFEFF/,'');
  const rows=[];let row=[],field='',quoted=false,endedQuote=false;
  const addField=()=>{row.push(field);field='';endedQuote=false;};
  const addRow=()=>{addField();if(row.some(value=>value!==''))rows.push(row);row=[];};
  for(let i=0;i<text.length;i++) {
    const char=text[i];
    if(quoted) {
      if(char==='"') {if(text[i+1]==='"'){field+='"';i++;}else{quoted=false;endedQuote=true;}}
      else field+=char;
    }else if(char===',' ) addField();
    else if(char==='\n'||char==='\r') {if(char==='\r'&&text[i+1]==='\n')i++;addRow();}
    else if(char==='"'&&field===''&&!endedQuote) quoted=true;
    else {if(endedQuote||char==='"')fail('CSV có dấu ngoặc kép không hợp lệ.');field+=char;}
  }
  if(quoted)fail('CSV có dấu ngoặc kép chưa đóng.');
  if(field!==''||row.length||endedQuote)addRow();
  const header=rows.shift();
  if(!header||header.some(v=>!v.trim())||new Set(header).size!==header.length)fail('CSV phải có tiêu đề cột duy nhất, không trống.');
  if(!rows.length||rows.length>1000)fail('CSV cần từ 1 đến 1000 hồ sơ.');
  return rows.map(values=>{if(values.length!==header.length)fail('Số cột CSV không khớp tiêu đề.');
    return Object.fromEntries(header.map((key,i)=>[key,values[i]]));});
}

function predict(spec, buffers, task, records, choice='extension') {
  if(!['los','readmission'].includes(task))fail('Chọn chức năng los hoặc readmission.');
  if(!Array.isArray(records)||!records.length||records.length>1000)fail('Cần từ 1 đến 1000 hồ sơ.');
  if(task==='los'&&!['initial','extension'].includes(choice))fail('Mô hình LOS không hợp lệ.');
  const key=task==='los'?'los_'+choice:'readmission';
  const columns=['encounter_id','patient_nbr'].filter(key=>records.some(row=>recordObject(row)&&own(row,key)));
  const predictions=records.map((record,index)=>{
    const clean=validate(record,task,spec);
    const output={input_row:index+1,...Object.fromEntries(columns.map(key=>[key,missing(record[key])?'':String(record[key])]))};
    const value=infer(clean,spec.models[key],buffers[key]);
    if(task==='los')output.predicted_days=value;
    else {
      const best=value.indexOf(Math.max(...value));
      output.predicted_readmission=spec.models[key].classes[best];
      for(const [label,name] of [['<30','score_lt30'],['>30','score_gt30'],['NO','score_no']]) {
        output[name]=value[spec.models[key].classes.indexOf(label)];
      }
    }
    return output;
  });
  return {task,model:spec.metadata.models[key],rows:predictions.length,predictions,csv:toCSV(predictions)};
}

function cluster(spec,record) {
  const clean=validate(record,'los',spec);
  const distances=spec.cluster.medoids.map(medoid=>{
    let total=0,count=0;
    for(const [name,kind,low,high] of spec.cluster.specs) {
      let a=clean[name],b=medoid[name];if(missing(a)||missing(b))continue;
      if(kind==='numeric') {
        if(spec.cluster.log_counts&&spec.prior.includes(name)){a=Math.log1p(a);b=Math.log1p(b);}
        total+=Math.abs(clip((a-low)/(high-low),0,1)-clip((b-low)/(high-low),0,1));
      }else total+=String(a)===String(b)?0:1;
      count++;
    }
    if(!count)fail('Hồ sơ thiếu thông tin để so sánh.');return total/count;
  });
  const closest=distances.indexOf(Math.min(...distances));
  const representative={...spec.cluster.medoids[closest]};const age=representative.age*10;representative.age=`[${age}-${age+10})`;
  return {cluster:closest,distance:distances[closest],distances,
    profile:spec.cluster.profiles.find(p=>p.cluster===closest),representative,
    interpretation:'Nhóm hồ sơ tương tự, chưa xác lập tầng rủi ro. Tỷ lệ của cụm là thống kê lịch sử, không phải rủi ro cá nhân.'};
}

function rules(spec,codes=[],level='icd3') {
  if(!['icd3','group'].includes(level)||!Array.isArray(codes)||codes.length>3)fail('Dùng tối đa ba mã chẩn đoán và cấp icd3/group.');
  const cleaned=codes.map(v=>String(v).trim()).filter(Boolean);
  const mapping=cleaned.map(code=>({code,group:diagnosisGroup(code)}));
  const basket=new Set(level==='icd3'?cleaned.filter(c=>/^\d/.test(c)).map(c=>c.split('.')[0].padStart(3,'0')):
    mapping.map(r=>r.group).filter(g=>!['Other','Missing'].includes(g)));
  const matched=spec.rules[level].filter(row=>row.antecedent.split('|').every(code=>basket.has(code))).map(row=>
    ({...row,already_recorded:row.consequent.split('|').every(code=>basket.has(code))}));
  return {mapping,basket:[...basket].sort(),rules:matched,total_frozen_rules:spec.rules[level].length,level};
}

export function execute(spec,buffers,path,body) {
  if(path==='/api/metadata')return spec.metadata;
  if(!recordObject(body))fail('Yêu cầu phải là một đối tượng JSON.');
  if(path==='/api/predict')return predict(spec,buffers,body.task,[body.record],body.model);
  if(path==='/api/batch')return predict(spec,buffers,body.task,parseCSV(body.csv),body.model);
  if(path==='/api/cluster')return cluster(spec,body.record);
  if(path==='/api/rules')return rules(spec,body.codes,body.level);
  fail('Chức năng không tồn tại.');
}
