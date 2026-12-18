// GERÇEK VERİ: (a) ana sayfa kırmızı kart göstergesi (ESPN details), (b) UEFA maçlarında kadro foto/puan ve analiz verisi.
// Masaüstü Chromium 412 px; gerçek Android değil.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:412,height:900}});const pg=await ctx.newPage();
  await ctx.addInitScript(()=>{window.__errs=[];const o=console.error;console.error=function(...a){try{window.__errs.push(a.map(x=>x&&x.stack?String(x.stack).slice(0,400):String(x)).join(' | ').slice(0,600))}catch(_){}return o.apply(this,a)}});
  const reqs=[];pg.on('response',r=>{const u=r.url();if(/workers\.dev/.test(u))reqs.push({u:u.replace(/^https:\/\/[^/]+/,'').slice(0,150),s:r.status()})});
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn))return true;await pg.waitForTimeout(300);}return false;};
  const out={reds:[],uefa:[]};
  for(const d of ['2026-12-18']){
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    await waitFor(()=>Array.isArray(state.data)&&state.data.length>0&&!state.loading,30000);await pg.waitForTimeout(2000);
    out.reds.push(await pg.evaluate(d=>({d,withList:state.data.filter(m=>m.teams.home.listRedCards!=null).length,listReds:state.data.filter(m=>(m.teams.home.listRedCards||0)+(m.teams.away.listRedCards||0)>0).map(m=>m.league.code+' '+m.teams.home.name+' '+(m.teams.home.listRedCards||0)+'-'+(m.teams.away.listRedCards||0)+' '+m.teams.away.name),badges:document.querySelectorAll('#list .match-red-card-badge').length}),d));
  }
  for(const d of ['2026-12-10','2026-12-11','2026-12-09']){
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    await waitFor(()=>Array.isArray(state.data)&&state.data.length>0&&!state.loading,30000);await pg.waitForTimeout(2000);
    const ids=await pg.evaluate(()=>state.data.filter(m=>/^uefa\./.test(String(m.league.code||''))&&['FT','AET','PEN'].includes(m.fixture.status.short)).slice(0,2).map(m=>({id:String(m.fixture.id),lg:m.league.code,h:m.teams.home.name,a:m.teams.away.name})));
    for(const f of ids){
      reqs.length=0;
      await pg.evaluate(id=>{showSheet();openMatch(id,null,'kadro')},f.id);
      await waitFor(()=>!!(cur&&cur.data),25000);await pg.waitForTimeout(9000);
      const r=await pg.evaluate(()=>{const m=cur.data||{};const p=m.pitch||{};const lu=m.lineups||[];const players=lu.flatMap(s=>[...(s.startXI||[]),...(s.substitutes||[])]).map(x=>x.player||x);
        return {pitchKeys:Object.keys(p).slice(0,40),pitchMatchId:p.matchId||p.id||m.pitchMatchId||'',lineupN:players.length,photos:players.filter(x=>/^https?:/.test(String(x.photo||x.image_url||''))).length,ratings:players.filter(x=>x.rating!=null&&x.rating!=='').length,
          kadroText:((document.getElementById('shBody')||{}).innerText||'').replace(/\s+/g,' ').slice(0,200)}});
      await pg.evaluate(()=>switchMatchTab('stat'));await pg.waitForTimeout(6000);
      r.statText=await pg.evaluate(()=>((document.querySelector('#shBody .match-tab-pane')||{}).innerText||'').replace(/\s+/g,' ').slice(0,700));
      r.errs=await pg.evaluate(()=>window.__errs.slice(0,4));r.reqs=reqs.filter(x=>/pitch|match/.test(x.u)).slice(0,25);
      out.uefa.push({...f,...r});
      await pg.evaluate(()=>hideSheet());
    }
  }
  console.log(JSON.stringify(out));await b.close();
})();
