// /tm-team-data soğuk yol (19 Ara, canlıda Antalyaspor + tur.1 → HTTP 503 / CPU sınırı): ad tam eşleşmeyince ligin
// tüm kadro satırları payload JSON'uyla çekiliyordu. Artık ad taraması yalnız club_id,club_name alır; tam satırlar
// yalnız eşleşen kulüp için istenir. Sonuç aynı kalmalı (yakın ad eşleşmesi bulunur, başka kulübün oyuncusu bağlanmaz).
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skt-'));const f=path.join(tmp,'w.mjs');fs.copyFileSync(process.argv[2],f);
const J=b=>new Response(JSON.stringify(b),{status:200,headers:{'content-type':'application/json'}});
const ROWS=[];
for(let i=0;i<20;i++)ROWS.push({tm_id:String(1000+i),player_name:'Oyuncu '+i,club_id:'3205',club_name:'Göztepe SK',position:'Abwehr',shirt_number:i+1,competition_id:'TR1',season_id:'2026',payload:{big:'x'.repeat(2000)}});
for(let i=0;i<20;i++)ROWS.push({tm_id:String(2000+i),player_name:'Diğer '+i,club_id:'141',club_name:'Galatasaray',position:'Sturm',shirt_number:i+1,competition_id:'TR1',season_id:'2026',payload:{big:'x'.repeat(2000)}});
let log=[];
globalThis.fetch=async(u,init)=>{const s=decodeURIComponent(String(u&&u.url||u));
  if(/rpc\//.test(s))return J(null);
  if(/tm_profile_seed_memberships/.test(s)){
    const sel=(s.match(/select=([^&]+)/)||[])[1]||'';
    log.push({payload:/payload/.test(sel),ilike:/club_name=ilike\./.test(s),inList:/club_name=in\./.test(s)});
    let rows=ROWS;
    const il=s.match(/club_name=ilike\.([^&]+)/);if(il)rows=rows.filter(r=>r.club_name.toLowerCase()===il[1].toLowerCase());
    const inm=s.match(/club_name=in\.\((.+?)\)(&|$)/);if(inm){const names=inm[1].split(',').map(x=>x.replace(/^"|"$/g,''));rows=rows.filter(r=>names.includes(r.club_name));}
    const cols=sel.split(',');
    return J(rows.map(r=>Object.fromEntries(cols.filter(c=>c in r).map(c=>[c,r[c]]))));
  }
  if(/rest\/v1\//.test(s))return J([]);
  return J({});
};
const w=(await import(f)).default;
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',PLAYER_PROFILE_SUPABASE_URL:'https://p.supabase.co',PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY:'k'};
const ctx={waitUntil(){},passThroughOnException(){}};
const get=async name=>{log=[];const r=await w.fetch(new Request('https://w.dev/tm-team-data?code=tur.1&season=2026&name='+encodeURIComponent(name)+'&_='+Math.random()),env,ctx);const b=await r.json();
  const ids=(b.roster||[]).map(p=>String(p.id||p.tm_id||''));
  return {status:r.status,found:!!b.found,roster:ids.length,otherClub:ids.some(id=>id.startsWith('2')),
    payloadScans:log.filter(x=>x.payload&&!x.ilike&&!x.inList).length,lightScans:log.filter(x=>!x.payload).length,inList:log.filter(x=>x.inList).length};};
const out={near:await get('Göztepe'),missing:await get('Antalyaspor')};
console.log(JSON.stringify(out));process.exit(0);
