// Madde 46-48: branş değiştirme ve basketbol listesi (canlı/biten/başlayacak filtreleri, kaynak bağlantısı). Ağ yok, 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(700);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();localStorage.removeItem('skorhane.sport');});
  const out=await pg.evaluate(async()=>{
    const r={};const calls=[];const oldApi=window.api;
    window.api=async(p,t)=>{calls.push(p);if(p.startsWith('/basketball?'))return {date:'2026-12-19',items:[{id:'a',time:'2026-12-19T17:00:00Z',status:'LIVE',statusText:'3rd quarter',league:{name:'EuroLeague',country:'Europe'},home:{name:'Fenerbahçe Beko',score:61},away:{name:'Real Madrid',score:58}},{id:'b',time:'2026-12-19T20:00:00Z',status:'NS',league:{name:'NBA',country:'USA'},home:{name:'Lakers',score:null},away:{name:'Celtics',score:null}},{id:'c',time:'2026-12-19T12:00:00Z',status:'FT',league:{name:'Basketbol Süper Ligi',country:'Turkey'},home:{name:'Anadolu Efes',score:88},away:{name:'Beşiktaş',score:80}}]};return oldApi?oldApi(p,t):{};};
    r.initial=state.sport;
    document.querySelector('#sportSwitch [data-sport="basketball"]').click();await new Promise(r=>setTimeout(r,300));
    r.sport=state.sport;r.saved=localStorage.getItem('skorhane.sport');
    r.leagues=[...document.querySelectorAll('.bb-lg .lh b')].map(x=>x.innerText);
    r.rows=[...document.querySelectorAll('.bb-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    document.querySelector('#tabs [data-k="live"]').click();await new Promise(r=>setTimeout(r,100));r.live=document.querySelectorAll('.bb-row').length;
    r.credit=!!document.querySelector('a[href="https://sportscore.com/"]');
    r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    state.tab='all';document.querySelector('#sportSwitch [data-sport="football"]').click();await new Promise(r=>setTimeout(r,100));r.back=state.sport;r.bbGone=!document.querySelector('.bb-row');
    r.calls=calls.filter(c=>c.startsWith('/basketball?')).length;
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
