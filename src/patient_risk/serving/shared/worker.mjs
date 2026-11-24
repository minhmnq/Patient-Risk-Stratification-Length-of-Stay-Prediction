import {execute} from './engine.mjs';

let specPromise;
const pendingModels=new Map();
const buffers={};
async function specification() {
  if(!specPromise)specPromise=fetch('/models.json').then(response=>{
    if(!response.ok)throw new Error('Không tải được thông tin mô hình.');return response.json();
  }).catch(error=>{specPromise=null;throw error;});
  return specPromise;
}
async function load(key,spec) {
  if(!spec.models[key]?.file)return;
  if(!pendingModels.has(key))pendingModels.set(key,(async()=>{
    const response=await fetch('/'+spec.models[key].file);
    if(!response.ok)throw new Error('Không tải được mô hình. Hãy thử lại.');
    const compressed=await response.arrayBuffer();
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',compressed)),v=>v.toString(16).padStart(2,'0')).join('');
    if(hash!==spec.models[key].sha256)throw new Error('Mô hình không khớp checksum. Hãy tải lại trang.');
    if(typeof DecompressionStream==='undefined')throw new Error('Hãy dùng phiên bản Chrome, Edge, Firefox hoặc Safari mới có hỗ trợ giải nén gzip.');
    buffers[key]=await new Response(new Blob([compressed]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  })().catch(error=>{pendingModels.delete(key);throw error;}));
  await pendingModels.get(key);
}
self.onmessage=async({data:{id,path,body}})=>{
  try {
    const spec=await specification();
    if(['/api/predict','/api/batch'].includes(path)) {
      const key=body?.task==='los'?'los_'+(body.model??'extension'):'readmission';
      if(!Object.hasOwn(spec.models,key))throw new Error('Mô hình không hợp lệ.');
      await load(key,spec);
    }
    self.postMessage({id,result:execute(spec,buffers,path,body)});
  }catch(error){self.postMessage({id,error:error.message});}
};
