// GERÇEK VERİ teşhis: Gaziantep FK – Beşiktaş ilk açılışta adsız gol olayları nereden geliyor? Masaüstü Chromium; gerçek Android değil.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:360,height:800}});
  const pg=await ctx.newPage();const reqs=[];pg.on('request',r=>{const u=r.url();if(/workers\.dev/.test(u))reqs.push(u.replace(/^https:\/\/[^/]+/,'').slice(0,140))});
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit,arg)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn,arg))return Date.now()-s;await pg.waitForTimeout(250);}return null;};
  const out={};
  for(const d of ['2026-12-13','2026-12-14','2026-12-15','2026-12-12']){
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    await waitFor(()=>Array.isArray(state.data)&&state.data.length>0,30000);await pg.waitForTimeout(3000);
    const m=await pg.evaluate(()=>{const m=state.data.find(x=>String(x.fixture.id)==='e:tur.1:401888228'||String(x.fixture.id)==='e:ita.1:401875007');return m?{id:String(m.fixture.id),goals:m.goals,src:m.source||m.provider||'',events:(m.events||[]).slice(0,12)}:null});
    if(!m)continue;out.list=m;
    if(out.list&&out.list.id!==m.id)continue;const snaps=[];
    reqs.length=0;
    await pg.evaluate(id=>{showSheet();openMatch(id,null,'ozet')},m.id);
    for(let i=0;i<14;i++){await pg.waitForTimeout(700);snaps.push(await pg.evaluate(()=>{const m=cur&&cur.data||{};return {t:Date.now(),goals:m.goals,src:m.eventsSource||'',ev:(m.events||[]).filter(e=>matchEventCanonicalType(e)==='goal').map(e=>JSON.stringify(e).slice(0,400))}}));}
    out.snaps=snaps.filter((s,i)=>i===0||JSON.stringify(s.ev)!==JSON.stringify(snaps[i-1].ev)||JSON.stringify(s.goals)!==JSON.stringify(snaps[i-1].goals));
    out.reqs=reqs.slice(0,30);
    out['done_'+m.id]={snaps:out.snaps,reqs:out.reqs};
  }
  console.log('E2E|'+JSON.stringify(out));await b.close();
})();
