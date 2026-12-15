// GERÇEK VERİ doğrulama (canlı Worker + Supabase, yalnız okuma) — 15 Ara düzeltmeleri. Masaüstü Chromium 412 px; gerçek Android değil.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:412,height:915}});
  await ctx.addInitScript(()=>{window.__errs=[];const o=console.error;console.error=function(...a){try{window.__errs.push(a.map(x=>x&&x.stack?String(x.stack).slice(0,300):String(x)).join(' | ').slice(0,500))}catch(_){}return o.apply(this,a)}});
  const pg=await ctx.newPage();const pageErrors=[];pg.on('pageerror',e=>pageErrors.push(String(e.message||e).slice(0,200)));
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit,arg)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn,arg))return Date.now()-s;await pg.waitForTimeout(250);}return null;};
  const txt=()=>pg.evaluate(()=>((document.getElementById('shBody')||{}).innerText||'').replace(/\s+/g,' '));
  const out={};
  // 1) Ana sayfa kupa sırası
  out.home=[];
  for(const d of ['2026-12-16','2026-12-17','2026-12-18']){
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    await waitFor(()=>Array.isArray(state.data)&&state.data.length>0,30000);await pg.waitForTimeout(4000);
    out.home.push({date:d,top:await pg.evaluate(()=>[...document.querySelectorAll('#list .lgh')].slice(0,8).map(x=>(x.querySelector('.lg-cup-badge')?'[KUPA] ':'')+x.innerText.replace(/[☆★]/g,'').replace(/\s+/g,' ').trim().slice(0,40)))});
  }
  // 2) Maç istatistikleri (bitmiş büyük lig maçları + başlamamış maç)
  out.stats=[];
  for(const d of ['2026-12-12','2026-12-13','2026-12-18']){
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    await waitFor(()=>Array.isArray(state.data)&&state.data.length>0,30000);await pg.waitForTimeout(3000);
    const ids=await pg.evaluate(()=>state.data.filter(m=>/^(tur\.1|eng\.1|esp\.1|ger\.1|ita\.1|fra\.1|tur\.2|eng\.2)$/.test(String(m.league&&m.league.code||''))).slice(0,5).map(m=>({id:String(m.fixture.id),lg:m.league.code,h:m.teams.home.name,a:m.teams.away.name,st:m.fixture.status&&m.fixture.status.short})));
    for(const f of ids){
      await pg.evaluate(()=>{window.__errs=[]});
      await pg.evaluate(id=>openMatch(id,null,'stat'),f.id);
      await waitFor(()=>{const t=(document.getElementById('shBody')||{}).innerText||'';return t.length>40&&!/yükleniyor/i.test(t)},25000);
      await pg.waitForTimeout(1500);
      const r=await pg.evaluate(()=>{const t=((document.getElementById('shBody')||{}).innerText||'').replace(/\s+/g,' ');return {bad:/Veri biçimi beklenmedik/.test(t),generic:/bölüm görüntülenemiyor/.test(t),rows:document.querySelectorAll('#shBody .stat-row, #shBody .st-row, #shBody .stat').length,sample:t.slice(0,140),errs:window.__errs.filter(x=>/match tab render/.test(x)).slice(0,2)}});
      out.stats.push({date:d,...f,...r});
    }
  }
  // 3) Kadro
  out.kadro=[];
  for(const [name,code,espn] of [['Galatasaray','tur.1','432'],['Fenerbahçe','tur.1','436'],['Beşiktaş','tur.1','1895'],['Trabzonspor','tur.1','997'],['Arsenal','eng.1','359'],['Bayern Munich','ger.1','132'],['Malmö FF','swe.1','']]){
    for(const [via,key] of [['espn-id',[espn,code,name,name,'','',2026,'']],['search-no-id',['','',name,name,'','']]]){
      if(via==='espn-id'&&!espn)continue;
      await pg.evaluate(k=>{showSheet();openTeam(k)},JSON.stringify(key));
      await waitFor(()=>!!(cur&&cur.data&&cur.data.team),20000);
      await pg.evaluate(()=>teamTab('kadro'));
      await waitFor(()=>!!(cur&&((cur.roster&&cur.roster.length)||cur.rerr)),30000);
      await pg.waitForTimeout(4000);
      const r=await pg.evaluate(()=>{const t=(document.getElementById('shBody')||{}).innerText||'';return {n:Array.isArray(cur.roster)?cur.roster.length:null,first:(cur.roster||[]).slice(0,3).map(p=>p.name).join(', '),rerr:String(cur.rerr||'').slice(0,80),banner:/bölüm görüntülenemiyor/.test(t),shownErr:/Kadro şu anda alınamadı|sınırı doldu|kadrosu kaynaklarda bulunamadı/.test(t)}});
      out.kadro.push({name,via,...r});
    }
  }
  // 4) Lig özeti ve istatistikleri
  out.league=[];
  for(const [name,code] of [['Süper Lig','tur.1'],['Premier Lig','eng.1']]){
    await pg.evaluate(([n,c])=>{showSheet();openLeague(n,c)},[name,code]);
    await waitFor(()=>!!(cur&&cur.data&&cur.data.tables&&cur.data.tables.length),25000);await pg.waitForTimeout(5000);
    const t=await txt();const m=t.match(/Oynanan Maç (\S+).*?Toplam Gol (\S+).*?Maç Başı Gol (\S+)(?:.*?Toplam Fikstür (\S+))?(?:.*?Kalan Maç (\S+))?/);
    await pg.evaluate(()=>{const el=document.querySelector('[data-ltab="istat"]');if(el)el.click()});await pg.waitForTimeout(8000);
    const t2=await txt();
    out.league.push({code,summary:m?m.slice(1):null,has270:/\b270\b/.test(t),advanced:/Maç İstatistikleri/.test(t2),advSample:(t2.split('Maç İstatistikleri')[1]||'').slice(0,300)});
  }
  // 5) Oyuncu: Kariyer güncel sezon + gelişime açık yönler
  out.player=[];
  for(const p of [{name:'Victor Osimhen',tm:'401923',team:'Galatasaray'},{name:'Harry Kane',tm:'132098',team:'Bayern Munich'},{name:'Kerem Aktürkoğlu',tm:'',team:'Fenerbahçe'}]){
    await pg.evaluate(p=>{showSheet();openPlayer(p)},p);
    await waitFor(()=>!!(cur&&cur.info),20000);await pg.waitForTimeout(5000);
    const oz=await txt();
    await pg.evaluate(()=>{const el=document.querySelector('[data-pt="kariyer"]');if(el)el.click()});await pg.waitForTimeout(3000);
    const ka=await txt();
    out.player.push({name:p.name,peer:(oz.match(/Güçlü ve Gelişime Açık Yönler.{0,420}/)||[''])[0],season:(ka.match(/Güncel sezon.{0,260}/)||[''])[0]});
  }
  // 6) Karşılaştırma arama sonucu düzeni
  try{
    await pg.evaluate(()=>{showSheet();openPlayer({name:'Victor Osimhen',tm:'401923',team:'Galatasaray'})});await waitFor(()=>!!(cur&&cur.info),15000);
    await pg.evaluate(()=>window.SkorHaneModules.openComparison('player'));await pg.waitForTimeout(1500);
    await pg.evaluate(v=>{const i=document.getElementById('skAiCompareQuery');i.value=v;document.getElementById('skAiCompareFind').click();},'Arda Güler');
    await waitFor(()=>document.querySelectorAll('[data-sk-compare-add]').length>0,20000);
    out.compareRow=await pg.evaluate(()=>{const r=document.querySelector('[data-sk-compare-add]');return r?r.innerText.replace(/\n/g,' / '):''});
    await pg.evaluate(()=>{const btn=document.querySelector('[data-sk-compare-add]');if(btn)btn.click();});await pg.waitForTimeout(9000);
    out.compareTable=await pg.evaluate(()=>{const o=document.getElementById('skAiCompareOutput');return o?o.innerText.replace(/\s+/g,' ').slice(0,700):''});
  }catch(e){out.compareError=String(e.message).slice(0,200)}
  // 7) Keşfet
  try{
    await pg.evaluate(()=>{if(window.SKDISCOVER)window.SKDISCOVER.open();});
    await pg.waitForTimeout(8000);
    out.discover=await pg.evaluate(()=>{const n=document.querySelector('.kd-blocked, .kd-note');return n?n.innerText.slice(0,300):'(not yok)'});
  }catch(e){out.discoverError=String(e.message).slice(0,200)}
  out.pageErrors=pageErrors.slice(0,10);
  for(const k of Object.keys(out))console.log(k+' '+JSON.stringify(out[k]));
  await b.close();
})().catch(e=>{console.log('FATAL '+String(e&&e.stack||e).slice(0,800));process.exit(0)});
