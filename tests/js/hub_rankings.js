// Madde 26-27: Futbol Merkezi girişi, FIFA ve UEFA sıralama ekranları (Türkiye satırı vurgulu, kaynak notu). Ağ yok, 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.emulateMedia({reducedMotion:'reduce'});/* sekme geçişinin kısa ömürlü içerik kopyası sayıma girmesin */await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};
    window.api=async(p)=>{if(p==='/rankings?kind=fifa')return {available:true,asOf:'20 July 2026',rows:[{rank:1,team:'Spain',points:1995.98,change:1},{rank:2,team:'Argentina',points:1970.37,change:-1},{rank:3,team:'France',points:1948.97,change:0}]};
      if(p.startsWith('/national-team?'))return {available:true,name:'Türkiye millî futbol takımı',coach:'Vincenzo Montella',captain:'Hakan Çalhanoğlu',infobox:[{group:'',label:'Most caps',value:'Rüştü Reçber (120)'},{group:'FIFA ranking',label:'Current',value:'25 (20 July 2026)'},{group:'World Cup',label:'Best result',value:'Third place (2002)'}],about:'Türkiye millî takımı.',aboutLang:'tr',url:'https://en.wikipedia.org/wiki/Turkey_national_football_team',_path:p};
      if(p.startsWith('/awards?key=ballon'))return {available:true,winners:[{year:2024,name:'Rodri',team:'Manchester City'},{year:2023,name:'Lionel Messi',team:''},{year:2021,name:'Lionel Messi',team:''}]};
      if(p==='/records?key=goals')return {available:true,asOf:'31 October 2026',url:'https://en.wikipedia.org/wiki/x',rows:[{rank:1,player:'Cristiano Ronaldo',active:true,total:985,span:'2002–present',extra:''},{rank:3,player:'Pelé',active:false,total:762,span:'1957–1977',extra:''}]};
      if(p==='/records?key=intl')return {available:true,rows:[{rank:1,player:'Cristiano Ronaldo',active:true,total:146,span:'234',extra:'Portugal'}]};
      if(p==='/records?key=apps'){await new Promise(r=>setTimeout(r,250));return {available:false,key:'apps',message:'Wikipedia rekor tablosu okunamadı.'};}
      if(p.startsWith('/media?code='))return {available:true,items:[{id:'AAAAAAAAAAA',title:'Goller',published:'2026-12-18T10:00:00Z',channel:'Süper Lig',thumb:'https://i.ytimg.com/vi/AAAAAAAAAAA/hqdefault.jpg'}],_p:p};
      if(p==='/rankings?kind=uefa')return {available:true,asOf:'17 December 2026',associations:[{rank:1,name:'England',total:109.935},{rank:9,name:'Turkey',total:56.075}],clubs:[{rank:1,name:'Bayern Munich',country:'Germany',total:133.5}]};return {};};
    openHub('home');r.cards=[...document.querySelectorAll('.hub-card b')].map(x=>x.innerText);
    openHub('fifa');await new Promise(r=>setTimeout(r,200));
    r.fifa=[...document.querySelectorAll('.hub-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());r.fifaMeta=document.querySelector('.hub-meta').innerText;
    goPrev();r.backKind=cur.kind+':'+cur.page;
    openHub('uefa');await new Promise(r=>setTimeout(r,200));
    r.uefa=[...document.querySelectorAll('.hub-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());r.me=document.querySelectorAll('.hub-row.me').length;
    document.querySelector('[data-hub-sub="club"]').click();r.club=[...document.querySelectorAll('.hub-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    openHub('home');document.querySelector('[data-hub-page="nt"]').click();r.ntChips=document.querySelectorAll('[data-hub-nt]').length;
    document.querySelector('[data-hub-nt="Türkiye"]').click();await new Promise(r=>setTimeout(r,200));
    r.nt=[...document.querySelectorAll('.referee-bio > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    openHub('home');document.querySelector('[data-hub-page="awards"]').click();document.querySelector('[data-hub-award="ballon"]').click();await new Promise(r=>setTimeout(r,200));
    r.aw=[...document.querySelectorAll('.hub-award-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());r.awNote=document.querySelector('.pnote').innerText;r.awTitle=document.getElementById('shTitle').innerText;
    let opened=null;window.openPlayer=it=>{opened=it.name};document.querySelector('.hub-award-row').click();r.opened=opened;
    openHub('home');document.querySelector('[data-hub-page="records"]').click();await new Promise(r=>setTimeout(r,200));
    r.rec=[...document.querySelectorAll('.hub-rec-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());r.recMeta=document.querySelector('.hub-meta').innerText;
    document.querySelector('[data-hub-rec="intl"]').click();await new Promise(r=>setTimeout(r,200));
    r.intl=[...document.querySelectorAll('.hub-rec-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    // liste kaynakta okunamasa da sekmeler kalır; geç gelen yanıt başka listenin yerine geçmez
    const tabs=()=>document.querySelectorAll('[data-hub-rec]:not(.sk-tab-ghost *)').length,txt=()=>document.querySelector('#shBody').innerText.replace(/\s+/g,' '),wait=async f=>{for(let i=0;i<60&&!f();i++)await new Promise(r=>setTimeout(r,50));return f();};
    document.querySelector('[data-hub-rec="apps"]').click();r.recWait=[tabs(),/Yükleniyor/.test(txt()),/bulunamadı/.test(txt())];await wait(()=>/okunamadı/.test(txt()));r.recNone=[tabs(),/okunamadı/.test(txt()),document.querySelector('[data-hub-rec].on').dataset.hubRec];
    document.querySelector('[data-hub-rec="intl"]').click();r.recAfter=await wait(()=>document.querySelectorAll('.hub-rec-row').length===1);
    document.querySelector('[data-hub-rec="apps"]').click();document.querySelector('[data-hub-rec="intl"]').click();await new Promise(r=>setTimeout(r,450));r.recRace=[document.querySelector('[data-hub-rec].on').dataset.hubRec,document.querySelectorAll('.hub-rec-row').length,/okunamadı/.test(txt())];
    openHub('home');openHub('media');await new Promise(r=>setTimeout(r,200));
    r.pills=document.querySelectorAll('[data-hub-media]').length;r.videos=[...document.querySelectorAll('.hub-video')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    document.querySelector('.hub-video').click();const fr=document.querySelector('#hubVideoModal iframe');r.iframe=fr?fr.getAttribute('src'):'';
    document.querySelector('[data-hub-video-close]').click();r.closed=!document.getElementById('hubVideoModal');
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
