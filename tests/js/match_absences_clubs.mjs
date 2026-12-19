// /match-absences: Transfermarkt kulüp adı aksansız ve şehir ekli ("Genclerbirligi Ankara", "Corum FK").
// - Aksanlı + aksansız arama ile iki takım ilk sorguda bulunur (6.000 satırlık tam tarama yapılmaz).
// - Tek kelimelik ek farkı yalnız TEK aday varsa eşleşir; birden çok aday varsa taraf eşleşmemiş sayılır ve
//   hiçbir oyuncu o tarafa bağlanmaz ("eksik yok" gibi de gösterilmez: homeMatched=false).
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'ska-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const J=b=>new Response(JSON.stringify(b),{status:200,headers:{'content-type':'application/json'}});
let CLUBS=[],fullScans=0;
const ilike=(v,t)=>String(v).toLowerCase().includes(String(t).toLowerCase()); // PostgreSQL ilike: büyük/küçük harf duyarsız, aksan duyarlı
globalThis.fetch=async(u)=>{const s=decodeURIComponent(String(u&&u.url||u));
  if(/sk_cache_get|rpc\//.test(s))return J(null);
  if(/tm_profile_seed_memberships/.test(s)){
    const m=s.match(/or=\(([^)]*)\)/);
    if(!m){fullScans++;return J(/offset=0\b/.test(s)?CLUBS:[]);}
    const terms=m[1].split(',').map(x=>x.replace(/^club_name\.ilike\.\*/,'').replace(/\*$/,''));
    return J(/offset=0\b/.test(s)?CLUBS.filter(r=>terms.some(t=>ilike(r.club_name,t))):[]);
  }
  if(/tm_players\?/.test(s)){const ids=(s.match(/tm_id=in\.\(([^)]*)\)/)||[])[1]||'';return J(ids.split(',').map(id=>({tm_id:id,name:'P'+id,absences_payload:[],injuries_payload:[{injury:'Hamstring',fromDate:'2026-12-01',untilDate:'2027-01-10'}]})));}
  if(/tm_injuries\?/.test(s))return J([]);
  return J([]);
};
const w=(await import(f)).default;
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PLAYER_PROFILE_SUPABASE_URL:'https://p.supabase.co',PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY:'k'};
const ctx={waitUntil(){},passThroughOnException(){}};
const get=async qs=>{const r=await w.fetch(new Request('https://w.dev/match-absences?'+qs),env,ctx);return r.json();};
const mem=(id,club)=>({tm_id:String(id),player_name:'Oyuncu '+id,club_name:club,position:'',photo_url:'',competition_id:'TR1',season_id:'2026'});
const out={};
CLUBS=[mem(1,'Genclerbirligi Ankara'),mem(2,'Corum FK'),mem(3,'Ankaragücü')];fullScans=0;
const a=await get('date=2026-12-20&home=Gen%C3%A7lerbirli%C4%9Fi&away=%C3%87orum%20FK&code=tur.1&season=2026');
out.a={home:(a.home||[]).map(x=>x.id),away:(a.away||[]).map(x=>x.id),homeMatched:a.homeMatched,awayMatched:a.awayMatched,fullScans};
CLUBS=[mem(10,'Sivas Belediye'),mem(11,'Sivas Dort'),mem(12,'Corum FK')];fullScans=0;
const b=await get('date=2026-12-20&home=Sivas&away=%C3%87orum%20FK&code=tur.1&season=2026');
out.b={home:(b.home||[]).map(x=>x.id),away:(b.away||[]).map(x=>x.id),homeMatched:b.homeMatched,awayMatched:b.awayMatched};
console.log(JSON.stringify(out));
