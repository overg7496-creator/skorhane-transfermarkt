// Tekrar açılış ve yarış testleri (ağ taklit edilir; masaüstü Chromium 412 px — gerçek Android değildir).
// 1) Geç gelen eski oyuncu yanıtı yeni oyuncunun profiline yazılmamalı. 2) API hatasında önceki doğru veri kaybolmamalı.
// 3) Hızlı sezon değişiminde ekrandaki sezonun verisi doğru olmalı. 4) Hızlı lig değişiminde eski ligin tablosu yeni lige yazılmamalı.
// 5) Hızlı sekme geçişinde hata olmamalı.
const {chromium}=require('playwright');
const file=process.argv[2];
const recent=(team,n)=>({matches:Array.from({length:n},(_,i)=>({date:'2026-12-'+String(14-i).padStart(2,'0'),opponent:'Rakip '+i,home:{name:team},away:{name:'Rakip '+i},scoreHome:1,scoreAway:0,rating:7,minutes:90,goals:0,assists:0,statGroups:[]})),source:'PitchAPI'});
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:412,height:900}});const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,120)));
  let failProfile=false;
  await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
    const url=new URL(u),p=url.pathname,q=url.searchParams;let body={},status=200,delay=0;
    if(p==='/player-profile'){const tm=q.get('tm');if(failProfile&&tm==='2'){status=500;body={error:'x'};}else body={profileReady:true,tmId:tm,player:{name:tm==='1'?'Oyuncu A':'Oyuncu B'},bio:{'Şu Anki Takım':tm==='1'?'Takım A':'Takım B'},seasons:[],recentMatches:[]};}
    else if(p==='/pitch-player-recent'){const tm=q.get('tm');if(tm==='1')delay=1500;body=recent(tm==='1'?'Takım A':'Takım B',tm==='1'?5:9);if(failProfile&&tm==='2'){status=500;body={error:'x'};}}
    else if(p==='/team'){const y=q.get('season');delay=y==='2025'?1200:100;body={team:{id:'432',name:'Galatasaray'},code:'tur.1',groups:[{name:'Lig '+y,matches:[]}],tables:[],seasons:[2026,2025]};}
    else if(p==='/pitch-team-standings'){const c=q.get('code');delay=c==='tur.1'?1500:50;body={tables:[{name:c,rows:[{rank:1,team:{id:'x',name:c==='tur.1'?'TR Takım':'EN Takım'},points:30,played:12}]}]};}
    if(delay)await new Promise(res=>setTimeout(res,delay));
    return r.fulfill({status,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)})});
  await pg.goto('file://'+file);await pg.waitForTimeout(400);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();showSheet();});
  const out={};
  // 1) yarış
  await pg.evaluate(()=>{openPlayer({name:'Oyuncu A',tm:'1',team:'Takım A'});setTimeout(()=>openPlayer({name:'Oyuncu B',tm:'2',team:'Takım B'}),100);});
  await pg.waitForTimeout(2600);
  out.race=await pg.evaluate(()=>({name:cur.it.name,recent:(cur.pitchRecentMatches||[]).length,team:((cur.pitchRecentMatches||[])[0]||{}).home&&cur.pitchRecentMatches[0].home.name}));
  // 2) hata sonrası tekrar açılış: önceki veri korunur
  failProfile=true;
  await pg.evaluate(()=>openPlayer({name:'Oyuncu B',tm:'2',team:'Takım B'}));await pg.waitForTimeout(1500);
  out.afterError=await pg.evaluate(()=>({name:cur.it.name,info:!!cur.info,recent:(cur.pitchRecentMatches||[]).length,text:/Son Maç Performansı/.test(document.getElementById('sheet').innerText)}));
  failProfile=false;
  // 5) hızlı sekme geçişi
  for(const t of ['maclar','kariyer','analiz','ozet','maclar','ozet'])await pg.evaluate(t=>{const el=document.querySelector('[data-pt="'+t+'"]');if(el)el.click();},t);
  await pg.waitForTimeout(400);
  out.tabsOk=await pg.evaluate(()=>cur.tab==='ozet'&&(cur.pitchRecentMatches||[]).length>0);
  // 3) hızlı sezon değişimi
  await pg.evaluate(()=>openTeam(JSON.stringify(['432','tur.1','Galatasaray','Galatasaray','','',2026,''])));await pg.waitForTimeout(400);
  await pg.evaluate(()=>{changeTeamSeason(2025);setTimeout(()=>changeTeamSeason(2026),100);});await pg.waitForTimeout(1900);
  out.season=await pg.evaluate(()=>({season:cur.season,group:cur.data&&cur.data.groups&&cur.data.groups[0]&&cur.data.groups[0].name}));
  // 4) hızlı lig değişimi
  await pg.evaluate(()=>{openLeague('Süper Lig','tur.1');setTimeout(()=>openLeague('Premier Lig','eng.1'),100);});await pg.waitForTimeout(2200);
  out.league=await pg.evaluate(()=>({code:cur.code,top:cur.data&&cur.data.tables&&cur.data.tables[0]&&cur.data.tables[0].rows&&cur.data.tables[0].rows[0]&&cur.data.tables[0].rows[0].team.name}));
  out.errors=errors;
  console.log(JSON.stringify(out));await b.close();
})();
