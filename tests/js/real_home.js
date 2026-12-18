// GERÇEK VERİ: ana sayfa ilk çizim ve son sıralama (canlı Worker). Masaüstü Chromium 412 px; gerçek Android değil.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const out={days:[]};
  for(const d of ['2026-12-18','2026-12-19','2026-12-20','2026-12-16']){
    const ctx=await b.newContext({viewport:{width:412,height:900}});
    await ctx.addInitScript(day=>{const RealDate=Date;const fixed=new RealDate(day+'T15:00:00+03:00').getTime();const off=fixed-RealDate.now();window.__dayOff=off;},d);
    const pg=await ctx.newPage();const errs=[];pg.on('pageerror',e=>errs.push(String(e.message).slice(0,150)));
    await pg.goto('file://'+file);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
    const t0=Date.now();const snaps=[];
    while(Date.now()-t0<9000){const o=await pg.evaluate(()=>[...document.querySelectorAll('#list .lgh')].slice(0,6).map(x=>x.innerText.replace(/[☆★]/g,'').replace(/\s+/g,' ').trim().slice(0,32)).join(' | '));if(o&&(!snaps.length||snaps[snaps.length-1].o!==o))snaps.push({t:Date.now()-t0,o});await pg.waitForTimeout(150);}
    // Seçili güne geç (bugün dışındaysa) ve yine ilk çizimleri kaydet
    const snaps2=[];
    await pg.evaluate(day=>{state.date=new Date(day+'T12:00');renderDates();load();},d);
    const t1=Date.now();
    while(Date.now()-t1<9000){const o=await pg.evaluate(()=>[...document.querySelectorAll('#list .lgh')].slice(0,6).map(x=>x.innerText.replace(/[☆★]/g,'').replace(/\s+/g,' ').trim().slice(0,32)).join(' | '));if(o&&(!snaps2.length||snaps2[snaps2.length-1].o!==o))snaps2.push({t:Date.now()-t1,o});await pg.waitForTimeout(150);}
    const final=await pg.evaluate(()=>[...document.querySelectorAll('#list .lgh')].slice(0,25).map(x=>(x.closest('.lg-cup')?'[K] ':'')+x.innerText.replace(/[☆★]/g,'').replace(/\s+/g,' ').trim().slice(0,40)));
    const reds=await pg.evaluate(()=>state.data.filter(m=>matchRedCardCount(m,'home')||matchRedCardCount(m,'away')).map(m=>m.league.code+' '+m.teams.home.name+' '+matchRedCardCount(m,'home')+'-'+matchRedCardCount(m,'away')+' '+m.teams.away.name).slice(0,15));
    const listRed=await pg.evaluate(()=>state.data.filter(m=>m.teams.home.listRedCards!=null).length);
    out.days.push({d,today:snaps.slice(0,5),day:snaps2.slice(0,5),final,reds,listRed,errs:errs.slice(0,3),n:await pg.evaluate(()=>state.data.length)});
    await ctx.close();
  }
  console.log(JSON.stringify(out));await b.close();
})();
