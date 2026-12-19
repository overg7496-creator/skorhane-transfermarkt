// Madde 25: arşiv ekranında şampiyonlar kartı (sayım, son sezonlar, kaynak) ve tek yıllık turnuva etiketi. Ağ yok, 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};const calls=[];
    window.api=async(p)=>{calls.push(p);if(p.startsWith('/league-history?'))return {seasons:[{year:2025,champion:{name:'Galatasaray',source:'Transfermarkt'}},{year:2024,champion:{name:'Galatasaray',source:'Transfermarkt'}},{year:2023,champion:{name:'Galatasaray SK',source:'Wikidata'}},{year:2022,champion:{name:'Fenerbahçe',source:'Wikidata'}},{year:1959,champion:{name:'Beşiktaş JK',source:'Wikidata'}}]};if(p.startsWith('/pitch-league-catalog'))return {leagues:[]};return {};};
    window.loadPitchLeagueCatalog=async()=>[{code:'tur.1',name:'Süper Lig',country:'Türkiye'},{code:'fifa.world',name:'Dünya Kupası',country:''}];
    openArchive();await new Promise(r=>setTimeout(r,300));
    r.list=[...document.querySelectorAll('.archive-champ-list > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    r.sub=(document.querySelector('.archive-champ-sub')||{}).innerText||'';
    r.recent=document.querySelectorAll('.archive-champ-recent span').length;
    r.note=[...document.querySelectorAll('.archive-champ .data-lab-note')].map(x=>x.innerText).join('|');
    r.wc=leagueSeasonText('fifa.world',2022);r.lig=leagueSeasonText('tur.1',2022);r.nations=leagueSeasonText('uefa.nations',2024);
    r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    let opened=null;const oo=window.openLeague;window.openLeague=(n,c)=>{opened=[n,c];cur={kind:'league',tab:'ozet'};};window.renderLeague=()=>{};
    document.querySelector('[data-archive-history]').click();r.opened=opened;r.tab=cur.tab;
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
