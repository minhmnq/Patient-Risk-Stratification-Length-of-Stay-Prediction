import {toCSV} from './engine.mjs';

let worker;
let nextId=0;
const pending=new Map();
export function api(path,body) {
  if(!worker) {
    worker=new Worker(new URL('./worker.mjs',import.meta.url),{type:'module'});
    worker.onmessage=({data})=>{
      const entry=pending.get(data.id);if(!entry)return;pending.delete(data.id);clearTimeout(entry.timer);
      if(data.error)entry.reject(new Error(data.error));else entry.resolve(data.result);
    };
    worker.onerror=()=>{
      for(const entry of pending.values()){clearTimeout(entry.timer);entry.reject(new Error('Không tải được bộ xử lý mô hình. Hãy tải lại trang.'));}
      pending.clear();worker.terminate();worker=null;
    };
  }
  return new Promise((resolve,reject)=>{
    const id=++nextId;
    const timer=setTimeout(()=>{pending.delete(id);reject(new Error('Tải hoặc tính mô hình quá lâu. Kiểm tra kết nối mạng và thử lại.'));},120000);
    pending.set(id,{resolve,reject,timer});worker.postMessage({id,path,body});
  });
}
export async function template(task) {
  const metadata=await api('/api/metadata');
  if(!Object.hasOwn(metadata.examples,task))throw new Error('Loại mẫu CSV không hợp lệ.');
  return toCSV(metadata.examples[task]);
}
