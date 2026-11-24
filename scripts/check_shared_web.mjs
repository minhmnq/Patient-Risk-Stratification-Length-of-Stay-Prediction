// Read local parity cases from stdin. No browser automation or network access.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {pathToFileURL} from 'node:url';
import path from 'node:path';

const folder=path.resolve(process.argv[2]);
const {execute,parseCSV,toCSV}=await import(pathToFileURL(path.join(folder,'engine.mjs')));
const spec=JSON.parse(readFileSync(path.join(folder,'models.json'),'utf8'));
const buffers={};
for(const [name,model] of Object.entries(spec.models)) if(model.file) {
  const bytes=gunzipSync(readFileSync(path.join(folder,model.file)));
  buffers[name]=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
}
let input='';for await(const chunk of process.stdin)input+=chunk;
const cases=JSON.parse(input);
const results=cases.map(({path,body})=>{
  try{return {result:execute(spec,buffers,path,body)};}
  catch(error){return {error:error.message};}
});
const records=[{age:'[60-70)',specialty:'Nội, tổng quát',note:'Một "mẫu"\nchỉ để thử'},
  {age:'[20-30)',specialty:'',note:'Dòng khác\r\nTiếp tục'}];
assert.deepEqual(parseCSV('\uFEFF'+toCSV(records)),records);
for(const text of ['age,age\n1,2','age\n"bad','age,other\n1,2,3','age\n"a"x'])assert.throws(()=>parseCSV(text));
process.stdout.write(JSON.stringify(results));
