// 21 Ara canlı kontrol bulguları: puansız maç 0 sayılmaz, kaynak metinleri Türkçe, bedelsizde bedel uyarısı yok, veri gelmeden "bulunamadı" denmez.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={},wait=ms=>new Promise(x=>setTimeout(x,ms)),txt=s=>{const e=document.querySelector('#shBody '+s);return e?e.innerText.replace(/\s+/g,' ').trim():null};
    let release;window.api=p=>p.startsWith('/player-wiki-bio?')?new Promise(x=>{release=()=>x({matched:false})}):Promise.resolve({});
    const view=(recent,transfers,bio)=>({kind:'player',it:{name:'Efe Terzi',team:'Sariyer'},tab:'transferler',pitchRecentMatches:recent,info:{player:{name:'Efe Terzi'},bio:Object.assign({'Uyruk':'Morocco, Spain','Boy':'180','Yaş':'20','Mevki':'Midfielder'},bio),transfers},stats:null});
    const T=[{from:'Unknown',to:'Sariyer U19',date:'2026-01-16',fee:'-',kind:'Bedelsiz'},{from:'Alanya 1221 FSK',to:'Sariyer',date:'2026-10-26',fee:'-',kind:'Kiralıktan dönüş'},{from:'Sariyer',to:'Without Club',date:'2026-09-03',fee:'-',kind:'Transfer'},{from:'A',to:'B',date:'2025-09-03',fee:'€600.000',kind:'Bonservis'}];
    cur=view([{rating:null},{rating:0},{rating:''},{}],T);showSheet();renderPlayer();await wait(100);
    r.avgNone=txt('.player-reference-rating');r.meta=txt('.player-reference-meta');
    r.rows=[...document.querySelectorAll('#shBody .transfer-history-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    cur=view([{rating:7},{rating:null},{rating:6}],T);renderPlayer();r.avg=txt('.player-reference-rating');
    r.heights=['180','180 cm','1,80 m','1.80','','—'].map(playerHeightTR);
    // Profil sürerken, sonra Wikipedia sürerken, en son boş sonuç.
    for(const tab of ['transferler','kariyer']){
      const s=r[tab]=[];cur=view([],[],{'Doğum Tarihi':''});cur.tab=tab;cur.info=null;cur.profileLoading=true;renderPlayer();s.push(txt('.empty'));
      cur=view([],[],{'Doğum Tarihi':'27 Ocak 2006'});cur.tab=tab;renderPlayer();await wait(80);s.push(txt('.empty'));release();await wait(150);s.push(txt('.empty'));
    }
    r.overflow=document.documentElement.scrollWidth>360;return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
