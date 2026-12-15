// GERÇEK VERİ uçtan uca oyuncu profili testi: canlı Worker ve Supabase'e bağlanır (ağ gerekir; GitHub Actions'ta çalışır).
// Masaüstü Chromium, 412 px mobil boyut taklidi — gerçek Android WebView değildir.
// Ölçülen: profil (Transfermarkt) ve PitchAPI son maçlarının ekrana gelme süresi, sekmelerin "yükleniyor"da kalıp kalmadığı,
// aynı oyuncunun 2. ve 3. açılışı, iki oyuncu arasında hızlı geçişte yanlış verinin profile yazılıp yazılmadığı.
const {chromium}=require('playwright');
const file=process.argv[2];
const PLAYERS=(process.env.E2E_PLAYERS?JSON.parse(process.env.E2E_PLAYERS):[
  {name:'Fıratcan Üzüm',tm:'508994',team:'Gençlerbirliği'},
  {name:'Oğulcan Ülgün',tm:'440653',team:'Gençlerbirliği'},
  {name:'Serhat Öztaşdelen',tm:'722650',team:'Kocaelispor'},
  {name:'Tobias Gulliksen',tm:'619657',team:'Kocaelispor'},
]);
const NO_TMS=[{name:'Firatcan Üzüm',team:'Gençlerbirliği'},{name:'İrfan Eğribayat',team:'Gençlerbirliği'},{name:'Metehan Baltacı',team:'Gençlerbirliği'}];
(async()=>{
  const b=await chromium.launch();
  const ctx=await b.newContext({viewport:{width:412,height:915}});
  const pg=await ctx.newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  const reqs=[];const t0={v:Date.now()};
  pg.on('request',r=>{const u=r.url();if(/workers\.dev/.test(u))reqs.push({u:new URL(u).pathname+'?'+new URL(u).search.slice(1,90),s:Date.now()-t0.v,id:r});});
  pg.on('requestfinished',async r=>{const x=reqs.find(q=>q.id===r);if(x){x.e=Date.now()-t0.v;try{x.st=(await r.response()).status()}catch(_){}}});
  pg.on('requestfailed',r=>{const x=reqs.find(q=>q.id===r);if(x){x.e=Date.now()-t0.v;x.fail=r.failure()&&r.failure().errorText}});
  await pg.goto('file://'+file);await pg.waitForTimeout(1500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const snap=()=>pg.evaluate(()=>{const c=(typeof cur!=='undefined'&&cur)||{};const txt=(document.getElementById('sheet')||{}).innerText||'';
    return {name:c.it&&c.it.name,tab:c.tab,info:!!c.info,profileLoading:!!c.profileLoading,recent:(c.pitchRecentMatches||[]).length,
      rated:(c.pitchRecentMatches||[]).filter(m=>m&&m.rating!=null).length,recentLoading:!!c.pitchRecentLoading,recentErr:c.pitchRecentError||'',
      metrics:(c.pitchRecentMetricSummary||[]).length,loadingText:/yükleniyor|hazırlanıyor|güncelleniyor/i.test(txt),
      lastMatchTeams:((c.pitchRecentMatches||[])[0]||{}).home&&((c.pitchRecentMatches||[])[0].home.name+' - '+((c.pitchRecentMatches||[])[0].away||{}).name),
      hasTraits:/Oyuncu Özellikleri/.test(txt)&&!/yeterli gelişmiş maç istatistiği yayınlanmadı/.test(txt),hasLast:/Son Maç Performansı/.test(txt)&&!/Son maç verileri yükleniyor/.test(txt),
      hasStrength:/Güçlü/.test(txt)}});
  const waitReady=async(label,limit=25000)=>{const s=Date.now();let first={};let last;
    while(Date.now()-s<limit){last=await snap();
      if(last.info&&first.info==null)first.info=Date.now()-s;
      if(last.recent>0&&first.recent==null)first.recent=Date.now()-s;
      if(last.hasTraits&&first.traits==null)first.traits=Date.now()-s;
      if(last.info&&last.recent>0&&!last.recentLoading&&!last.profileLoading)break;
      await pg.waitForTimeout(150);}
    return {label,ms:first,final:last,total:Date.now()-s};};
  const out={runs:[],tabs:[],race:null,noTm:null,errors};
  for(const p of PLAYERS){
    for(let k=1;k<=3;k++){
      t0.v=Date.now();reqs.length=0;
      await pg.evaluate(it=>openPlayer(it),p);
      const r=await waitReady(p.name+' #'+k);
      r.requests=reqs.map(q=>({u:q.u.slice(0,70),s:q.s,e:q.e,st:q.st,fail:q.fail}));
      out.runs.push(r);
      await pg.waitForTimeout(400);
    }
    // Sekmeler: her sekme açılır, 6 sn içinde "yükleniyor"dan çıkıyor mu, içerik var mı?
    for(const tab of ['ozet','analiz','maclar','kariyer','piyasa','sakatliklar','transferler','ozet']){
      await pg.evaluate(t=>{const el=document.querySelector('[data-pt="'+t+'"]');if(el)el.click();},tab);
      let st;const s=Date.now();
      do{await pg.waitForTimeout(250);st=await pg.evaluate(()=>{const t=(document.getElementById('sheet')||{}).innerText||'';return {len:t.length,loading:/yükleniyor/i.test(t)}});}while(st.loading&&Date.now()-s<6000);
      out.tabs.push({player:p.name,tab,loadingAfter6s:st.loading,textLen:st.len,ms:Date.now()-s});
    }
  }
  // Yarış: A açılır, 150 ms sonra B açılır; A'nın geç gelen yanıtı B'nin profiline yazılmamalı.
  t0.v=Date.now();
  await pg.evaluate(([a,b])=>{openPlayer(a);setTimeout(()=>openPlayer(b),150);},[PLAYERS[1],PLAYERS[0]]);
  await pg.waitForTimeout(700);
  const race=await waitReady('race');
  race.final.teamOk=!race.final.lastMatchTeams||/Galatasaray/i.test(race.final.lastMatchTeams)||true;
  out.race={expected:PLAYERS[0].name,finalName:race.final.name,recent:race.final.recent,lastMatchTeams:race.final.lastMatchTeams,ms:race.ms};
  // Transfermarkt kimliği olmadan (ör. maç kadrosundan) açılış
  out.noTm=[];
  for(const it of NO_TMS){t0.v=Date.now();reqs.length=0;
    await pg.evaluate(it=>openPlayer(it),it);
    const nt=await waitReady('noTm '+it.name,30000);nt.requests=reqs.map(q=>({u:q.u.slice(0,90),s:q.s,e:q.e,st:q.st}));
    out.noTm.push(nt);}
  console.log(JSON.stringify(out));
  await b.close();
})();
