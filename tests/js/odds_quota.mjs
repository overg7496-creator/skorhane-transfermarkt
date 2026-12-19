// Madde 44: OddsPapi aylık 250 istek koruması (KV sayaç, günlük pay, 429 REQUEST_LIMIT_EXCEEDED). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'sko-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { oddsPapiJSON, opQuotaLoad, OP_Q };\n');
const store=new Map();const env={ODDSPAPI_KEY:'k',SKORHANE_KV:{get:async k=>store.has(k)?store.get(k):null,put:async(k,v)=>{store.set(k,v)}}};
let calls=0,mode='ok';
globalThis.fetch=async(u)=>{calls++;if(mode==='limit')return new Response(JSON.stringify({error:{code:'REQUEST_LIMIT_EXCEEDED'}}),{status:429});return new Response(JSON.stringify({data:[]}));};
const w=await import(f);const out={};
const now=new Date(),month=now.toISOString().slice(0,7),day=now.toISOString().slice(0,10);
await w.oddsPapiJSON(env,'fixtures',{});out.afterOne=[store.get('op:m:'+month),store.get('op:d:'+day)];
await w.oddsPapiJSON(env,'historical-odds',{});out.freeNotCounted=store.get('op:m:'+month);
store.set('op:m:'+month,'239');store.set('op:d:'+day,'0');w.OP_Q.loadedAt=0;w.OP_Q.m=0;w.OP_Q.d=0;
const q=await w.opQuotaLoad(env);out.cap=q.dailyCap>=1;
await w.oddsPapiJSON(env,'odds',{}).then(()=>out.at239='ok',e=>out.at239=e.quota?'quota':'err');
calls=0;await w.oddsPapiJSON(env,'odds',{}).then(()=>out.at240='ok',e=>out.at240=e.quota?'quota':'err');out.noCallAt240=calls===0;
store.set('op:m:'+month,'10');store.set('op:d:'+day,'0');w.OP_Q.loadedAt=0;w.OP_Q.m=0;w.OP_Q.d=0;mode='limit';
await w.oddsPapiJSON(env,'odds',{}).then(()=>out.limit='ok',e=>out.limit=e.quota?'quota':'err');out.lockedAfterLimit=Number(store.get('op:m:'+month))>=240;
console.log(JSON.stringify(out));
