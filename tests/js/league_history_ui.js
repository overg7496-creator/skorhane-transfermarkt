// Madde 25 (19 Ara): lig Tarihçe sekmesi — iki kaynak farklı şampiyon gösteriyorsa sezon kartında açık not; takvim yılı liginde
// tek yıl etiketi. 360 px, ağ yok, sahte window.api.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};
    window.api=async()=>({});
    const hist=(code,seasons)=>({kind:'league',code,name:'Lig',tab:'tarihce',season:2025,data:{name:'Lig'},history:{seasons}});
    cur=hist('aut.1',[{year:2013,champion:{name:'Red Bull Salzburg',source:'Transfermarkt',conflict:{source:'Wikidata',name:'SK Rapid Wien'}}},{year:2012,champion:{name:'Austria Vienna',source:'Transfermarkt'}}]);
    r.aut=leagueHistoryHTML(cur);
    cur=hist('bra.1',[{year:2025,champion:{name:'CR Flamengo',source:'Transfermarkt'}},{year:2024,champion:{name:'Botafogo',source:'Transfermarkt'}}]);
    r.bra=leagueHistoryHTML(cur);
    document.body.insertAdjacentHTML('beforeend','<div id="lhTest" style="width:360px">'+r.aut+'</div>');
    const el=document.querySelector('#lhTest');
    r.notes=[...el.querySelectorAll('.lh2-conflict')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    r.headers=[...el.querySelectorAll('.lh2-card header b')].map(x=>x.innerText.trim());
    r.overflow=el.scrollWidth>360;
    const d=document.createElement('div');d.innerHTML=r.bra;r.braHeaders=[...d.querySelectorAll('.lh2-card header b')].map(x=>x.textContent.trim());r.braNotes=d.querySelectorAll('.lh2-conflict').length;
    delete r.aut;delete r.bra;return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
