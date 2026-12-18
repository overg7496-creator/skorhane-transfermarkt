// GERÇEK VERİ: UEFA ve Süper Lig maçlarında Kadro sekmesi (foto, puan) ve 5 analiz görünümü DOM düzeyinde. Masaüstü Chromium 412 px.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:412,height:900}});const pg=await ctx.newPage();
  await ctx.addInitScript(()=>{window.__errs=[];const o=console.error;console.error=function(...a){try{window.__errs.push(a.map(x=>x&&x.stack?String(x.stack).slice(0,500):String(x)).join(' | ').slice(0,700))}catch(_){}return o.apply(this,a)}});
  const reqs=[];pg.on('response',r=>{const u=r.url();if(/workers\.dev/.test(u)&&r.status()!==200)reqs.push({u:u.replace(/^https:\/\/[^/]+/,'').slice(0,150),s:r.status()})});
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn))return true;await pg.waitForTimeout(300);}return false;};
  const out=[];
  const plan=[['2026-12-10',/^uefa\./,3],['2026-12-11',/^uefa\./,2],['2026-12-09',/^uefa\./,2],['2026-12-14',/^tur\.1$/,1]];
  for(const [d,re,n] of plan){
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    await waitFor(()=>Array.isArray(state.data)&&state.data.length>0&&!state.loading,30000);await pg.waitForTimeout(2000);
    const ids=await pg.evaluate(src=>{const re=new RegExp(src);return state.data.filter(m=>re.test(String(m.league.code||''))&&['FT','AET','PEN'].includes(m.fixture.status.short)).slice(0,6).map(m=>({id:String(m.fixture.id),lg:m.league.code,h:m.teams.home.name,a:m.teams.away.name}))},re.source);
    for(const f of ids.slice(0,n)){
      reqs.length=0;await pg.evaluate(()=>{window.__errs=[]});
      await pg.evaluate(id=>{showSheet();openMatch(id,null,'kadro')},f.id);
      await waitFor(()=>!!(cur&&cur.data&&cur.data.pitch),30000);await pg.waitForTimeout(7000);
      const r={...f};
      r.kadro=await pg.evaluate(()=>{const pane=document.querySelector('#shBody .match-tab-pane')||document.getElementById('shBody');const t=(pane.innerText||'').replace(/\s+/g,' ');
        const imgs=[...pane.querySelectorAll('img')].filter(i=>/pitchapi|transfermarkt|tmssl|espncdn.*headshot|wikimedia|cdn/i.test(i.src)&&!/teamlogos|logo/i.test(i.src)).length;
        const initials=pane.querySelectorAll('.pp-ini,.lu-ini,.player-initials,.match-player-initials,.pitch-player .ini').length;
        const ratings=[...pane.querySelectorAll('[class*="rating"],[class*="rate"]')].filter(e=>/^\d(\.\d)?$/.test(e.textContent.trim())).length;
        return {imgs,initials,ratings,text:t.slice(0,160),err:/beklenmedik/.test(t)}});
      for(const v of ['heat','ppda','network','momentum','shots']){
        await pg.evaluate(v=>{cur.kview=v;renderMatch();},v);await pg.waitForTimeout(1200);
        r[v]=await pg.evaluate(()=>{const pane=document.querySelector('#shBody .match-tab-pane');const t=(pane.innerText||'').replace(/\s+/g,' ');const nav=(pane.querySelector('.pitch-views')||{}).innerText||'';return t.replace(nav.replace(/\s+/g,' '),'').trim().slice(0,170)+' |svg:'+pane.querySelectorAll('svg circle,svg path,canvas').length});
      }
      r.analytics=await pg.evaluate(()=>{const p=(cur.data||{}).pitch||{};return {available:p.analyticsAvailable,checked:p.analyticsChecked,errors:JSON.stringify(p.errors||{}).slice(0,300),heat:!!(p.heatmaps&&Object.keys(p.heatmaps).length),net:!!(p.network&&Object.keys(p.network).length),mom:Array.isArray(p.momentum)?p.momentum.length:!!p.momentum,shots:Array.isArray(p.shots)?p.shots.length:(p.shots&&p.shots.data?p.shots.data.length:!!p.shots),adv:!!(p.advanced&&Object.keys(p.advanced).length),id:p.id}});
      r.errs=await pg.evaluate(()=>window.__errs.slice(0,3));r.bad=reqs.slice(0,6);
      out.push(r);await pg.evaluate(()=>{cur.kview='kadro';hideSheet()});
    }
  }
  console.log(JSON.stringify(out));await b.close();
})();
