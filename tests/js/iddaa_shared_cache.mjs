// İddaa (19 Ara): maç önü OddsPapi yanıtı kalıcı önbellekteki kalan süre kadar kenarda paylaşılır; iç alanlar JSON'a
// sızmaz; OddsPapi'ye istek gitmez (kalıcı kopyadan); canlı maç paylaşılmaz.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'ski-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const J=b=>new Response(JSON.stringify(b),{status:200,headers:{'content-type':'application/json'}});
let oddsCalls=0;
const stored={source:'iddaa',provider:'OddsPapi',available:true,isLive:false,fixtureId:'123',home:'Gençlerbirliği',away:'Çorum FK',markets:[{name:'Maç Sonucu',outcomes:[{name:'1',price:2.1}]}],totalMarkets:1};
globalThis.fetch=async(u)=>{const s=decodeURIComponent(String(u&&u.url||u));
  if(/oddspapi/.test(s)){oddsCalls++;return J([]);}
  if(/rpc\/sk_cache_get/.test(s))return J(/oddspapi:iddaa:match/.test(s)||true?{body:stored,expires_at:new Date(Date.now()+900e3).toISOString(),updated_at:new Date().toISOString()}:null);
  if(/rpc\//.test(s))return J(null);
  return J([]);
};
const kv={async get(){return null},async put(){},async list(){return {keys:[]}}};
const w=(await import(f)).default;
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PLAYER_PROFILE_SUPABASE_URL:'https://p.supabase.co',PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY:'k',ODDSPAPI_API_KEY:'k',SKOR_KV:kv,KV:kv};
const ctx={waitUntil(){},passThroughOnException(){}};
const get=async st=>{const r=await w.fetch(new Request('https://w.dev/iddaa-odds?home=Gen%C3%A7lerbirli%C4%9Fi&away=%C3%87orum%20FK&date=2026-12-20&status='+st+'&code=tur.1'),env,ctx);const t=await r.text();return {cc:r.headers.get('cache-control')||'',t};};
const ns=await get('NS');
const live=await get('1H');
const m=ns.cc.match(/max-age=(\d+)/);
console.log(JSON.stringify({nsShared:/^public/.test(ns.cc),maxAgeOk:!!m&&Number(m[1])>800&&Number(m[1])<=900,leak:/__left|__state/.test(ns.t),markets:(JSON.parse(ns.t).markets||[]).length,oddsCalls,liveShared:/^public/.test(live.cc)}));
process.exit(0);
