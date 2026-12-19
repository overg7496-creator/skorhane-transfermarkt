// Madde 26-27: Futbol Merkezi girişi, FIFA ve UEFA sıralama ekranları (Türkiye satırı vurgulu, kaynak notu). Ağ yok, 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};
    window.api=async(p)=>{if(p==='/rankings?kind=fifa')return {available:true,asOf:'20 July 2026',rows:[{rank:1,team:'Spain',points:1995.98,change:1},{rank:2,team:'Argentina',points:1970.37,change:-1},{rank:3,team:'France',points:1948.97,change:0}]};
      if(p.startsWith('/national-team?'))return {available:true,name:'Türkiye millî futbol takımı',coach:'Vincenzo Montella',captain:'Hakan Çalhanoğlu',infobox:[{group:'',label:'Most caps',value:'Rüştü Reçber (120)'},{group:'FIFA ranking',label:'Current',value:'25 (20 July 2026)'},{group:'World Cup',label:'Best result',value:'Third place (2002)'}],about:'Türkiye millî takımı.',aboutLang:'tr',url:'https://en.wikipedia.org/wiki/Turkey_national_football_team',_path:p};
      if(p.startsWith('/awards?key=ballon'))return {available:true,winners:[{year:2024,name:'Rodri',team:'Manchester City'},{year:2023,name:'Lionel Messi',team:''},{year:2021,name:'Lionel Messi',team:''}]};
      if(p==='/rankings?kind=uefa')return {available:true,asOf:'17 December 2026',associations:[{rank:1,name:'England',total:109.935},{rank:9,name:'Turkey',total:56.075}],clubs:[{rank:1,name:'Bayern Munich',country:'Germany',total:133.5}]};return {};};
    openHub('home');r.cards=[...document.querySelectorAll('.hub-card b')].map(x=>x.innerText);
    document.querySelector('[data-hub-page="fifa"]').click();await new Promise(r=>setTimeout(r,200));
    r.fifa=[...document.querySelectorAll('.hub-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());r.fifaMeta=document.querySelector('.hub-meta').innerText;
    goPrev();r.backKind=cur.kind+':'+cur.page;
    document.querySelector('[data-hub-page="uefa"]').click();await new Promise(r=>setTimeout(r,200));
    r.uefa=[...document.querySelectorAll('.hub-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());r.me=document.querySelectorAll('.hub-row.me').length;
    document.querySelector('[data-hub-sub="club"]').click();r.club=[...document.querySelectorAll('.hub-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    openHub('home');document.querySelector('[data-hub-page="nt"]').click();r.ntChips=document.querySelectorAll('[data-hub-nt]').length;
    document.querySelector('[data-hub-nt="Türkiye"]').click();await new Promise(r=>setTimeout(r,200));
    r.nt=[...document.querySelectorAll('.referee-bio > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    openHub('home');document.querySelector('[data-hub-page="awards"]').click();document.querySelector('[data-hub-award="ballon"]').click();await new Promise(r=>setTimeout(r,200));
    r.aw=[...document.querySelectorAll('.hub-award-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());r.awNote=document.querySelector('.pnote').innerText;r.awTitle=document.getElementById('shTitle').innerText;
    let opened=null;window.openPlayer=it=>{opened=it.name};document.querySelector('.hub-award-row').click();r.opened=opened;
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
