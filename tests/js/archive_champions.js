// Madde 25: arşiv ekranında şampiyon sayıları (aynı kulübün "SK", "JK" ekli yazımları tek kulüptür), kaynak notu, tek yıllık turnuva etiketi. Ağ yok, 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={},tidy=x=>x.innerText.replace(/\s+/g,' ').trim();
    window.api=async(p)=>{if(p.startsWith('/league-history?'))return {seasons:[{year:2025,champion:{name:'Galatasaray',source:'Transfermarkt'}},{year:2024,champion:{name:'Galatasaray',source:'Transfermarkt'}},{year:2023,champion:{name:'Galatasaray SK',source:'Wikidata'}},{year:2022,champion:{name:'Fenerbahçe',source:'Wikidata'}},{year:1959,champion:{name:'Beşiktaş JK',source:'Wikidata'}}]};return {};};
    openArchive();for(let i=0;i<60&&document.querySelectorAll('.arc-hr').length<5;i++)await new Promise(r=>setTimeout(r,50));
    r.top=lgTops(cur.history,cur.history.seasons).map(x=>[lgClub(x.name),x.n]);r.rows=[...document.querySelectorAll('.arc-hr')].map(tidy);r.note=[...document.querySelectorAll('#shBody .ds-note,#shBody .ds-src')].map(tidy).join(' | ');r.head=tidy(document.querySelector('.hb-lg'));
    r.wc=leagueSeasonText('fifa.world',2022);r.lig=leagueSeasonText('tur.1',2022);r.nations=leagueSeasonText('uefa.nations',2024);r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    let opened=null;window.openLeague=(n,c)=>{opened=[n,c]};document.querySelector('.hb-lg').click();r.opened=opened;
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
