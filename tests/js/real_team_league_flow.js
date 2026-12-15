// GERÇEK VERİ uçtan uca: takım profili (sezon istatistikleri, maçlar, kadro, tekrar açılış), karşılaştırma araması,
// lig sayfası (sezon seçimi, geçmiş sezon puan durumu, tarihçe süresi). Masaüstü Chromium 412 px — gerçek Android değildir.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:915}})).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.goto('file://'+file);await pg.waitForTimeout(1500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out={team:[],teamTabs:[],compare:[],league:{},errors};
  const sheetText=()=>pg.evaluate(()=>(document.getElementById('sheet')||{}).innerText||'');
  const waitFor=async(fn,limit)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn))return Date.now()-s;await pg.waitForTimeout(200);}return null;};
  // Takım: 3 açılış
  const TEAM=JSON.stringify(['432','tur.1','Galatasaray','Galatasaray','','',2026,'']);
  for(let k=1;k<=3;k++){
    const s=Date.now();await pg.evaluate(key=>openTeam(key),TEAM);
    const tSeason=await waitFor(()=>!!(cur&&cur.teamSeason&&cur.teamSeason.record||cur&&cur.teamSeason&&cur.teamSeason.available===false),20000);
    const tData=await waitFor(()=>!!(cur&&cur.data&&cur.data.team),20000);
    const info=await pg.evaluate(()=>({avail:cur.teamSeason&&cur.teamSeason.available,reason:cur.teamSeason&&cur.teamSeason.reason,rec:cur.teamSeason&&cur.teamSeason.record&&[cur.teamSeason.record.matches,cur.teamSeason.record.wins,cur.teamSeason.record.draws,cur.teamSeason.record.losses,cur.teamSeason.record.goalsFor,cur.teamSeason.record.goalsAgainst,cur.teamSeason.record.points].join('/'),
      strengths:(cur.teamSeason&&cur.teamSeason.strengths||[]).map(x=>x.label+' '+x.rank+'/'+x.of),weak:(cur.teamSeason&&cur.teamSeason.weaknesses||[]).map(x=>x.label+' '+x.rank+'/'+x.of)}));
    const txt=await sheetText();
    out.team.push({open:k,msSeason:tSeason,msData:tData,...info,hasSection:/Sezon İstatistikleri/.test(txt),oldBox:/Ortalama Puan/.test(txt),next:(txt.match(/Sonraki Maç[^\n]*\n[^\n]*\n[^\n]*/)||[''])[0].replace(/\n/g,' | ').slice(0,120)});
    await pg.waitForTimeout(500);
  }
  for(const tab of ['maclar','kadro','puan','ozet']){
    await pg.evaluate(t=>{const el=[...document.querySelectorAll('.team-reference-tabs [data-tt], .team-reference-tabs div')].find(x=>(x.dataset.tt||x.dataset.ttab||x.dataset.teamTab||'')===t);if(el)el.click();},tab);
    const ms=await waitFor(()=>!/yükleniyor/i.test((document.getElementById('sheet')||{}).innerText||''),8000);
    const txt=await sheetText();out.teamTabs.push({tab,ms,len:txt.length,loading:/yükleniyor/i.test(txt),sample:txt.slice(0,0)});
  }
  try{
  // Karşılaştırma araması (Osimhen profilinden)
  await pg.evaluate(()=>openPlayer({name:'Victor Osimhen',tm:'401923',team:'Galatasaray'}));
  await waitFor(()=>!!(cur&&cur.info),15000);
  await pg.evaluate(()=>openComparisonPicker('player'));
  out.compareOverlay=await pg.evaluate(()=>({overlay:!!document.getElementById('skCompareOverlay'),input:!!document.querySelector('.sk-compare-search'),curKind:cur&&cur.kind}));
  for(const q of ['Fıratcan','Firatcan','Icardi','Kerem Aktürkoğlu','Ødegaard']){
    const s=Date.now();
    await pg.evaluate(v=>{const i=document.querySelector('.sk-compare-search');if(!i)throw new Error('arama kutusu yok');i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}));},q);
    const ms=await waitFor(()=>{const r=document.querySelector('.sk-compare-results');return r&&r.innerText.trim().length>0;},15000);
    const res=await pg.evaluate(()=>{const r=document.querySelector('.sk-compare-results');return {n:r?r.querySelectorAll('button').length:0,text:r?r.innerText.slice(0,120):''}});
    out.compare.push({q,ms,...res});
  }
  // Seç: ilk sonuç ve karşılaştırma tablosu
  await pg.evaluate(v=>{const i=document.querySelector('.sk-compare-search');i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}));},'Icardi');
  await waitFor(()=>document.querySelectorAll('.sk-compare-results button').length>0,15000);
  await pg.evaluate(()=>{const btn=document.querySelector('.sk-compare-results button');if(btn)btn.click();});
  const cms=await waitFor(()=>!!document.querySelector('.compare-metric-table'),25000);
  out.compareTable={ms:cms,rows:await pg.evaluate(()=>document.querySelectorAll('.compare-metric-row').length),sections:await pg.evaluate(()=>[...document.querySelectorAll('.compare-metric-section')].map(x=>x.innerText))};
  await pg.evaluate(()=>closeComparisonPicker());
  }catch(e){out.compareError=String(e&&e.message||e).slice(0,200);}
  // Lig: sezon seçenekleri, geçmiş sezon, tarihçe
  for(const [name,code] of [['Süper Lig','tur.1'],['Allsvenskan','swe.1'],['Premier Lig','eng.1']]){
    const L={};const s0=Date.now();
    await pg.evaluate(([n,c])=>openLeague(n,c),[name,code]);
    L.msStandings=await waitFor(()=>!!(cur&&cur.data&&Array.isArray(cur.data.tables)&&cur.data.tables.length&&cur.data.tables[0].rows&&cur.data.tables[0].rows.length),25000);
    L.seasonOptions=await pg.evaluate(()=>[...document.querySelectorAll('#leagueSeason option')].map(o=>o.value).slice(0,8));
    L.curSeason=await pg.evaluate(()=>cur.season);
    L.top=await pg.evaluate(()=>{const r=cur.data&&cur.data.tables&&cur.data.tables[0]&&cur.data.tables[0].rows||[];return r.slice(0,2).map(x=>(x.team&&x.team.name)+':'+x.points+'p/'+x.played)});
    const prev=Number(L.curSeason)-1;
    await pg.evaluate(y=>changeLeagueSeason(y),prev);
    L.msPrev=await waitFor(()=>!!(cur&&Number(cur.season)===Number(window.__y||0)||true),100);
    L.msPrevStandings=await waitFor(()=>!!(cur&&cur.data&&Array.isArray(cur.data.tables)&&cur.data.tables.length&&cur.data.tables[0].rows&&cur.data.tables[0].rows.length),25000);
    L.prevSeason=await pg.evaluate(()=>cur.season);
    L.prevTop=await pg.evaluate(()=>{const r=cur.data&&cur.data.tables&&cur.data.tables[0]&&cur.data.tables[0].rows||[];return r.slice(0,2).map(x=>(x.team&&x.team.name)+':'+x.points+'p/'+x.played)});
    await pg.evaluate(()=>{const el=document.querySelector('[data-ltab="tarihce"]');if(el)el.click();});
    L.msHistory=await waitFor(()=>!/yükleniyor/i.test((document.getElementById('sheet')||{}).innerText||''),30000);
    L.historyText=(await sheetText()).replace(/\s+/g,' ').slice(0,300);
    out.league[code]=L;
  }
  console.log(JSON.stringify(out));
  await b.close();
})();
