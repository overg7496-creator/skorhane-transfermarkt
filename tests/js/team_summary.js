// Takım Özeti: sezon istatistikleri (takım verisi), güçlü/gelişime açık yönler; kadro yokken sonsuz döngü olmamalı.
// Masaüstü Chromium, 360 px mobil boyut taklidi; ağ taklit edilir.
const {chromium}=require('playwright');
const file=process.argv[2];
const season={available:true,code:'tur.1',season:2026,team:{id:'t_1',name:'Galatasaray'},leagueTeams:18,
  record:{matches:15,wins:12,draws:2,losses:1,goalsFor:37,goalsAgainst:19,points:38,cleanSheets:5,failedToScore:1,home:{matches:8,wins:7,draws:1,losses:0,goalsFor:20,goalsAgainst:12},away:{matches:7,wins:5,draws:1,losses:1,goalsFor:17,goalsAgainst:7},
    perMatch:{shots:20.07,shotsOnTarget:7.13,xg:2.08,xgAgainst:1.11,keyPasses:14.87},extended:{matches:1,passAccuracy:null},form:['W','W','D','W','W']},
  metrics:[],strengths:[{label:'Maç başı atılan gol',value:2.47,leagueAverage:1.4,rank:1,of:18,digits:2}],weaknesses:[],note:'Değerler depodaki tamamlanmış lig maçlarından hesaplanır.'};
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:740}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,140)));
  let rosterCalls=0;
  await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
    if(!/workers\.dev|supabase\.co/.test(u))return r.fulfill({status:404,body:''});
    const p=new URL(u).pathname;let body={};
    if(p==='/pitch-team-season')body=season;
    else if(p==='/tm-team-data')body={found:true,team:{name:'Galatasaray'},roster:[],players:{}};
    else if(p==='/team')body={team:{id:'432',name:'Galatasaray'},code:'tur.1',groups:[],tables:[],seasons:[2026]};
    else if(p==='/roster'){rosterCalls++;body={players:[]};}
    return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)});});
  await pg.goto('file://'+file);await pg.waitForTimeout(300);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  await pg.evaluate(()=>openTeam(JSON.stringify(['432','tur.1','Galatasaray','Galatasaray','','',2026,''])));
  await pg.waitForTimeout(2500);
  const txt=await pg.evaluate(()=>document.getElementById('sheet').innerText);
  const overflow=await pg.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+1);
  console.log(JSON.stringify({errors,hasSeason:/Sezon İstatistikleri/.test(txt),hasRecord:/Galibiyet\s*12/.test(txt)&&/Puan\s*38/.test(txt),hasSides:/İç saha/.test(txt)&&/Deplasman/.test(txt),
    hasStrength:/Güçlü yönler/.test(txt)&&/ligde 1\. \/ 18/.test(txt),oldBox:/Ortalama Puan/.test(txt),noPossession:!/Topa sahip olma\s*\d/.test(txt),rosterCalls,overflow}));
  await b.close();
})();
