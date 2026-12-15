// /fixtures parça başına alt istek sayısı (Cloudflare ücretsiz plan sınırı 50). Ağ tamamen taklit edilir.
// Her parça ayrı bir "soğuk" çağrı gibi ölçülür: X-Subrequests başlığı o çağrının alt isteklerini verir.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skf-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
globalThis.fetch=async (u)=>{const s=String(u&&u.url||u);
  if(/sk_cache_get/.test(s))return new Response('null',{status:200,headers:{'content-type':'application/json'}});
  return new Response('{"events":[]}',{status:200,headers:{'content-type':'application/json'}});};
const w=(await import(f)).default;
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PITCH_API_KEY:'p'};
const ctx={waitUntil(){},passThroughOnException(){}};
const run=async(qs)=>{const r=await w.fetch(new Request('https://w.dev/fixtures?'+qs),env,ctx);const b=await r.json();return {sub:Number(r.headers.get('x-subrequests')),parts:b.parts,partSize:b.partSize||null}};
const out={legacy:[],small:[]};
// Farklı gün = önbellek ısınmamış parça
for(let p=0;p<4;p++)out.legacy.push(await run('date=2027-01-0'+(p+1)+'&part='+p));
for(let p=0;p<8;p++)out.small.push(await run('date=2027-02-0'+(p+1)+'&part='+p+'&size=20'));
out.outOfRange=await run('date=2027-03-01&part=8&size=20');
console.log(JSON.stringify(out));
