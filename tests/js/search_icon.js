// Madde 12: üstte yalnız büyüteç; ana sayfa arama kutusu gizli; arama ekranında "Maçlar" türü yüklü listede arar ve maçı açar.
// Simülasyon (ağ yok), masaüstü Chromium 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};const btn=document.getElementById('searchBtn').getBoundingClientRect();r.btnW=Math.round(btn.width);r.btnH=Math.round(btn.height);
    r.qHidden=getComputedStyle(document.getElementById('q')).display==='none';
    const mk=(id,code,name,country,h,a)=>({fixture:{id,date:'2026-12-19T17:00:00Z',status:{short:'NS'}},league:{id:code,code,name,country},teams:{home:{name:h},away:{name:a}},goals:{home:null,away:null}});
    state.data=[mk('e:tur.1:1','tur.1','Süper Lig','Türkiye','Galatasaray','Fenerbahçe'),mk('e:eng.1:2','eng.1','Premier Lig','İngiltere','Arsenal','Chelsea'),mk('s:x:3','','Thai FA Cup','Thailand','Buriram','Port')];
    openSearch();document.querySelector('[data-st="match"]').click();
    const i=document.getElementById('psq');i.value='fener';i.dispatchEvent(new Event('input'));
    await new Promise(r=>setTimeout(r,400));
    r.rows=[...document.querySelectorAll('#psr .ps2-match')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    i.value='ingiltere';i.dispatchEvent(new Event('input'));await new Promise(r=>setTimeout(r,400));
    r.byCountry=document.querySelectorAll('#psr .ps2-match').length;
    let opened='';window.openMatch=id=>{opened=id};document.querySelector('#psr .ps2-match').click();r.opened=opened;
    r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
