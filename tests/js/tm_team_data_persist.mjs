// /tm-team-data kalıcı önbellek (19 Ara): taze kalıcı kopya yeniden hesaplanmadan döner; süresi dolmuş doğru kopya,
// yeniden hesap "bulunamadı" derse ezilmez (DB-STALE, paylaşılmaz).
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skt-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const J=b=>new Response(JSON.stringify(b),{status:200,headers:{'content-type':'application/json'}});
let STORED=null,dataCalls=0,puts=0;
globalThis.fetch=async(u,init)=>{const s=decodeURIComponent(String(u&&u.url||u));
  if(/rpc\/sk_cache_get/.test(s))return J(STORED);
  if(/rpc\/sk_cache_put/.test(s)){puts++;return J(null);}
  if(/rpc\//.test(s))return J(null);
  if(/sk_provider_stats/.test(s))return J([]); // 21 Ara: merkezî kota sayacı okuması (takım verisi değil)
  if(/rest\/v1\//.test(s)){dataCalls++;return J([]);}
  return J({});
};
const w=(await import(f)).default;
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PLAYER_PROFILE_SUPABASE_URL:'https://p.supabase.co',PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY:'k'};
const ctx={waitUntil(){},passThroughOnException(){}};
const good={found:true,team:{name:'Kocaelispor'},teamStats:{matches:16,wins:7},players:{}};
const get=async name=>{const r=await w.fetch(new Request('https://w.dev/tm-team-data?code=tur.1&season=2026&name='+name),env,ctx);return {cc:r.headers.get('cache-control')||'',x:r.headers.get('x-cache')||'',b:await r.json()};};
const out={};
STORED={body:good,expires_at:new Date(Date.now()+600e3).toISOString(),updated_at:new Date().toISOString()};dataCalls=0;
const a=await get('Kocaelispor');out.fresh={found:a.b.found,matches:a.b.teamStats&&a.b.teamStats.matches,x:a.x,dataCalls};
STORED={body:good,expires_at:new Date(Date.now()-60e3).toISOString(),updated_at:new Date(Date.now()-4000e3).toISOString()};dataCalls=0;puts=0;
const b=await get('Goztepe');out.expiredEmpty={found:b.b.found,matches:b.b.teamStats&&b.b.teamStats.matches,x:b.x,shared:/public/.test(b.cc),recomputed:dataCalls>0,puts};
console.log(JSON.stringify(out));process.exit(0);
