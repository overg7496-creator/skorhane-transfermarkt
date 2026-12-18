// GERÇEK VERİ: bitmiş maçlarda gol satırlarının skoru; maç kapatılıp tekrar açılınca değişiyor mu? Masaüstü Chromium 360 px; gerçek Android değil.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:360,height:800}});
  const pg=await ctx.newPage();const pageErrors=[];pg.on('pageerror',e=>pageErrors.push(String(e.message||e).slice(0,200)));
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit,arg)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn,arg))return Date.now()-s;await pg.waitForTimeout(250);}return null;};
  const grab=()=>pg.evaluate(()=>{const m=cur&&cur.data||{};const rows=[...document.querySelectorAll('#shBody .match-event-row.goal')].map(r=>{const n=r.querySelector('.match-event-name')||r.querySelector('.match-event-copy b');const s=r.querySelector('.match-goal-score');const sub=r.querySelector('.match-event-copy small');
      const nb=n&&n.getBoundingClientRect(),sb=s&&s.getBoundingClientRect();return {min:(r.querySelector('.match-event-minute')||{}).textContent,side:r.classList.contains('away')?'A':'H',name:(n&&n.textContent||'').slice(0,28),score:s?s.textContent:'',sub:sub?sub.textContent.slice(0,40):'',aligned:nb&&sb?Math.abs((nb.top+nb.bottom)/2-(sb.top+sb.bottom)/2)<=12:null}});
    const evs=(m.events||[]).filter(e=>matchEventCanonicalType(e)==='goal').map(e=>({min:e.time&&e.time.elapsed,ex:e.time&&e.time.extra,p:e.player&&e.player.name,team:e.team&&e.team.name,credit:e.credit_team&&e.credit_team.name,sc:e.score,sb:e.score_before,basis:e.score_basis,src:e.eventSourceType||'',id:e.eventId||e.id||''}));
    return {final:(m.goals&&m.goals.home)+'-'+(m.goals&&m.goals.away),nEvents:(m.events||[]).length,evSrc:m.eventsSource||'',st:m.fixture&&m.fixture.status&&m.fixture.status.short,empty:((document.querySelector('#shBody .match-reference-events .empty')||{}).textContent||'').slice(0,80),body:((document.getElementById('shBody')||{}).innerText||'').replace(/\s+/g,' ').slice(0,160),rows,evs,overflow:document.documentElement.scrollWidth>window.innerWidth+1}});
  const out={matches:[]};
  for(const d of ['2026-12-13','2026-12-14','2026-12-17']){
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    await waitFor(()=>Array.isArray(state.data)&&state.data.length>0,30000);await pg.waitForTimeout(3000);
    const ids=await pg.evaluate(()=>state.data.filter(m=>/^(tur\.1|eng\.1|esp\.1|ger\.1|ita\.1|fra\.1|eng\.2|ned\.1|por\.1)$/.test(String(m.league&&m.league.code||''))&&['FT','AET','PEN'].includes(m.fixture.status.short)&&(Number(m.goals.home)+Number(m.goals.away))>=2).slice(0,4).map(m=>({id:String(m.fixture.id),lg:m.league.code,h:m.teams.home.name,a:m.teams.away.name})));
    for(const f of ids){
      const r={...f};
      for(const pass of ['first','reopen','reopen2']){
        await pg.evaluate(id=>{showSheet();openMatch(id,null,'ozet')},f.id);
        await waitFor(()=>document.querySelectorAll('#shBody .match-event-row').length>0,25000);
        await pg.waitForTimeout(pass==='first'?6000:4000);
        r[pass]=await grab();
        await pg.evaluate(()=>hideSheet());
        await pg.waitForTimeout(800);
      }
      r.changed=JSON.stringify(r.first.rows.map(x=>x.score))!==JSON.stringify(r.reopen.rows.map(x=>x.score))||JSON.stringify(r.reopen.rows.map(x=>x.score))!==JSON.stringify(r.reopen2.rows.map(x=>x.score));
      out.matches.push(r);
    }
  }
  out.pageErrors=pageErrors.slice(0,6);
  console.log('E2E|'+JSON.stringify(out));await b.close();
})();
