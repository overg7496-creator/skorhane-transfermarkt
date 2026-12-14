// Sorun 3 testi: 4 lig (Süper Lig, Premier Lig, LaLiga, Bundesliga) çoklu seçim; sunucu yanıtları gerçek /pitch-stat-leaders biçiminde.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const ctx=await b.newContext();const pg=await ctx.newPage();
const calls=[];let engPending=1;
const leagues=[{code:'tur.1',name:'Süper Lig',country:'Türkiye',available:true},{code:'eng.1',name:'Premier Lig',country:'İngiltere',available:true},{code:'esp.1',name:'LaLiga',country:'İspanya',available:true},{code:'ger.1',name:'Bundesliga',country:'Almanya',available:true}];
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
  const url=new URL(u);let body={};
  if(url.pathname==='/pitch-league-catalog')body={leagues,expectedCount:4};
  else if(url.pathname==='/pitch-stat-leaders'){const code=url.searchParams.get('code');calls.push(code+':'+url.searchParams.get('season'));
    if(code==='eng.1'&&engPending>0){engPending--;body={rows:[],done:true,store:true,pending:true,failedMatches:0,unavailableMatches:0,totalMatches:0,nextOffset:0,message:'Bu ligin sezon verisi hazırlanıyor.'};}
    else body={code,season:2026,metric:'rating',rows:Array.from({length:60},(_,i)=>({playerId:code+'_p'+i,player:code+' Oyuncu '+i,team:code+' Takım',value:7.9-i*0.01,appearances:10})),totalMatches:120,nextOffset:120,done:true,failedMatches:0,unavailableMatches:0,store:true};}
  return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)})});
await pg.goto('file://'+file);await pg.waitForTimeout(500);
const out={};
// Eski sürümün bıraktığı türden "tamamlanmış ama boş" esp.1 kaydı (v5 anahtarında bile kullanılmamalı)
await pg.evaluate(async()=>{await writeScoutingSnapshots([{key:scoutingSnapshotKey('esp.1',currentTeamSeason(),'rating'),complete:true,code:'esp.1',season:currentTeamSeason(),metric:'rating',rows:[],totalMatches:0,scannedMatches:0,savedAt:Date.now()}])});
await pg.evaluate(()=>openScouting());await pg.waitForTimeout(800);
// Kullanıcı gibi: Ligler açılır, üç lig daha işaretlenir; "Seçili ligleri tara" düğmesine BASILMAZ.
await pg.evaluate(()=>{cur.ddlg=true;renderScouting()});
await pg.evaluate(()=>{const a=document.getElementById("skAuth");if(a)a.remove()});
for(const code of ["eng.1","esp.1","ger.1"])await pg.evaluate(c=>document.querySelector(`.sc-lglist [data-scout-lg="${c}"]`).click(),code);
await pg.waitForTimeout(2500);
await pg.waitForFunction(()=>cur&&cur.kind==='scout'&&!cur.loading,null,{timeout:40000}).catch(()=>{});
out.selected=await pg.evaluate(()=>cur.leagueSel.slice().sort().join(','));
out.code=await pg.evaluate(()=>cur.code);
out.rows=await pg.evaluate(()=>cur.rows.length);
out.byLeague=await pg.evaluate(()=>{const c={};for(const r of cur.rows)for(const l of r.leagueCodes||[])c[l]=(c[l]||0)+1;return c});
out.split=await pg.evaluate(()=>{const e=document.querySelector('.scx-lgsplit');return e?e.textContent:''});
out.calls=calls.slice().sort();out.error=await pg.evaluate(()=>cur.error||'');
// Tek lig seçimi
await pg.evaluate(()=>{cur.leagueSel=['ger.1'];cur.code='ger.1';loadScoutingBatch(cur,true)});
await pg.waitForFunction(()=>cur.done&&!cur.loading,null,{timeout:20000}).catch(()=>{});
out.single_ger=await pg.evaluate(()=>[cur.rows.length,[...new Set(cur.rows.flatMap(r=>r.leagueCodes))].join(',')]);
// Boş sonuç: filtre ile
out.empty_filter=await pg.evaluate(()=>{cur.query='zzzz';renderScouting();return document.querySelector('.scx-empty')?document.querySelector('.scx-empty').textContent.slice(0,60):''});
console.log(JSON.stringify(out));await b.close();})();
