// Soğuk isolate'te /league?lite=1 kaç alt istek yapıyor? (Cloudflare ücretsiz plan sınırı 50; aşılırsa yanıt kalıcı
// önbelleğe yazılamaz ve her açılış yavaş kalır.) En kötü durum: hiçbir takımın logosu sağlayıcıda yok.
// Worker dosyası .mjs kopyası olarak içe aktarılır; ağ tamamen taklit edilir, gerçek istek yapılmaz.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skw-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const standings={children:[{name:'Lig',standings:{entries:Array.from({length:18},(_,i)=>({team:{id:String(100+i),displayName:'Takım '+i,logos:[]},stats:[{name:'points',value:40-i},{name:'rank',value:i+1}]}))}}]};
let puts=0;
globalThis.fetch=async (u)=>{const s=String(u&&u.url||u);
  if(/sk_cache_put/.test(s))puts++;
  if(/sk_cache_get/.test(s))return new Response('null',{status:200,headers:{'content-type':'application/json'}});
  if(/\/standings/.test(s))return new Response(JSON.stringify(standings),{status:200,headers:{'content-type':'application/json'}});
  return new Response('[]',{status:200,headers:{'content-type':'application/json'}});};
const w=(await import(f)).default;
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PITCH_API_KEY:'p'};
const out={};
for(const code of ['tur.1','ger.1']){
  const r=await w.fetch(new Request('https://w.dev/league?code='+code+'&season=2026&lite=1'),env,{waitUntil(){},passThroughOnException(){}});
  const b=await r.json();
  out[code]={status:r.status,sub:Number(r.headers.get('x-subrequests')),rows:(b.tables&&b.tables[0]&&b.tables[0].rows||[]).length};
}
out.cachePuts=puts;
console.log(JSON.stringify(out));
