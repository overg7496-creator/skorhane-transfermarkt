// Madde 13: hazır profili olmayan kimlikte yoklama 5 denemeden sonra biter; ekranda bitmeyen yükleme iskeleti ya da "hazırlanıyor" notu kalmaz. Ağ yok (simülasyon).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(async()=>{
    let calls=0;window.fetchPlayerProfileFromWorker=async()=>{calls++;return {profileReady:false,snapshotPending:true,tmId:'999999',bio:{},seasons:[]}};
    const realST=window.setTimeout;window.setTimeout=(fn,ms,...a)=>realST(fn,Math.min(ms,5),...a);
    showSheet();cur={kind:'player',it:{name:'Test Oyuncu',tm:'999999'},tab:'ozet',f:'toplam',profilePending:true,profilePollAttempts:0,info:{bio:{}},stats:{},infoLoaded:true,statsLoaded:true,wikiBioLoaded:true,pitchRecentMatches:[],pitchRecentEnrichmentAttempted:true,injuryArchiveLoaded:true,playerAchievements:[],playerAchievementsLoaded:true};
    try{renderPlayer()}catch(_){}
    schedulePlayerProfilePoll(cur);
    await new Promise(r=>realST(r,600));
    window.setTimeout=realST;
    const el=document.getElementById('shBody'),tabs={};for(const t of ['ozet','kariyer','piyasa','basarilar','sakatliklar','transferler']){cur.tab=t;renderPlayer();tabs[t]={wait:el.querySelectorAll('.ds-skm').length,text:[...el.querySelectorAll('.ds-empty')].map(x=>x.innerText.replace(/\s+/g,' ').trim())}}
    return {calls,pending:cur.profilePending,exhausted:!!cur.profilePollExhausted,tabs,technical:/hazırlan|GitHub|Supabase|paket/i.test(el.innerText)};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
