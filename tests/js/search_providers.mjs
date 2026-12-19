// Arama sağlayıcıları (19 Ara): TheSportsDB 429 verince 1,5 sn bekleyip yeniden denenmez ve 60 sn boyunca çağrılmaz;
// Transfermarkt ilike + aksansız RPC paralel çalışır (ardışık iki tur yok).
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skp-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const calls=[];const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const J=(b,st=200)=>new Response(JSON.stringify(b),{status:st,headers:{'content-type':'application/json'}});
globalThis.fetch=async(u)=>{const s=decodeURIComponent(String(u&&u.url||u));calls.push(s);
  if(/sk_cache_get|rpc\/sk_cache_put|rpc\/sk_monitor|rpc\/sk_provider/.test(s))return J(null);
  if(/thesportsdb/.test(s)){await sleep(20);return J({error:'rate'},429);}
  if(/rpc\/sk_tm_player_search/.test(s)){await sleep(300);return J([{tm_id:861410,name:'Arda Güler',team_name:'Real Madrid',position:'',photo_url:''}]);}
  if(/rest\/v1\/tm_players/.test(s)){await sleep(300);return J([]);}
  if(/espn/.test(s)){await sleep(30);return J({items:[],results:[],sports:[]});}
  return J([]);
};
const w=(await import(f)).default;
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PLAYER_PROFILE_SUPABASE_URL:'https://p.supabase.co',PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY:'k'};
const ctx={waitUntil(){},passThroughOnException(){}};
const get=async qs=>{const t=Date.now();const r=await w.fetch(new Request('https://w.dev/search?'+qs),env,ctx);const b=await r.json();return {ms:Date.now()-t,b};};
const a=await get('q=arda%20gul&type=player&fast=1');
const tsdbAfterFirst=calls.filter(s=>/thesportsdb/.test(s)).length;
const b=await get('q=kerem%20akturk&type=player&fast=1');
console.log(JSON.stringify({
  firstMs:a.ms,tmMs:a.b.timings&&a.b.timings.transfermarkt,tsdbMs:a.b.timings&&a.b.timings.thesportsdb,
  found:(a.b.items||[]).some(x=>x.name==='Arda Güler'),
  tsdbCallsFirst:tsdbAfterFirst,tsdbCallsSecond:calls.filter(s=>/thesportsdb/.test(s)).length-tsdbAfterFirst
}));
process.exit(0);
