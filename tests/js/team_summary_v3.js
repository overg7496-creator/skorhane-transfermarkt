// Görev 4: Takım Özeti yeni kartları (Sonraki Maç, Son 5 Sezon, En İyi Oyuncular, Kadro Değeri, Başarılar). Veri simülasyon;
// masaüstü Chromium 360 ve 412 px (gerçek Android değil). Taşma, gelecekteki maç seçimi, eksik sezonun uydurulmaması denetlenir.
const {chromium}=require('playwright');
const file=process.argv[2],shotDir=process.argv[3]||'';
(async()=>{
  const b=await chromium.launch();const out={};
  for(const w of [360,412]){
    const pg=await b.newPage({viewport:{width:w,height:900}});const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,140)));
    await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'});});
    await pg.goto('file://'+file);await pg.waitForTimeout(300);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
    await pg.evaluate(()=>{if(typeof showSheet==='function')showSheet();openTeam(JSON.stringify(['432','tur.1','Galatasaray','Galatasaray','','',2026,'']))});
    await pg.waitForTimeout(400);
    const r=await pg.evaluate(()=>{
      const past=new Date(Date.now()-3*864e5).toISOString(),fut=new Date(Date.now()+2*864e5).toISOString(),fut2=new Date(Date.now()+9*864e5).toISOString();
      const mk=(id,date,st,h,a)=>({fixture:{id,date,status:{short:st}},league:{name:'Süper Lig'},teams:{home:{name:h},away:{name:a}},goals:{home:st==='FT'?2:null,away:st==='FT'?1:null}});
      cur.data={team:{id:'432',name:'Galatasaray',achievements:[{title:'Süper Lig',count:25},{title:'Türkiye Kupası',count:19},{title:'UEFA Avrupa Ligi',count:1}]},code:'tur.1',groups:[{matches:[mk('p1',past,'FT','Galatasaray','Rizespor'),mk('n2',fut2,'NS','Galatasaray','Konyaspor'),mk('n1',fut,'NS','Beşiktaş Uzun İsimli Kulüp','Galatasaray')]}],tables:[],seasons:[2026],warning:''};
      cur.teamDataLoaded=true;cur.pitchTeamHistory={seasons:[{season:'2025/26',rank:1,points:85,wins:26,draws:7,losses:1,available:true},{season:'2024/25',rank:1,points:95,wins:30,draws:5,losses:1,available:true},{season:'2023/24',rank:1,points:102,wins:33,draws:3,losses:2,available:true},{season:'2022/23',rank:null,available:false},{season:'2021/22',rank:13,points:46,wins:11,draws:13,losses:14,available:true}]};
      cur.pitchTeamHistoryKey='x';cur.pitchTeamHistoryLoading=false;
      cur.pitchTeamStats={done:true,team:{},players:{a:{id:'p_1',name:'Victor Osimhen',goals:9,assists:3,apps:8},b:{id:'p_2',name:'Mauro Icardi',goals:4,assists:5,apps:12},c:{id:'p_3',name:'Barış Alper Yılmaz',goals:3,assists:6,apps:15}}};
      cur.tmTeamStats={squadMarketValueEur:412500000,squadMarketValueChangePercent:3.4,marketValueCoverage:{valuedPlayers:30,totalPlayers:32}};
      cur.roster=[{name:'Victor Osimhen',marketValueEur:75000000},{name:'Barış Alper Yılmaz',marketValueEur:30000000},{name:'Uğurcan Çakır',marketValueEur:22000000},{name:'X',marketValueEur:null}];
      cur.tab='ozet';renderTeam();
      const t=document.getElementById('sheet').innerText;
      return {nextIsFuture:/Beşiktaş Uzun İsimli Kulüp/.test(t)&&/Deplasman/.test(t)&&!/Rizespor/.test(t.split('Son 5 Sezonun')[0]),hist:document.querySelectorAll('#shBody .ts3-hist-col').length,missingSeason:/kayıt yok/.test(t),leaders:document.querySelectorAll('#shBody .ts3-lead-row').length,criteria:/gol katk/i.test(t)&&/PitchAPI/.test(t),value:/€412\.5 mn|€0\.41 mr|412/.test(t),top3:document.querySelectorAll('#shBody .ts3-mv>div').length,trophies:document.querySelectorAll('#shBody .ts3-trophies>div').length,
        overflow:document.documentElement.scrollWidth>window.innerWidth+1,cardOverflow:[...document.querySelectorAll('#shBody .ts3-card')].some(el=>el.scrollWidth>el.clientWidth+1)};
    });
    if(shotDir){for(let k=0;k<4;k++){await pg.evaluate(k=>{const sh=document.getElementById('sheet');if(sh)sh.scrollTop=k*800;},k);await pg.waitForTimeout(150);await pg.screenshot({path:shotDir+'/team_summary_'+w+'_'+k+'.png'});}}
    out[w]={...r,errors};await pg.close();
  }
  console.log(JSON.stringify(out));await b.close();
})();
