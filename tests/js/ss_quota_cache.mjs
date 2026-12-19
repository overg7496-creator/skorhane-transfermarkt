// SportScore koruma yanıtı (19 Ara): basketbol listesi kota korumasındayken no-store dönüyor, her açılış ~0,8 sn bekliyordu.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skt-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const J=(b,s=200)=>new Response(JSON.stringify(b),{status:s,headers:{'content-type':'application/json'}});
let ssCalls=0;
globalThis.fetch=async(u)=>{const s=String(u&&u.url||u);
  if(/sportscore\.com$/.test(new URL(s).hostname))ssCalls++;
  if(/rpc\/sk_cache_get/.test(s))return J(null);
  if(/sk_provider_stats/.test(s))return J([{provider:'sportscore',ok:99999,fail:0}]);
  if(/rpc\//.test(s))return J(null);
  if(/rest\/v1\//.test(s))return J([]);
  return J({});
};
const w=(await import(f)).default;
const kv={get:async k=>/ss|sportscore/i.test(k)?'99999':null,put:async()=>{},list:async()=>({keys:[]})};
const env={SPORTSCORE_API_KEY:'k',SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',SKORHANE_KV:kv};
const ctx={waitUntil(){},passThroughOnException(){}};
const r=await w.fetch(new Request('https://w.dev/basketball?date=2026-12-20'),env,ctx);const b=await r.json();
console.log(JSON.stringify({quotaLimited:!!b.quotaLimited,cc:r.headers.get('cache-control'),items:(b.items||[]).length,ssCalls}));process.exit(0);
