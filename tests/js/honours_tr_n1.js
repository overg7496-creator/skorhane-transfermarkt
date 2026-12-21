// Madde 1 (21 Ara): teknik direktör Kupalar/Başarılar, oyuncu Başarılar ve takım Başarılar sekmeleri gerçek Wikipedia verisiyle (sabit dosya)
// çizilir; ekrandaki metin döndürülür. İngilizce kelime denetimi Python tarafında bağımsız listeyle yapılır.
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{
  const coaches=JSON.parse(fs.readFileSync(process.argv[3],'utf8')).coaches;
  const players=JSON.parse(fs.readFileSync(process.argv[4],'utf8')).players;
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(({coaches,players})=>{
    const res={coaches:{},players:{}};
    for(const [name,h] of Object.entries(coaches)){
      const j={role:'coach',bio:{},coach:[],honours:{available:true,url:h.url,groups:h.groups}};
      const tabs={};
      for(const tab of ['kupalar','basarilar']){showSheet();cur={kind:'player',it:{name,role:'coach'},tab,f:'toplam',info:j,stats:j,infoLoaded:true,statsLoaded:true};renderPlayer();
        const body=document.querySelector('#shBody');tabs[tab]=[...body.querySelectorAll('.coach-honours-group')].map(x=>x.innerText).join('\n');}
      res.coaches[name]=tabs;
    }
    for(const [name,p] of Object.entries(players)){
      const j={bio:{},seasons:[],achievements:p.trophies,achievementSource:p.source};
      showSheet();cur={kind:'player',it:{name},tab:'basarilar',f:'toplam',info:j,stats:j,infoLoaded:true,statsLoaded:true,playerAchievements:p.trophies,playerAchievementsLoaded:true,playerAchievementsSource:p.source,wikiBioLoaded:true};
      try{renderPlayer();}catch(e){res.players[name]='HATA '+e.message;continue;}
      res.players[name]=[...document.querySelectorAll('#shBody .player-honours-list')].map(x=>x.innerText).join('\n');
    }
    return res;
  },{coaches,players});
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
