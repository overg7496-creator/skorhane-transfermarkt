// Sorun 3 testi (madde 7 ile yenilendi): 4 lig (Süper Lig, Premier Lig, LaLiga, Bundesliga) çoklu seçim. Ekran bütün ligler için TEK
// /pitch-scout isteği atar; "tara" düğmesine basmak gerekmez.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const ctx=await b.newContext();const pg=await ctx.newPage();
const calls=[];
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
  const url=new URL(u);let body={};
  if(url.pathname==='/pitch-scout'){const q=url.searchParams,codes=q.get('codes').split(',');calls.push(codes.join(','));const words=q.get('q')||'';
    const all=codes.flatMap(code=>Array.from({length:60},(_,i)=>({id:code+'_p'+i,name:code+' Oyuncu '+i,code,team:code+' Takım',teams:[code+' Takım'],teamLogo:'',value:7.9-i*0.01,apps:10,pos:'CM',photo:'',tmId:'',age:null,marketValue:null}))).filter(x=>!words||x.name.includes(words)).sort((x,y)=>y.value-x.value).map((x,i)=>({...x,rank:i+1}));
    const off=Number(q.get('offset')||0);
    body={year:2026,metric:'rating',per:'total',total:all.length,pool:codes.length*60,offset:off,limit:50,rows:all.slice(off,off+50),coverage:{leagues:codes.length,ready:codes.length,filling:0,waiting:0,empty:0,unavailable:0,completed:codes.length*120,stored:codes.length*120,missing:0,noStats:0},leagues:codes.map(c=>({code:c,state:'ready',completed:120,stored:120,noStats:0,players:60}))};}
  return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)})});
await pg.goto('file://'+file);await pg.waitForTimeout(500);
const out={};
await pg.evaluate(()=>openScouting());await pg.waitForTimeout(500);
await pg.evaluate(()=>{const a=document.getElementById("skAuth");if(a)a.remove();scoutPanel('lg')});
for(const code of ["eng.1","esp.1","ger.1"])await pg.evaluate(c=>document.querySelector(`.sc-lglist [data-scout-lg="${c}"]`).click(),code);
await pg.waitForFunction(()=>cur&&cur.kind==='scout'&&!cur.loading&&cur.total===240,null,{timeout:15000}).catch(()=>{});
out.selected=await pg.evaluate(()=>cur.leagueSel.slice().sort().join(','));
out.total=await pg.evaluate(()=>cur.total);
out.split=await pg.evaluate(()=>{const e=document.querySelector('.scx-lgsplit');return e?e.textContent:''});
out.byLeague=await pg.evaluate(()=>Object.fromEntries([...cur.leagueState.values()].map(l=>[l.code,l.players])));
out.calls=calls.slice();
// Bütün sayfalar açılınca her ligin bütün oyuncuları listededir, tekrar yoktur.
await pg.evaluate(()=>scoutPanel(''));
for(let i=0;i<4;i++){await pg.click('[data-scout-show-more]');await pg.waitForFunction(()=>!cur.moreLoading,null,{timeout:8000});}
out.rows=await pg.evaluate(()=>{const c={};for(const r of cur.rows)c[r.code]=(c[r.code]||0)+1;return [cur.rows.length,new Set(cur.rows.map(r=>r.id)).size,c,!!document.querySelector('[data-scout-show-more]')]});
// Tek lig seçimi
await pg.evaluate(()=>scoutPanel(''));
await pg.evaluate(()=>{cur.leagueSel=['ger.1'];loadScouting(cur)});
await pg.waitForFunction(()=>!cur.loading&&cur.total===60,null,{timeout:15000}).catch(()=>{});
out.single_ger=await pg.evaluate(()=>[cur.total,[...new Set(cur.rows.map(r=>r.code))].join(',')]);
// Boş sonuç: arama
await pg.fill('[data-scout-query]','zzzz');await pg.waitForFunction(()=>!cur.loading&&cur.total===0,null,{timeout:8000}).catch(()=>{});
out.empty_filter=await pg.evaluate(()=>document.querySelector('.scx-list .ds-empty')?document.querySelector('.scx-list .ds-empty').textContent.slice(0,60):'');
console.log(JSON.stringify(out));await b.close();})();
