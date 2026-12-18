// GERÇEK VERİ: teknik direktör profili sekmeleri (Kariyer, Kupalar, Başarılar). Masaüstü Chromium 412 px; gerçek Android değil.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:900}})).newPage();
  const errs=[];pg.on('pageerror',e=>errs.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=[];
  for(const [name,team] of [['Okan Buruk','Galatasaray'],['Pep Guardiola','Manchester City'],['José Mourinho','Benfica'],['Carlo Ancelotti','Brazil'],['Domenico Tedesco','Fenerbahçe'],['Sergen Yalçın','Beşiktaş']]){
    await pg.evaluate(p=>{showSheet();openPlayer(p)},{name,role:'coach',team});
    const s=Date.now();while(Date.now()-s<30000){if(await pg.evaluate(()=>!!(cur&&cur.info&&(cur.info.coach||[]).length)))break;await pg.waitForTimeout(400);}
    await pg.waitForTimeout(1500);
    const r={name};
    for(const tab of ['kariyer','kupalar','basarilar']){await pg.evaluate(t=>{const el=document.querySelector('[data-pt="'+t+'"]');if(el)el.click()},tab);await pg.waitForTimeout(700);r[tab]=await pg.evaluate(()=>(document.getElementById('shBody').innerText||'').replace(/\s+/g,' ').replace(/^.*?Başarılar /,'').slice(0,330));}
    r.honours=await pg.evaluate(()=>{const h=cur.info&&cur.info.honours;return h?{available:h.available,groups:(h.groups||[]).map(g=>g.role+'/'+g.group+'/'+g.items.length)}:null});
    out.push(r);
  }
  console.log(JSON.stringify({out,errs}));await b.close();
})();
