// Madde 31: Sakatlıklar sekmesi arşiv birleştirme (simülasyon, ağ yok). Masaüstü Chromium 390 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:390,height:844}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(()=>{
    const tm=[{injury:'Hamstring injury',from_date:'2025-03-02',until_date:'2025-03-20',season:'24/25',days:19,games_missed:3}];
    const arch={matched:true,records:[{reason:'Knee Injury',start:'2026-12-15',end:'2027-01-10',status:'active'},{reason:'Hamstring',start:'2025-03-01',end:'2025-03-20',status:'completed'}]};
    const merged=mergeInjuryArchive(tm,arch);
    return {n:merged.length,first:merged[0].injury,firstActive:merged[0].archiveStatus,dupSkipped:merged.filter(x=>/hamstring/i.test(x.injury)).length};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
