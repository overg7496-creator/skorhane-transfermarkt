// 21 Ara canlı kontrol bulguları: puansız maç 0 sayılmaz, kaynak metinleri Türkçe, bedelsizde bedel uyarısı yok, veri gelmeden "kayıt yok" denmez.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={},wait=ms=>new Promise(x=>setTimeout(x,ms)),el=document.getElementById('shBody'),T=x=>x.innerText.replace(/\s+/g,' ').trim(),q=s=>[...el.querySelectorAll(s)].filter(x=>!x.closest('.sk-tab-ghost'));
    let release;window.api=p=>p.startsWith('/player-wiki-bio?')?new Promise(x=>{release=()=>x({matched:false})}):Promise.resolve({});
    const y=currentTeamSeason(),recent=l=>l.map((v,i)=>({date:y+'-10-'+String(20-i).padStart(2,'0'),league:'Süper Lig',leagueCode:'tur.1',home:{name:'Sariyer'},away:{name:'Rakip '+i},isHome:true,scoreHome:1,scoreAway:0,minutes:90,goals:0,...v}));
    const view=(matches,transfers,bio,more)=>({kind:'player',it:{name:'Efe Terzi',team:'Sariyer'},tab:'maclar',pitchRecentMatches:recent(matches),pitchRecentEnrichmentAttempted:true,infoLoaded:true,playerAchievements:[],playerAchievementsLoaded:true,injuryArchiveLoaded:true,info:{player:{name:'Efe Terzi'},bio:Object.assign({'Uyruk':'Morocco, Spain','Boy':'180','Yaş':'20','Mevki':'Midfielder'},bio),transfers},stats:null,...more});
    const L=[{from:'Unknown',to:'Sariyer U19',date:'2026-01-16',fee:'-',kind:'Bedelsiz'},{from:'Alanya 1221 FSK',to:'Sariyer',date:'2026-10-26',fee:'-',kind:'Kiralıktan dönüş'},{from:'Sariyer',to:'Without Club',date:'2026-09-03',fee:'-',kind:'Transfer'},{from:'A',to:'B',date:'2025-09-03',fee:'€600.000',kind:'Bonservis'}];
    const nums=()=>q('.player-match-summary .ds-nums>div').map(T);
    cur=view([{rating:null},{rating:0},{rating:''},{}],L);showSheet();renderPlayer();await wait(60);r.avgNone=nums();r.head=T(q('.px-sub')[0]);
    cur=view([{rating:7},{rating:null},{rating:6}],L);renderPlayer();r.avg=nums();
    cur.tab='ozet';renderPlayer();r.facts=q('.px-facts>div,.player-facts .px-line').map(T);
    cur.tab='transferler';renderPlayer();r.rows=q('.transfer-history-row').map(T);r.sum=q('.ds-card')[0].innerText.replace(/\s+/g,' ').slice(0,90);
    r.heights=['180','180 cm','1,80 m','1.80','','—'].map(playerHeightTR);
    // Profil sürerken, sonra Wikipedia sürerken yükleme iskeleti; en son dürüst boş sonuç.
    const state=()=>q('.ds-empty').map(T)[0]||(q('.ds-skm').length?'yükleniyor':'');
    for(const tab of ['transferler','kariyer']){
      const s=r[tab]=[];cur=view([],[],{'Doğum Tarihi':''},{tab,info:null,infoLoaded:false,profileLoading:true});renderPlayer();s.push(state());
      cur=view([],[],{'Doğum Tarihi':'27 Ocak 2006'},{tab});renderPlayer();for(let i=0;i<40&&!cur.wikiBioLoading;i++)await wait(25);s.push(state());release();for(let i=0;i<40&&!cur.wikiBioLoaded;i++)await wait(25);await wait(40);s.push(state());
    }
    r.overflow=document.documentElement.scrollWidth>360;return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
