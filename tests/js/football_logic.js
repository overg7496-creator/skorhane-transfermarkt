// Futbol mantığı regresyon testi: gerçek index.html içindeki fonksiyonlar tarayıcıda çalıştırılır.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage();
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'})});
await pg.goto('file://'+file);await pg.waitForTimeout(500);
const res=await pg.evaluate(()=>{
  const out={};
  const team=(id,name)=>({id,name});
  const lu=(t,names)=>({team:t,startXI:names.map((n,i)=>({player:{id:t.id+'p'+i,name:n,number:i+1,pos:i?'CM':'G'}})),substitutes:[]});
  const H=team('10','Galatasaray'),A=team('20','Fenerbahçe');
  const base=(goals,events,lineups)=>({fixture:{id:1,status:{short:'FT'}},teams:{home:H,away:A},goals,events,lineups});
  const ev=(min,teamId,type,detail,player,extra)=>Object.assign({time:{elapsed:min,extra:null},team:{id:teamId},type,detail,player:{name:player},assist:{name:''}},extra||{});
  const homeXI=['Uğurcan Çakır','Davinson Sánchez','Fred','Lucas Torreira'],awayXI=['Ederson','Milan Škriniar','Fred Santos','Kerem Aktürkoğlu'];
  const L=[lu(H,homeXI),lu(A,awayXI)];
  // 1) Kendi kalesine gol: Škriniar (deplasman) kendi kalesine → ev sahibi 1-0. Sağlayıcı "team" = oyuncunun takımı.
  let m=base({home:1,away:0},[ev(30,'20','Goal','Own Goal','Milan Škriniar')],L);
  out.og_actor_header=[...[matchGoalScoreTimeline(m)].map(t=>t&&t.home+'-'+t.away)];
  out.og_actor_homeScorers=matchGoalScorerSide(m,'home').map(x=>x.name+(x.ownGoal?'(KK)':''));
  out.og_actor_awayScorers=matchGoalScorerSide(m,'away').map(x=>x.name);
  let e=evMap(m);out.og_actor_badge=JSON.stringify(evFor(e,'away','Milan Škriniar'));out.og_actor_homeBadge=evFor(e,'home','Milan Škriniar');
  // 2) Aynı gol, kadro yok, sağlayıcı "team" = golün yazıldığı takım (ESPN/football-data yorumu)
  m=base({home:1,away:0},[ev(30,'10','Goal','Own Goal','Milan Škriniar')],[]);
  const t2=matchGoalScoreTimeline(m);out.og_credit_nolineup=t2&&t2.home+'-'+t2.away;
  out.og_credit_homeScorers=matchGoalScorerSide(m,'home').map(x=>x.name+(x.ownGoal?'(KK)':''));
  // 3) Aynı gol, kadro yok, team = oyuncunun takımı
  m=base({home:1,away:0},[ev(30,'20','Goal','Own Goal','Milan Škriniar')],[]);
  const t3=matchGoalScoreTimeline(m);out.og_actor_nolineup=t3&&t3.home+'-'+t3.away;
  // 4) Bayrakla gelen kendi kalesine gol (detail boş): gol istatistiğine yazılmamalı
  m=base({home:1,away:0},[ev(30,'20','Goal','',"Milan Škriniar",{is_own_goal:true})],L);
  e=evMap(m);out.flag_og_badge=JSON.stringify(evFor(e,'away','Milan Škriniar'));
  // 5) Kaçan penaltı tür alanında: gol sayılmamalı
  m=base({home:0,away:0},[ev(50,'10','Penalty missed','','Fred')],L);
  e=evMap(m);out.missed_pen=JSON.stringify(evFor(e,'home','Fred'));
  // 6) Aynı soyad: ev sahibi "Fred" gol atar; deplasman "Fred Santos" işaret almamalı
  m=base({home:1,away:0},[ev(10,'10','Goal','Normal Goal','Fred')],L);
  e=evMap(m);out.same_name_home=JSON.stringify(evFor(e,'home','Fred'));out.same_name_away=evFor(e,'away','Fred Santos');
  // 7) Penaltı golü + normal gol + ikinci sarı + değişiklik
  m=base({home:2,away:1},[ev(10,'10','Goal','Penalty','Fred'),ev(20,'20','Goal','Normal Goal','Kerem Aktürkoğlu'),ev(70,'10','Goal','Normal Goal','Fred'),ev(80,'20','Card','Second Yellow card','Ederson'),ev(60,'10','subst','Substitution','Lucas Torreira',{assist:{name:'Gabriel Sara'}})],L);
  e=evMap(m);out.multi=JSON.stringify({fred:evFor(e,'home','Fred'),kerem:evFor(e,'away','Kerem Aktürkoğlu'),ederson:evFor(e,'away','Ederson'),torreira:evFor(e,'home','Lucas Torreira')});
  const t7=matchGoalScoreTimeline(m);out.multi_header=t7&&t7.home+'-'+t7.away;
  // 8) Uyumsuz veri: olaylar 1-1 diyor, sağlayıcı 2-0 → olaylardan skor üretilmemeli
  m=base({home:2,away:0},[ev(10,'10','Goal','Normal Goal','Fred'),ev(20,'20','Goal','Normal Goal','Kerem Aktürkoğlu')],L);
  out.mismatch=matchGoalScoreTimeline(m);
  return out;});
console.log(JSON.stringify(res));await b.close()})();
