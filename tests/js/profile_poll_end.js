// Madde 13: hazır profili olmayan kimlikte yoklama 5 denemeden sonra biter, "hazırlanıyor" notu sonsuza dek kalmaz. Ağ yok (simülasyon).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(async()=>{
    let calls=0;window.fetchPlayerProfileFromWorker=async()=>{calls++;return {profileReady:false,snapshotPending:true,tmId:'999999',bio:{},seasons:[]}};
    const realST=window.setTimeout;window.setTimeout=(fn,ms,...a)=>realST(fn,Math.min(ms,5),...a);
    showSheet();cur={kind:'player',it:{name:'Test Oyuncu',tm:'999999'},tab:'ozet',f:'toplam',profilePending:true,profilePollAttempts:0,info:{bio:{}},stats:{}};
    try{renderPlayer()}catch(_){}
    schedulePlayerProfilePoll(cur);
    await new Promise(r=>realST(r,600));
    window.setTimeout=realST;
    return {calls,pending:cur.profilePending,exhausted:!!cur.profilePollExhausted,note:((document.querySelector('#shBody .player-profile-load-note')||{}).textContent||'').slice(0,60)};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
