// GERÇEK VERİ denetimi (canlı Worker + Supabase, yalnız okuma). Masaüstü Chromium 412 px — gerçek Android değildir.
// A) Ana sayfa: tarihlere göre organizasyonlar ve sıra (kupa maçları)  B) Maç İstatistik sekmesi hataları
// C) Takım Kadro sekmesi (farklı giriş yolları)  D) Lig Özet maç sayıları
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:412,height:915}});
  await ctx.addInitScript(()=>{window.__errs=[];const o=console.error;console.error=function(...a){try{window.__errs.push(a.map(x=>x&&x.stack?String(x.stack).slice(0,600):String(x)).join(' | ').slice(0,900))}catch(_){}return o.apply(this,a)}});
  const pg=await ctx.newPage();
  const pageErrors=[];pg.on('pageerror',e=>pageErrors.push(String(e.stack||e.message||e).slice(0,400)));
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit,arg)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn,arg))return Date.now()-s;await pg.waitForTimeout(250);}return null;};
  const out={home:[],stats:[],kadro:[],league:[],pageErrors};
  const only=(process.env.AUDIT_PARTS||'A,B,C,D').split(',');
  // A) Ana sayfa
  const dates=(process.env.AUDIT_DATES||'2026-12-09,2026-12-10,2026-12-12,2026-12-13,2026-12-14,2026-12-15,2026-12-16,2026-12-17,2026-12-18,2026-12-20').split(',');
  const finished=[];
  if(only.includes('A')||only.includes('B'))for(const d of dates){
    const s=Date.now();
    await pg.evaluate(d=>{state.date=new Date(d+'T12:00');renderDates();load();},d);
    const ms=await waitFor(()=>Array.isArray(state.data)&&state.data.length>0&&!document.querySelector('.skel, .home-skel'),30000);
    await pg.waitForTimeout(2500);
    const info=await pg.evaluate(()=>{
      const rows=Array.isArray(state.data)?state.data:[];
      const lg=new Map();for(const m of rows){const k=(m.league&&(m.league.code||m.league.id))+'|'+(m.league&&m.league.name);lg.set(k,(lg.get(k)||0)+1);}
      const order=[...document.querySelectorAll('#list .lgh')].map(x=>x.innerText.replace(/\s+/g,' ').trim().slice(0,40)).slice(0,14);
      const fin=rows.filter(m=>['FT','AET','PEN'].includes(m.fixture&&m.fixture.status&&m.fixture.status.short)).map(m=>({id:String(m.fixture.id),lg:m.league&&(m.league.code||m.league.name),h:m.teams.home.name,a:m.teams.away.name}));
      const cupRe=/cup|kupa|copa|coppa|pokal|coupe|ta[cç]a|trophy|shield/i;const cups=[...lg.entries()].filter(([k])=>cupRe.test(k)).map(([k,v])=>k+':'+v);
      return {n:rows.length,leagues:cups,espnLeagues:[...lg.keys()].filter(k=>!k.startsWith('s:')).slice(0,40),order,fin};
    });
    out.home.push({date:d,ms,n:info.n,cups:info.leagues,espn:info.espnLeagues,order:info.order});
    finished.push(...info.fin.map(x=>({...x,date:d})));
  }
  // B) Maç istatistikleri: farklı liglerden en çok 30 bitmiş maç
  if(only.includes('B')){
    const seen=new Set(),picks=[];for(const f of finished){if(picks.length>=30)break;const k=String(f.lg||'');if(!/^[a-z]{3}\.[a-z0-9_.]+$/.test(k))continue;if(picks.filter(p=>p.lg===k).length>=2)continue;picks.push(f);}
    for(const f of picks){
      await pg.evaluate(d=>{state.date=new Date(d+'T12:00');},f.date);
      await pg.evaluate(()=>{window.__errs=[]});
      const s=Date.now();
      try{await pg.evaluate(id=>openMatch(id,null,'stat'),f.id);}catch(e){out.stats.push({...f,openError:String(e.message).slice(0,200)});continue;}
      const ms=await waitFor(()=>{const t=(document.getElementById('shBody')||{}).innerText||'';return t.length>20&&!/yükleniyor/i.test(t)},25000);
      const r=await pg.evaluate(()=>{const t=(document.getElementById('shBody')||{}).innerText||'';return {bad:/Veri biçimi beklenmedik/.test(t),text:t.replace(/\s+/g,' ').slice(0,160),errs:window.__errs.slice(0,3),keys:cur&&cur.data&&cur.data.statistics?JSON.stringify(cur.data.statistics).slice(0,300):''}});
      out.stats.push({...f,ms,...r});
    }
  }
  // C) Kadro
  if(only.includes('C')){
    const teams=[['Galatasaray','tur.1','432'],['Fenerbahçe','tur.1','436'],['Beşiktaş','tur.1','1895'],['Trabzonspor','tur.1','997'],['Arsenal','eng.1','359'],['Bayern Munich','ger.1','132'],['Malmö FF','swe.1','']];
    for(const [name,code,espn] of teams){
      for(const [via,key] of [['espn-id',[espn,code,name,name,'','',2026,'']],['search-no-id',['','',name,name,'','']],['pitch-id',['t_15TWxO',code,name,name,'','',2026,'']]]){
        if(via==='espn-id'&&!espn)continue;
        await pg.evaluate(k=>openTeam(k),JSON.stringify(key));
        await waitFor(()=>!!(cur&&cur.data&&cur.data.team),20000);
        await pg.evaluate(()=>teamTab('kadro'));
        const ms=await waitFor(()=>!!(cur&&(cur.roster||cur.rerr)),25000);
        await pg.waitForTimeout(300);
        const r=await pg.evaluate(()=>{const t=(document.getElementById('shBody')||{}).innerText||'';return {n:Array.isArray(cur.roster)?cur.roster.length:null,first:(cur.roster||[]).slice(0,4).map(p=>p.name).join(', '),rerr:String(cur.rerr||'').slice(0,160),banner:/bölüm görüntülenemiyor/.test(t),err:/Kadro şu anda alınamadı|bulunamadı|sınırı doldu/.test(t)}});
        out.kadro.push({name,via,ms,...r});
      }
    }
  }
  // D) Lig özeti
  if(only.includes('D')){
    for(const [name,code] of [['Süper Lig','tur.1'],['Premier Lig','eng.1'],['Bundesliga','ger.1'],['Allsvenskan','swe.1']]){
      await pg.evaluate(([n,c])=>openLeague(n,c),[name,code]);
      await waitFor(()=>!!(cur&&cur.data&&cur.data.tables&&cur.data.tables.length),25000);
      await pg.waitForTimeout(6000);
      const r=await pg.evaluate(()=>{const t=(document.getElementById('shBody')||{}).innerText||'';return {tab:cur.tab,has270:/\b270\b/.test(t),text:t.replace(/\s+/g,' ').slice(0,2500)}});
      out.league.push({code,...r});
      for(const lt of ['istat','stats','istatistik']){const ok=await pg.evaluate(t=>{const el=document.querySelector('[data-ltab="'+t+'"]');if(el){el.click();return true}return false},lt);if(ok){await pg.waitForTimeout(7000);const r2=await pg.evaluate(()=>{const t=(document.getElementById('shBody')||{}).innerText||'';return {tab:cur.tab,has270:/\b270\b/.test(t),text:t.replace(/\s+/g,' ').slice(0,3000)}});out.league.push({code,stats:true,...r2});break;}}
    }
  }
  out.pageErrors=pageErrors.slice(0,10);
  for(const k of Object.keys(out))console.log(k+' '+JSON.stringify(out[k]));
  await b.close();
})().catch(e=>{console.log('FATAL '+String(e&&e.stack||e).slice(0,800));process.exit(0)});
