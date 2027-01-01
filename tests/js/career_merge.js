// Kariyer kuralı: PitchAPI güncel sezon verisi aynı Transfermarkt satırının alanlarını günceller; toplama yok, ayrı kart yok,
// geçmiş sezon değişmez, eksik alan Transfermarkt değerini ezmez. Saf birleştirme fonksiyonu + Kariyer sekmesi HTML'i (masaüstü Chromium).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext()).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);
  const out=await pg.evaluate(()=>{
    const comp=(id,name,m,g,a,s,y,r,min)=>({id,name,m,g,a,s,y,r,min});
    const row=(Sezon,Takım,comps)=>{const t={'Sezon':Sezon,'Takım':Takım,comps};
      const f=[['Maç','m'],['Gol','g'],['Asist','a'],['İlk 11','s'],['Toplam Dakika','min'],['Sarı Kart','y'],['Kırmızı Kart','r']];
      for(const [k,c] of f){const known=comps.filter(x=>x[c]!=null);t[k]=c==='m'||c==='g'?comps.reduce((a,x)=>a+(x[c]||0),0):known.length?known.reduce((a,x)=>a+x[c],0):null}
      return t};
    const tm=[
      row('2026/27','Galatasaray',[comp('TR1','Süper Lig',12,8,2,11,1,0,980),comp('CL','UEFA Champions League',6,3,1,6,0,0,520),comp('TRP','Türkiye Kupası',1,1,0,1,0,0,90)]),
      row('2025/26','Galatasaray',[comp('TR1','Süper Lig',30,26,5,29,4,0,2500)]),
      row('2026/27','Galatasaray U19',[comp('T191','U19 Süper Lig',3,2,0,3,0,0,270)])
    ];
    const P=(o)=>({season:2026,team:'Galatasaray',computedAt:'2026-12-16T10:00:00Z',...o});
    const res={};
    // 1) TM 12 maç, PitchAPI 13 → 13 (25 değil); kupa/UEFA dokunulmaz → satır toplamı 13+6+1=20
    let m=mergeCareerCurrentSeason(tm,[P({league:'tur.1',tmCompId:'TR1',apps:13,starts:12,minutes:1070,goals:9,assists:2,yellow:2,red:0,cardMatches:13})],2026);
    const c1=m.seasons.find(r=>r['Sezon']==='2026/27'&&r['Takım']==='Galatasaray');
    res.case1={rows:m.seasons.length,matches:c1['Maç'],goals:c1['Gol'],minutes:c1['Toplam Dakika'],yellow:c1['Sarı Kart'],status:m.report[0].status,
      past:m.seasons.find(r=>r['Sezon']==='2025/26')['Maç'],youth:m.seasons.find(r=>/U19/.test(r['Takım']))['Maç'],inputUntouched:tm[0]['Maç']};
    // 2) Kart verisi eksik (kayıtlı 10/13 maç) → kartlar Transfermarkt'ta kalır
    m=mergeCareerCurrentSeason(tm,[P({league:'tur.1',tmCompId:'TR1',apps:13,starts:12,minutes:1070,goals:9,assists:2,yellow:0,red:0,cardMatches:10})],2026);
    const c2=m.seasons[0];res.case2={yellow:c2['Sarı Kart'],matches:c2['Maç'],cardSrc:c2.careerSync[0].fields['Sarı kart']};
    // 3) PitchAPI deposu eksik (10 < 12) → hiçbir alan değişmez
    m=mergeCareerCurrentSeason(tm,[P({league:'tur.1',tmCompId:'TR1',apps:10,goals:5,assists:1,starts:10,minutes:800,yellow:1,red:0,cardMatches:10})],2026);
    res.case3={matches:m.seasons[0]['Maç'],goals:m.seasons[0]['Gol'],status:m.report[0].status};
    // 4) Asist alanı PitchAPI'de yok (null) → Transfermarkt asisti korunur
    m=mergeCareerCurrentSeason(tm,[P({league:'tur.1',tmCompId:'TR1',apps:12,goals:8,assists:null,starts:11,minutes:990,yellow:1,red:0,cardMatches:12})],2026);
    res.case4={assists:m.seasons[0]['Asist'],minutes:m.seasons[0]['Toplam Dakika'],status:m.report[0].status};
    // 5) UEFA organizasyonu ayrı güncellenir (CL 6 → 7), lig dokunulmaz
    m=mergeCareerCurrentSeason(tm,[P({league:'uefa.champions',tmCompId:'CL',apps:7,goals:4,assists:1,starts:7,minutes:610,yellow:0,red:0,cardMatches:7})],2026);
    res.case5={matches:m.seasons[0]['Maç'],goals:m.seasons[0]['Gol'],tr1:m.seasons[0].comps.find(c=>c.id==='TR1').m};
    // 6) Sezon ortası transfer: aynı ligde iki takım, her biri kendi satırını günceller
    const tr=[row('2026/27','Kasimpasa',[comp('TR1','Süper Lig',5,0,0,5,1,0,450)]),row('2026/27','Fenerbahce',[comp('TR1','Süper Lig',4,1,0,3,0,0,300)])];
    m=mergeCareerCurrentSeason(tr,[P({team:'Kasımpaşa',league:'tur.1',tmCompId:'TR1',apps:5,goals:0,assists:1,starts:5,minutes:450,yellow:1,red:0,cardMatches:5}),P({team:'Fenerbahçe',league:'tur.1',tmCompId:'TR1',apps:6,goals:2,assists:0,starts:5,minutes:470,yellow:0,red:0,cardMatches:6})],2026);
    res.case6={kasimpasa:[m.seasons[0]['Maç'],m.seasons[0]['Asist']],fener:[m.seasons[1]['Maç'],m.seasons[1]['Gol']],rows:m.seasons.length,status:m.report.map(x=>x.status)};
    // 7) Takım eşleşmiyor ama organizasyon başka satırda var → çift sayım riski, dokunulmaz
    m=mergeCareerCurrentSeason(tr,[P({team:'Trabzonspor',league:'tur.1',tmCompId:'TR1',apps:9,goals:1,assists:0,starts:9,minutes:800,yellow:0,red:0,cardMatches:9})],2026);
    res.case7={rows:m.seasons.length,status:m.report[0].status};
    // 8) Transfermarkt bu sezon için hiç satır tutmuyor → aynı satır biçiminde eklenir (tek satır)
    m=mergeCareerCurrentSeason([row('2025/26','Malmö FF',[comp('SE1','Allsvenskan',28,6,4,25,3,0,2200)])],[P({team:'Malmö FF',league:'swe.1',tmCompId:'SE1',apps:20,goals:5,assists:3,starts:18,minutes:1600,yellow:2,red:0,cardMatches:20})],2026);
    res.case8={rows:m.seasons.length,label:m.seasons[1]&&m.seasons[1]['Sezon'],matches:m.seasons[1]&&m.seasons[1]['Maç'],status:m.report[0].status};
    // 9) Eski önbellek (organizasyon kırılımı yok) → değişiklik yapılmaz
    const old={...tm[0]};delete old.comps;
    m=mergeCareerCurrentSeason([old],[P({league:'tur.1',tmCompId:'TR1',apps:13,goals:9,assists:2,starts:12,minutes:1070,yellow:2,red:0,cardMatches:13})],2026);
    res.case9={matches:m.seasons[0]['Maç'],status:m.report[0].status};
    // 10) Geçmiş sezon satırı PitchAPI'den gelse bile değiştirilmez
    m=mergeCareerCurrentSeason(tm,[P({season:2024,league:'tur.1',tmCompId:'TR1',apps:40,goals:40,assists:0,starts:40,minutes:3600,yellow:0,red:0,cardMatches:40})],2026);
    res.case10={status:m.report[0].status,same:m.seasons.every((r,i)=>r===tm[i])};
    // 10b) Aktarım 2025/26 sürerken donduruldu: o sezonun son maçları yıl değişse de (bugünün tarihiyle) kendi depomuzdan tamamlanır
    m=mergeCareerCurrentSeason([row('2025/26','Testspor',[comp('TR1','Süper Lig',30,9,2,28,3,0,2500)])],[P({season:2025,team:'Testspor',league:'tur.1',tmCompId:'TR1',apps:34,goals:11,assists:2,starts:32,minutes:2850,yellow:3,red:0,cardMatches:34})]);
    res.case10b={matches:m.seasons[0]['Maç'],goals:m.seasons[0]['Gol'],status:m.report[0].status};
    // 11) Aynı veri iki kez gelirse sonuç değişmez (idempotent)
    const once=mergeCareerCurrentSeason(tm,[P({league:'tur.1',tmCompId:'TR1',apps:13,goals:9,assists:2,starts:12,minutes:1070,yellow:2,red:0,cardMatches:13})],2026).seasons;
    const twice=mergeCareerCurrentSeason(tm,[P({league:'tur.1',tmCompId:'TR1',apps:13,goals:9,assists:2,starts:12,minutes:1070,yellow:2,red:0,cardMatches:13})],2026).seasons;
    res.case11=once[0]['Maç']===twice[0]['Maç']&&once[0]['Gol']===twice[0]['Gol'];
    // 12) Kariyer sekmesi HTML'i: ayrı "Güncel sezon" kartı yok, satırda 20 maç ve kaynak notu var
    const j={seasons:tm,national:[],transfers:[],clubDirectory:[],bio:{}};
    cur={kind:'player',it:{name:'Test Oyuncu',tm:'1'},info:j,stats:j,tab:'kariyer',careerMode:'kulup',infoLoaded:true,statsLoaded:true,
      seasonPitch:{loading:false,rows:[P({league:'tur.1',tmCompId:'TR1',apps:13,starts:12,minutes:1070,goals:9,assists:2,yellow:2,red:0,cardMatches:13})],coverage:{}},seasonPitchTm:'1'};
    let err='';showSheet();try{renderPlayer()}catch(e){err=e.message}
    const el=document.getElementById('shBody'),first=el.querySelector('.player-season-row'),T=x=>x.innerText.replace(/\s+/g,' ').trim();
    res.render={separateCard:/Güncel sezon/.test(el.innerText),syncNote:/PitchAPI maç verisiyle güncellendi/.test(el.innerText),rows:el.querySelectorAll('.player-season-row').length,first:first?[...first.querySelectorAll('u')].map(T):[],parts:[...el.querySelectorAll('.px-part')].map(T),total:[...el.querySelectorAll('.ds-nums b')].slice(0,4).map(T),err};
    // Bilinmeyen alan 0 değil çizgidir; bir kısmı bilinen toplam "+" ile yazılır
    const un=[row('2024/25','Sariyer',[comp('TR3','2.Lig',20,3,null,null,null,null,null)]),row('2023/24','Sariyer',[comp('TR3','2.Lig',10,1,2,9,1,0,800)])];
    cur={kind:'player',it:{name:'Bilinmeyen Alan',tm:'2'},info:{seasons:un,bio:{}},stats:null,tab:'kariyer',careerMode:'kulup',infoLoaded:true,statsLoaded:true,seasonPitch:{loading:false,rows:[],coverage:{}},seasonPitchTm:'2',wikiBioLoaded:true};renderPlayer();
    res.unknown={first:[...el.querySelector('.player-season-row').querySelectorAll('u')].map(T),total:[...el.querySelectorAll('.ds-nums b')].slice(0,4).map(T),note:/sayı en az bu kadardır/.test(el.innerText)};
    // 13) Takvim yılı liginde lig satırı "2026", UEFA satırı "2026/27": aynı kulübün iki satırı karışmaz
    const cal=[row('2026/27','Malmö FF',[comp('EL','Europa League',6,1,0,5,0,0,430)]),row('2026','Malmö FF',[comp('SE1','Allsvenskan',18,4,2,15,2,0,1400)])];
    m=mergeCareerCurrentSeason(cal,[P({team:'Malmö FF',league:'swe.1',tmCompId:'SE1',apps:20,goals:5,assists:3,starts:18,minutes:1600,yellow:2,red:0,cardMatches:20}),P({team:'Malmö FF',league:'uefa.europa',tmCompId:'EL',apps:7,goals:1,assists:1,starts:6,minutes:520,yellow:0,red:0,cardMatches:7})],2026);
    res.case13={rows:m.seasons.length,uefa:m.seasons[0]['Maç'],league:m.seasons[1]['Maç'],status:m.report.map(x=>x.status)};
    // 14) Lig sezonunun parçaları (MLS + play-off) aktarılmış kayıtta iki, kendi depomuzda tek satırdır: toplam depodaki sayıdır, iki kez sayılmaz
    const parts=[row('2026','Inter Miami CF',[{...comp('MLS1','MLS',28,20,10,27,3,0,2400),lg:'usa.1'},{...comp('POUS','MLS Cup',5,3,2,5,0,0,450),lg:'usa.1'}])];
    m=mergeCareerCurrentSeason(parts,[P({team:'Inter Miami CF',league:'usa.1',tmCompId:'MLS1',apps:34,goals:24,assists:12,starts:33,minutes:2940,yellow:3,red:0,cardMatches:34})],2026);
    res.case14={rows:m.seasons.length,matches:m.seasons[0]['Maç'],goals:m.seasons[0]['Gol'],minutes:m.seasons[0]['Toplam Dakika'],status:m.report[0].status};
    // 15) Arjantin: Apertura ve Clausura parçaları (ana kimlik satırda yok)
    const arg=[row('2026','River Plate',[{...comp('ARG1','Torneo Apertura',18,4,1,17,2,0,1500),lg:'arg.1'},{...comp('ARGC','Torneo Clausura',17,5,2,17,1,0,1490),lg:'arg.1'}])];
    m=mergeCareerCurrentSeason(arg,[P({team:'River Plate',league:'arg.1',tmCompId:'AR1N',apps:36,goals:9,assists:3,starts:35,minutes:3080,yellow:3,red:0,cardMatches:36})],2026);
    res.case15={rows:m.seasons.length,matches:m.seasons[0]['Maç'],goals:m.seasons[0]['Gol'],status:m.report[0].status};
    // 16) J1 2026 listesi iki ayrı yarışmayı birlikte tutar: tek satıra yazılmaz
    const jp=[row('2026','Vissel Kobe',[comp('JAP1','J1 100 Year Vision League',18,3,1,18,1,0,1600)])];
    m=mergeCareerCurrentSeason(jp,[P({team:'Vissel Kobe',league:'jpn.1',tmCompId:'JAP1',apps:35,goals:7,assists:2,starts:35,minutes:3100,yellow:2,red:0,cardMatches:35})],2026);
    res.case16={matches:m.seasons[0]['Maç'],status:m.report[0].status};
    res.seasonText={swe:leagueSeasonText('swe.1',2026,'short'),nor:leagueSeasonText('nor.1',2026),tur:leagueSeasonText('tur.1',2026,'short'),eng:leagueSeasonText('eng.1',2026)};
    return res;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
