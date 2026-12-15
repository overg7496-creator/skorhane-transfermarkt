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
  // Gerçek karşılaştırma ekranı (laboratuvar): Osimhen profilinden aç, ara, ekle
  await pg.evaluate(()=>openPlayer({name:'Victor Osimhen',tm:'401923',team:'Galatasaray'}));
  await waitFor(()=>!!(cur&&cur.info),15000);
  await pg.evaluate(()=>window.SkorHaneModules.openComparison('player'));
  out.compareOverlay=await pg.evaluate(()=>({input:!!document.getElementById('skAiCompareQuery')}));
  for(const q of ['Fıratcan','Firatcan','Icardi','Kerem Aktürkoğlu','Ødegaard']){
    await pg.evaluate(v=>{const i=document.getElementById('skAiCompareQuery');i.value=v;document.getElementById('skAiCompareFind').click();},q);
    const ms=await waitFor(()=>{const r=document.getElementById('skAiCompareResults');return r&&!/Aranıyor/.test(r.innerText)&&r.innerText.trim().length>0;},20000);
    const res=await pg.evaluate(()=>{const r=document.getElementById('skAiCompareResults');return {n:r?r.querySelectorAll('[data-sk-compare-add]').length:0,text:r?r.innerText.replace(/\s+/g,' ').slice(0,100):''}});
    out.compare.push({q,ms,...res});
  }
  await pg.evaluate(v=>{const i=document.getElementById('skAiCompareQuery');i.value=v;document.getElementById('skAiCompareFind').click();},'Icardi');
  await waitFor(()=>document.querySelectorAll('[data-sk-compare-add]').length>0,20000);
  const before=await pg.evaluate(()=>document.querySelectorAll('.sk-ai-compare-table tr, .sk-ai-compare-row, table tr').length);
  await pg.evaluate(()=>{const btn=document.querySelector('[data-sk-compare-add]');if(btn)btn.click();});
  await pg.waitForTimeout(6000);
  out.compareTable={rowsBefore:before,text:await pg.evaluate(()=>{const o=document.getElementById('skAiCompareOutput');return o?o.innerText.replace(/\s+/g,' ').slice(0,600):'';})};
  // Takım karşılaştırması: Galatasaray + Fenerbahçe
  await pg.evaluate(k=>openTeam(k),JSON.stringify(['432','tur.1','Galatasaray','Galatasaray','','',2026,'']));
  await waitFor(()=>!!(cur&&cur.data),15000);
  await pg.evaluate(()=>window.SkorHaneModules.openComparison('team'));
  await pg.waitForTimeout(3000);
  await pg.evaluate(v=>{const i=document.getElementById('skAiCompareQuery');i.value=v;document.getElementById('skAiCompareFind').click();},'Fenerbahçe');
  await waitFor(()=>document.querySelectorAll('[data-sk-compare-add]').length>0,20000);
  await pg.evaluate(()=>{const btn=document.querySelector('[data-sk-compare-add]');if(btn)btn.click();});
  await pg.waitForTimeout(8000);
  out.teamCompare=await pg.evaluate(()=>{const o=document.getElementById('skAiCompareOutput');return o?o.innerText.replace(/\s+/g,' ').slice(0,900):'';});

  }catch(e){out.compareError=String(e&&e.message||e).slice(0,200);}
  // Lig: sezon seçenekleri, geçmiş sezon, tarihçe
  for(const [name,code] of [['Süper Lig','tur.1'],['Allsvenskan','swe.1'],['Premier Lig','eng.1']]){
    const L={};const s0=Date.now();const reqs=[];const onReq=r=>{const u=r.url();if(/workers\.dev/.test(u))reqs.push({u:new URL(u).pathname+new URL(u).search.slice(0,60),s:Date.now()-s0,r});};const onFin=async r=>{const x=reqs.find(q=>q.r===r);if(x){x.e=Date.now()-s0;try{x.st=(await r.response()).status()}catch(_){}}};pg.on('request',onReq);pg.on('requestfinished',onFin);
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
    L.requests=reqs.filter(q=>q.s<30000).slice(0,14).map(q=>({u:q.u,s:q.s,e:q.e,st:q.st}));pg.off('request',onReq);pg.off('requestfinished',onFin);
    out.league[code]=L;
  }
  console.log(JSON.stringify(out));
  await b.close();
})();
