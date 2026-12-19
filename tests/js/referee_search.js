// Madde 11/20: arama ekranında "Hakem" türü, sonuç satırı ve hakem profili (Wikidata/Wikipedia). Simülasyon (ağ yok), 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};const calls=[];
    window.api=async(path)=>{calls.push(path);
      if(path.startsWith('/search?')&&/type=referee/.test(path))return {items:/meler/i.test(path)?[{id:'Q1',qid:'Q1',name:'Halil Umut Meler',country:'Türkiye',born:'1986',photo:'',type:'referee'}]:[]};
      if(path.startsWith('/referee-profile?'))return {available:true,qid:'Q1',name:'Halil Umut Meler',photo:'',born:'1986-08-01',birthPlace:'İzmir',country:'Türkiye',citizenship:['Türkiye'],heightCm:null,tournaments:['2024 Avrupa Futbol Şampiyonası'],about:'Halil Umut Meler Türk futbol hakemidir.',aboutLang:'tr',wikiUrl:'https://tr.m.wikipedia.org/wiki/Halil_Umut_Meler'};
      if(path.startsWith('/referee-stats?'))return {available:false,message:'Bu hakem için geçmiş maç kaydı bulunamadı.'};
      return {items:[]};};
    openSearch();
    r.types=[...document.querySelectorAll('.search-type-btn')].map(x=>x.dataset.st);
    document.querySelector('[data-st="referee"]').click();
    r.head=document.getElementById('psh').innerText.replace(/\s+/g,' ').trim();
    r.examples=document.querySelectorAll('[data-search-sample="referee"]').length;
    const i=document.getElementById('psq');i.value='meler';i.dispatchEvent(new Event('input'));
    await new Promise(r=>setTimeout(r,700));
    r.rows=[...document.querySelectorAll('#psr .ps2-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    const btns=[...document.querySelectorAll('.search-type-btn')].map(x=>x.getBoundingClientRect());
    r.btnMinW=Math.round(Math.min(...btns.map(x=>x.width)));r.oneRow=new Set(btns.map(x=>Math.round(x.top))).size===1;
    r.labelsFit=[...document.querySelectorAll('.search-type-btn small')].every(s=>s.scrollWidth<=s.parentElement.clientWidth+1);
    window.__shot1=true;document.querySelector('#psr .ps2-row').click();
    await new Promise(r=>setTimeout(r,300));
    r.kind=cur.kind;r.profileCall=calls.find(c=>c.startsWith('/referee-profile?'))||'';
    r.bio=[...document.querySelectorAll('.referee-bio > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    r.about=(document.querySelector('.referee-about p')||{}).innerText||'';
    r.chips=[...document.querySelectorAll('.referee-chips span')].map(x=>x.innerText);
    r.stats=(document.querySelector('.referee-stats .empty')||{}).innerText||'';
    r.noZero=!/\b0 cm\b|Boy/.test(document.getElementById('shBody').innerText);
    r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    return r;
  });
  if(process.argv[3])await pg.screenshot({path:process.argv[3]});
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
