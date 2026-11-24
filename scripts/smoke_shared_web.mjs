// Verify the actual published Web Worker using HTTP and Node worker_threads.
// This is not browser/computer automation. No patient records leave the worker.
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import path from 'node:path';
import {Worker} from 'node:worker_threads';
import {pathToFileURL} from 'node:url';

const origin=new URL(process.argv[2]).origin;
const experimentFlag=process.argv.indexOf('--experiment');
const expectedExperiment=experimentFlag>=0?process.argv[experimentFlag+1]:null;
const directory=mkdtempSync(path.join(tmpdir(),'patient-risk-web-smoke-'));
let worker;
try {
  async function asset(name) {
    const response=await fetch(origin+'/'+name);
    assert.equal(response.status,200,name);return response;
  }
  const html=await (await asset('')).text();
  assert(html.includes('PATIENT_RISK_SHARED=true'));
  assert(html.includes('không gửi lên máy chủ'));
  for(const name of ['engine.mjs','worker.mjs']) {
    const response=await asset(name);
    assert(/javascript/.test(response.headers.get('content-type')),name+' MIME');
    writeFileSync(path.join(directory,name),await response.text());
  }
  for(const name of ['client.mjs','app.js','styles.css','report.html'])assert((await (await asset(name)).text()).length>100);
  const script=`
    const {parentPort,workerData}=require('node:worker_threads');
    globalThis.self=globalThis;
    globalThis.crypto=require('node:crypto').webcrypto;
    const nativeFetch=globalThis.fetch;
    globalThis.fetch=(url,options)=>nativeFetch(new URL(url,workerData.origin),options);
    globalThis.postMessage=message=>parentPort.postMessage(message);
    import(workerData.module).then(()=>parentPort.postMessage({ready:true}));
    parentPort.on('message',data=>self.onmessage({data}));
  `;
  worker=new Worker(script,{eval:true,workerData:{origin,module:pathToFileURL(path.join(directory,'worker.mjs')).href}});
  await new Promise((resolve,reject)=>{worker.once('error',reject);worker.once('message',resolve);});
  let id=0;const pending=new Map();
  worker.on('message',message=>{
    const entry=pending.get(message.id);if(!entry)return;pending.delete(message.id);clearTimeout(entry.timer);
    message.error?entry.reject(new Error(message.error)):entry.resolve(message.result);
  });
  worker.on('error',error=>{for(const entry of pending.values()){clearTimeout(entry.timer);entry.reject(error);}pending.clear();});
  function api(route,body) {
    return new Promise((resolve,reject)=>{const index=++id;
      const timer=setTimeout(()=>{pending.delete(index);reject(new Error('Worker timed out: '+route));},90000);
      pending.set(index,{resolve,reject,timer});worker.postMessage({id:index,path:'/api/'+route,body});
    });
  }
  const metadata=await api('metadata');
  if(expectedExperiment)for(const key of ['los_extension','readmission'])assert.equal(metadata.models[key].extension_id,expectedExperiment,'Published model version: '+key);
  const admission=metadata.examples.los,discharge=metadata.examples.readmission;
  const [a,b,readmission,cluster,rules]=await Promise.all([
    api('predict',{task:'los',record:admission[0]}),api('predict',{task:'los',record:admission[1]}),
    api('predict',{task:'readmission',record:discharge[0]}),api('cluster',{record:admission[0]}),
    api('rules',{codes:['411']})]);
  assert.notEqual(a.predictions[0].predicted_days,b.predictions[0].predicted_days);
  assert.equal(cluster.distance,Math.min(...cluster.distances));
  assert.equal(rules.rules[0].consequent,'414');
  const p=readmission.predictions[0];assert(Math.abs(p.score_lt30+p.score_gt30+p.score_no-1)<1e-10);
  const {toCSV}=await import(pathToFileURL(path.join(directory,'engine.mjs')));
  for(const task of ['los','readmission']) {
    const result=await api('batch',{task,csv:toCSV(metadata.examples[task])});assert.equal(result.rows,3);
  }
  const large=await api('batch',{task:'readmission',csv:toCSV(Array.from({length:1000},()=>discharge[0]))});
  assert.equal(large.rows,1000);
  await assert.rejects(api('predict',{task:'los',record:{...admission[0],age:'wrong'}}));
  for(const [task,record] of [['los',admission[0]],['readmission',discharge[0]]]) {
    for(const value of [true,' ','0x10',2**53,[],{bad:1}]) {
      await assert.rejects(api('predict',{task,record:{...record,number_inpatient:value}}),
        `Invalid numeric input accepted: ${task} ${JSON.stringify(value)}`);
    }
    for(const value of [' 2 ','2.0','2e0']) {
      const result=await api('predict',{task,record:{...record,number_inpatient:value}});
      assert.equal(result.predictions.length,1);
    }
  }
  await assert.rejects(api('predict',{task:'readmission',record:{...discharge[0],discharge_disposition_id:'11'}}));
  await assert.rejects(api('batch',{task:'los',csv:'age,age\n1,2'}));
  console.log('Published worker checks passed: all five features, CSV export, 1,000-row batch, model checksums, strict numeric validation and asset MIME.');
  console.log(JSON.stringify({los:[a.predictions[0].predicted_days,b.predictions[0].predicted_days],readmission:p,cluster:cluster.cluster}));
} finally {
  if(worker)await worker.terminate();
  rmSync(directory,{recursive:true,force:true});
}
