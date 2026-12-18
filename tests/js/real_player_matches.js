// GERÇEK VERİ: oyuncu Maçlar sekmesi başlıkları ("[object Object]", "Diğer müsabakalar" olmamalı). Masaüstü Chromium 412 px.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:900}})).newPage();
  const errs=[];pg.on('pageerror',e=>errs.push(String(e.message).slice(0,160)));
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn))return true;await pg.waitForTimeout(300);}return false;};
  const out=[];
  for(const [name,tm,team] of [['Victor Osimhen','401923','Galatasaray'],['Harry Kane','132098','Bayern Munich'],['Kylian Mbappé','342229','Real Madrid'],['Arda Güler','861410','Real Madrid'],['Kerem Aktürkoğlu','410158','Fenerbahçe'],['Mohamed Salah','148455','Liverpool'],['Orkun Kökçü','479999','Beşiktaş'],['Lamine Yamal','937958','Barcelona']]){
    await pg.evaluate(p=>{showSheet();openPlayer(p)},{name,tm,team});
    await waitFor(()=>!!(cur&&cur.info),25000);
    await pg.evaluate(()=>{const el=document.querySelector('[data-pt="maclar"]');if(el)el.click()});
    await waitFor(()=>!!(cur&&(cur.pitchRecentEnrichmentAttempted||cur.pitchRecentError)),20000);await pg.waitForTimeout(2500);
    out.push(await pg.evaluate(n=>{const b=document.getElementById('shBody');const t=(b.innerText||'').replace(/\s+/g,' ');
      return {name:n,objectText:/\[object Object\]/.test(t),diger:/Diğer müsabakalar/.test(t),chips:[...b.querySelectorAll('[data-player-match-competition]')].map(x=>x.innerText.replace(/\s+/g,' ').trim()),titles:[...b.querySelectorAll('.player-match-league-title')].map(x=>x.innerText.trim()),n:(cur.pitchRecentMatches||[]).length,
        raw:(cur.pitchRecentMatches||[]).slice(0,3).map(m=>({league:typeof m.league==='object'?'OBJ:'+JSON.stringify(m.league).slice(0,60):m.league,code:m.leagueCode,date:m.date,min:m.minutes}))}},name));
  }
  console.log(JSON.stringify({out,errs:errs.slice(0,4)}));await b.close();
})();
