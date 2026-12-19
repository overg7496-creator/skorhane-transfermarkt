// TheSportsDB 429 / yavaş yanıt (19 Ara canlı gezgin): kodu bilinmeyen maçın İstatistik sekmesi /pitch-match-statistics'i
// 9,1 sn bekliyordu (12 alt istek: 6 olay araması × 429'da 1,5 sn bekleyip yeniden deneme). 429'dan sonra 60 sn soğuma,
// olay aramasına süre bütçesi; API-Football'un "yalnız sakatlık" kural mesajı kullanıcıya hata diye gösterilmez.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skt-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const J=(b,s=200)=>new Response(JSON.stringify(b),{status:s,headers:{'content-type':'application/json'}});
let mode=process.argv[3]||'429',tsdbCalls=0,afCalls=0;
globalThis.fetch=async(u,init)=>{const s=String(u&&u.url||u);
  if(s.includes('thesportsdb.com')){tsdbCalls++;if(mode==='429')return J({error:'rate'},429);await new Promise(r=>setTimeout(r,1200));return J({events:null});}
  if(s.includes('api-sports.io')||s.includes('api-football')){afCalls++;return J({response:[]});}
  if(/rpc\//.test(s))return J(null);
  if(/rest\/v1\//.test(s))return J([]);
  return J({});
};
const w=(await import(f)).default;
const env={API_FOOTBALL_KEY:'k',SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k'};
const ctx={waitUntil(){},passThroughOnException(){}};
const get=async(home,away)=>{const t=Date.now();const r=await w.fetch(new Request('https://w.dev/pitch-match-statistics?id=&fixture=s%3Ax&home='+encodeURIComponent(home)+'&away='+encodeURIComponent(away)+'&homeId=h&awayId=a&date=2026-12-19T21%3A00%3A00%2B00%3A00&status=NS'),env,ctx);const b=await r.json();return {ms:Date.now()-t,b};};
const out={};
if(mode==='slow'){const t=Date.now();tsdbCalls=0;const r=await get('Old Road FC','Green City');console.log(JSON.stringify({slow:{tsdbCalls,withinBudget:Date.now()-t<5000,available:r.b.available}}));process.exit(0);}
tsdbCalls=0;let a=await get('Old Road FC','Green City');
out.rate={tsdbCalls,fast:a.ms<1000,available:a.b.available,policyMsg:/sakatlık/.test(a.b.message||''),afCalls};
tsdbCalls=0;a=await get('Other FC','Another City');
out.cooling={tsdbCalls,fast:a.ms<500};
console.log(JSON.stringify(out));process.exit(0);
