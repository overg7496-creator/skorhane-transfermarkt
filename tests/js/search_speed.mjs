// Arama hızı (19 Aralık 2026): Worker /search yolu taklit ağla çalıştırılır.
// - TheSportsDB 3 sn gecikse de type=all yanıtı ~0.9 sn'de döner, "partial" işaretlenir ve 60 sn'den uzun paylaşılmaz.
// - Süresi dolan sağlayıcı waitUntil ile tamamlanır; ardından gelen tam arama aynı sağlayıcıyı yeniden çağırmaz.
// - Hızlı oyuncu araması eski Supabase'e ve R2 arşivine gitmez; tam arama R2 arşivindeki (dizi biçimli) kaydı bulur.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'sks-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const calls=[];const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const J=(b)=>new Response(JSON.stringify(b),{status:200,headers:{'content-type':'application/json'}});
globalThis.fetch=async (u,init)=>{const s=String(u&&u.url||u);calls.push(s);
  if(/sk_cache_get/.test(s))return J(null);
  if(/rpc\/sk_cache_put|rpc\/sk_monitor|rpc\/sk_provider/.test(s))return J(null);
  if(/thesportsdb/.test(s)){await sleep(3000);return J({player:null,leagues:null,teams:null});}
  if(/old-profile|cbsspqhjkpvzceokjdhp/.test(s))return J([]);
  if(/rest\/v1\/rpc\/sk_tm_player_search/.test(s)){await sleep(30);return J([]);}
  if(/rest\/v1\/tm_players/.test(s)){await sleep(40);return J(/Arda/i.test(decodeURIComponent(s))?[{tm_id:861410,name:'Arda Güler',team_name:'Real Madrid',position:'Attacking Midfield',photo_url:''}]:[]);}
  if(/espn/.test(s)){await sleep(60);return J({items:[],results:[],sports:[]});}
  if(/wikipedia|wikidata/.test(s)){await sleep(50);return J({query:{search:[]},pages:[]});}
  if(/sportscore/.test(s)){await sleep(50);return J({players:[],teams:[]});}
  return J({});
};
const w=(await import(f)).default;
const r2={async get(key){if(/TS1\/players-index\.json$/.test(key))return {async json(){return {players:[{id:'424242',name:'Zdeněk Testovič',clubId:'1',clubName:'Slavia Praha'}]}}};return null;}};
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PLAYER_PROFILE_SUPABASE_URL:'https://p.supabase.co',PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY:'k',OLD_PROFILE_SUPABASE_SERVICE_ROLE_KEY:'k',R2_ARCHIVE:r2};
const pending=[];const ctx={waitUntil(p){pending.push(p)},passThroughOnException(){}};
const get=async(qs)=>{const t=Date.now();const r=await w.fetch(new Request('https://w.dev/search?'+qs),env,ctx);const b=await r.json();return {ms:Date.now()-t,cc:r.headers.get('cache-control')||'',b};};
const out={};
const all=await get('q=arda&type=all');
out.allMs=all.ms;out.allPartial=!!all.b.partial;out.allCC=all.cc;out.allPlayers=(all.b.sections&&all.b.sections.player||[]).map(x=>x.name);
await Promise.allSettled(pending.splice(0));
const tsdbBefore=calls.filter(s=>/thesportsdb/.test(s)).length;
const fast=await get('q=arda&type=player&fast=1');
out.fastMs=fast.ms;out.fastSources=fast.b.sources;
const callsBeforeFull=calls.length;
const full=await get('q=arda&type=player');
await Promise.allSettled(pending.splice(0));
out.fullMs=full.ms;out.tsdbCallsAfterWarm=calls.filter(s=>/thesportsdb/.test(s)).length-tsdbBefore;
out.fastTouchedArchive=calls.slice(0,callsBeforeFull).some(s=>/cbsspqhjkpvzceokjdhp/.test(s));
const z=await get('q=testovic&type=player');
await Promise.allSettled(pending.splice(0));
out.r2Found=(z.b.items||[]).some(x=>x.name==='Zdeněk Testovič');
const oldBefore=calls.filter(s=>/cbsspqhjkpvzceokjdhp/.test(s)).length;
const zf=await get('q=testovic2&type=player&fast=1');
await Promise.allSettled(pending.splice(0));
out.fastEmptyOldCalls=calls.filter(s=>/cbsspqhjkpvzceokjdhp/.test(s)).length-oldBefore;
out.fastR2=(zf.b.items||[]).length;
console.log(JSON.stringify(out));
process.exit(0);
