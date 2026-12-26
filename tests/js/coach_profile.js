// Madde 19: teknik direktör profili sekmeleri, maç başına puan = (3G+B)/O, tutarsız satırda oran yok, kupalar/başarılar ayrımı. Simülasyon.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:390,height:844}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(()=>{
    const j={role:'coach',bio:{'Doğum Tarihi':'19.10.1973','Uyruk':'Türkiye','Şu Anki Takım':'Galatasaray'},coach:[{'Dönem':'2022–','Takım':'Galatasaray','O':159,'G':127,'B':20,'M':12},{'Dönem':'2019–2021','Takım':'İstanbul Başakşehir','O':50,'G':20,'B':10,'M':25},{'Dönem':'2017–2018','Takım':'Sivasspor','O':null,'G':null,'B':null,'M':null}],
      honours:{available:true,url:'https://en.wikipedia.org/wiki/Okan_Buruk',groups:[{role:'player',group:'Galatasaray',individual:false,items:[{title:'Süper Lig',years:['1992–93','1993–94']}]},{role:'manager',group:'Galatasaray',individual:false,items:[{title:'Süper Lig',years:['2022–23','2023–24','2024–25']},{title:'Turkish Super Cup',years:['2023']}]},{role:'manager',group:'Individual',individual:true,items:[{title:'Süper Lig Manager of the Season',years:['2022–23']}]}]}};
    const tabs={};
    for(const tab of ['profil','kariyer','kupalar','basarilar']){showSheet();cur={kind:'player',it:{name:'Okan Buruk',role:'coach'},tab,f:'toplam',info:j,stats:j,infoLoaded:true,statsLoaded:true};renderPlayer();tabs[tab]=(document.getElementById('shBody').innerText||'').replace(/\s+/g,' ');if(tab==='kariyer')tabs.spells=[...document.querySelectorAll('#shBody .coach-career-card')].map(x=>x.innerText.replace(/\s+/g,' ').trim())}
    const total=(cur.tab='kariyer',renderPlayer(),[...document.querySelectorAll('#shBody .coach-total')].map(x=>x.innerText.replace(/\s+/g,' ').trim())),sub=document.querySelector('#shBody .px-sub').innerText.replace(/\s+/g,' ').trim();
    return {tabNames:[...document.querySelectorAll('#shBody [data-pt]')].map(x=>x.textContent),
      spells:tabs.spells,total,sub,profil:tabs.profil.slice(0,600),kupalar:tabs.kupalar.slice(0,600),basarilar:tabs.basarilar.slice(0,600)};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
