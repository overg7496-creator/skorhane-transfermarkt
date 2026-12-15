// GERÇEK VERİ son doğrulama (canlı Worker + Supabase, yalnız okuma). Masaüstü Chromium, 360/390/412/430 px; gerçek Android değildir.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const out={widths:{},kariyer:[],kadro:[],coach:null,swe:null};
  const open=async(width)=>{const ctx=await b.newContext({viewport:{width,height:860}});const pg=await ctx.newPage();const errs=[];pg.on('pageerror',e=>errs.push(String(e.message||e).slice(0,160)));
    await pg.goto('file://'+file);await pg.waitForTimeout(2500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});return {pg,errs,ctx}};
  const waitFor=async(pg,fn,limit,arg)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn,arg))return Date.now()-s;await pg.waitForTimeout(250);}return null;};
  // Genişlik başına: ana sayfa, oyuncu Kariyer, kadro, oyunlar — taşma ve hata
  for(const width of [360,390,412,430]){
    const {pg,errs,ctx}=await open(width);const w={};
    await waitFor(pg,()=>Array.isArray(state.data)&&state.data.length>0,30000);
    w.homeOverflow=await pg.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1);
    await pg.evaluate(()=>{showSheet();openPlayer({name:'Victor Osimhen',tm:'401923',team:'Galatasaray'})});await waitFor(pg,()=>!!(cur&&cur.info),25000);
    await pg.evaluate(()=>{const el=document.querySelector('[data-pt="kariyer"]');if(el)el.click()});await waitFor(pg,()=>!!(cur&&cur.seasonPitch&&!cur.seasonPitch.loading),20000);await pg.waitForTimeout(800);
    w.kariyerOverflow=await pg.evaluate(()=>{const s=document.getElementById('shBody');return document.documentElement.scrollWidth>window.innerWidth+1||(s&&s.scrollWidth>s.clientWidth+1)});
    await pg.evaluate(()=>{window.SKGAMES.open();document.querySelector('#skGames .sg-card[data-game="quiz"]').click();document.querySelector('#skGames [data-mode="ai"]').click();});await pg.waitForTimeout(400);
    w.gamesOverflow=await pg.evaluate(()=>{const r=document.getElementById('skGames');return r.scrollWidth>r.clientWidth+1});
    await pg.evaluate(()=>window.SKGAMES.close());
    w.errors=errs.slice(0,5);out.widths[width]=w;await ctx.close();
  }
  const {pg,errs}=await open(412);
  // Kariyer: farklı liglerden oyuncular
  for(const [name,tm] of [['Victor Osimhen','401923'],['Harry Kane','132098'],['Kylian Mbappé','342229'],['Emrecan Bulut','1050797'],['Jérémy Jacquet','1004301'],['Yusuf Sertkaya','1017774']]){
    const r={name};
    await pg.evaluate(p=>{showSheet();openPlayer(p)},{name,tm});await waitFor(pg,()=>!!(cur&&cur.info),25000);
    await pg.evaluate(()=>{const el=document.querySelector('[data-pt="kariyer"]');if(el)el.click()});await waitFor(pg,()=>!!(cur&&cur.seasonPitch&&!cur.seasonPitch.loading),20000);await pg.waitForTimeout(1200);
    Object.assign(r,await pg.evaluate(()=>({report:(cur.careerSyncReport||[]).map(x=>x.league+':'+x.status),separate:!!document.querySelector('#shBody .season-pitch-card'),first:((document.querySelector('#shBody .player-career-season-card')||{}).innerText||'').replace(/\s+/g,' ').slice(0,260)})));
    out.kariyer.push(r);
  }
  // Kadro: adla açılış
  for(const name of ['Trabzonspor','Arsenal','Malmö FF','Galatasaray','Fenerbahçe','Beşiktaş','Bayern Munich']){
    await pg.evaluate(k=>{showSheet();openTeam(k)},JSON.stringify(['','',name,name,'','']));
    await waitFor(pg,()=>!!(cur&&cur.data&&cur.data.team),20000);
    await pg.evaluate(()=>teamTab('kadro'));
    await waitFor(pg,()=>!!(cur&&((cur.roster&&cur.roster.length)||cur.rerr)),30000);await pg.waitForTimeout(1500);
    out.kadro.push(await pg.evaluate(n=>({name:n,n:Array.isArray(cur.roster)?cur.roster.length:null,first:(cur.roster||[]).slice(0,3).map(p=>p.name).join(', '),note:String(cur.rosterNote||'').slice(0,90),rerr:String(cur.rerr||'').slice(0,90)}),name));
  }
  // Teknik direktör profili
  await pg.evaluate(()=>{showSheet();openPlayer({name:'Okan Buruk',role:'coach',team:'Galatasaray'})});await waitFor(pg,()=>!!(cur&&(cur.info||cur.stats)),25000);await pg.waitForTimeout(3000);
  await pg.evaluate(()=>{const el=document.querySelector('[data-pt="kariyer"]');if(el)el.click()});await pg.waitForTimeout(2500);
  out.coach=await pg.evaluate(()=>((document.getElementById('shBody')||{}).innerText||'').replace(/\s+/g,' ').slice(0,300));
  // İsveç ligi sezon etiketi
  await pg.evaluate(()=>{showSheet();openLeague('Allsvenskan','swe.1')});await pg.waitForTimeout(6000);
  out.swe=await pg.evaluate(()=>[...document.querySelectorAll('#shBody select option')].slice(0,3).map(o=>o.textContent));
  out.errors=errs.slice(0,8);
  console.log(JSON.stringify(out));await b.close();
})();
