// Sorun 1 regresyon testi: GERÇEK sağlayıcı verisiyle (ESPN + PitchAPI, 14 ve 12 Aralık 2026 maçları) maç olayları.
// Kullanım: node tests/js/match_events_8.js <index.html yolu>  → JSON çıktı
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage();
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'})});
await pg.goto('file://'+file);await pg.waitForTimeout(400);
const res=await pg.evaluate(()=>{
  const out={};
  const goalsOf=html=>{const d=document.createElement('div');d.innerHTML=html;return [...d.querySelectorAll('.match-event-row.goal')].map(r=>(r.querySelector('.match-event-minute')||{}).textContent+' '+(r.classList.contains('home')?'EV':'DEP')+' '+((r.querySelector('.match-goal-score')||{}).textContent||'-'))};
  const cardsOf=html=>{const d=document.createElement('div');d.innerHTML=html;return [...d.querySelectorAll('.match-event-row.card')].map(r=>(r.querySelector('.match-event-minute')||{}).textContent+' '+((r.querySelector('.sh-event-card')||{}).className||'').replace('sh-event-card ','')+' '+((r.querySelector('small')||{}).textContent||''))};
  // --- Gaziantep FK 1-3 Beşiktaş (ESPN e:tur.1:401888228 / PitchAPI m_4EXqjt), gerçek olaylar ---
  const H={id:'20070',name:'Gaziantep FK'},A={id:'1895',name:'Besiktas'};
  const espn=[
    {time:{elapsed:26,extra:null},team:{id:'20070'},type:'Card',detail:'Yellow Card',player:{name:'Myenty Abena'}},
    {time:{elapsed:74,extra:null},team:{id:'1895'},type:'Goal',detail:'Normal Goal',player:{name:'Oh Hyeon-Gyu'},assist:{name:''}},
    {time:{elapsed:78,extra:null},team:{id:'1895'},type:'Goal',detail:'Normal Goal',player:{name:'Oh Hyeon-Gyu'},assist:{name:''}},
    {time:{elapsed:87,extra:null},team:{id:'20070'},type:'Goal',detail:'Normal Goal',player:{name:'Sontje Hansen'},assist:{name:''}},
    {time:{elapsed:89,extra:null},team:{id:'1895'},type:'Card',detail:'Yellow Card',player:{name:'Orkun Kökçü'}},
    {time:{elapsed:90,extra:3},team:{id:'1895'},type:'Goal',detail:'Normal Goal',player:{name:'Dusan Vlahovic'},assist:{name:''}},
    {time:{elapsed:90,extra:4},team:{id:'20070'},type:'Card',detail:'Yellow Card',player:{name:'Sontje Hansen'}}];
  // PitchAPI /events çıktısı (Worker normalleştirmesi sonrası, takımlar ESPN kimliğine eşlenmiş; skor = sağlayıcının golden ÖNCEKİ skoru)
  const pg=(min,extra,teamId,type,detail,player,h,a)=>({eventId:'',eventSourceType:type==='Goal'?'goal':'yellowcard',type,detail,is_own_goal:false,team:{id:teamId,name:teamId==='20070'?H.name:A.name},player:{id:'',name:player},time:{elapsed:min,extra},score:{home:h,away:a}});
  const pitch=[pg(26,0,'20070','Card','Yellow Card','Myenty Abena',null,null),pg(74,0,'1895','Goal','goal','Oh Hyeon-Gyu',0,0),pg(78,0,'1895','Goal','goal','Oh Hyeon-Gyu',0,1),pg(87,0,'20070','Goal','goal','Sontje Hansen',0,2),pg(89,0,'1895','Card','Yellow Card','Orkun Kökçü',null,null),pg(90,3,'1895','Goal','goal','Dušan Vlahović',1,2),pg(90,4,'20070','Card','Yellow Card','Sontje Hansen',null,null)];
  const M=(events,goals,status)=>({fixture:{id:'e:tur.1:401888228',status:{short:status||'FT'},date:'2026-12-14T17:00Z'},league:{code:'tur.1'},teams:{home:H,away:A},goals,events,lineups:[]});
  out.gaz_espn_only=goalsOf(evHTML(M(mergeMatchEventHistory([],espn),{home:1,away:3}),{}));
  const merged=mergeMatchEventHistory(espn,pitch);
  out.gaz_after_pitch_merge=goalsOf(evHTML(M(merged,{home:1,away:3}),{}));
  out.gaz_after_pitch_merge_count=merged.filter(e=>matchEventCanonicalType(e)==='goal').length;
  // Canlı: 87. dakikadaki gol olaylara düştü ama skor henüz 0-2 (sağlayıcı skoru geriden geliyor)
  out.gaz_live_lag=goalsOf(evHTML(M(mergeMatchEventHistory(espn.slice(0,4),pitch.slice(0,4)),{home:0,away:2},'2H'),{}));
  // Aynı API yanıtı 50 kez gelir (ESPN + PitchAPI dönüşümlü)
  let rep=mergeMatchEventHistory([],espn);for(let i=0;i<50;i++)rep=mergeMatchEventHistory(rep,i%2?espn:pitch);
  out.repeat50_goals=rep.filter(e=>matchEventCanonicalType(e)==='goal').length;out.repeat50_total=rep.length;
  // Aynı gol farklı uçtan farklı skorla gelir (canlı uç golden sonraki skoru verirse)
  const pitchPost=pitch.map(e=>e.type==='Goal'?{...e,score:{home:e.score.home+(e.team.id==='20070'?1:0),away:e.score.away+(e.team.id==='1895'?1:0)}}:e);
  out.diff_score_dup=mergeMatchEventHistory(mergeMatchEventHistory(espn,pitch),pitchPost).filter(e=>matchEventCanonicalType(e)==='goal').length;
  // Canlı akıştaki HAM PitchAPI olayı: detay = kart nedeni
  if(typeof applyPitchLiveStreamSnapshot==='function'){
    const view={kind:'match',data:M(mergeMatchEventHistory([],espn),{home:1,away:3},'2H')};
    window.cur=view;try{cur=view}catch(_){}
    view.data.pitchTeamMap={t_13kqMs:'home',t_0QAIlC:'away'};
    const rawLive={status:'second_half',minute:80,score_home:0,score_away:2,events:[{event_type:'yellowcard',detail:'Excessive celebration',team:{id:'t_13kqMs',name:'Gaziantep FK'},player:{name:'Myenty Abena'},minute:26,minute_added:0}]};
    try{applyPitchLiveStreamSnapshot(view,rawLive)}catch(e){out.stream_error=String(e)}
    out.stream_cards=cardsOf(evHTML(view.data,{}));
  }
  // Aynı oyuncunun ardışık dakikalarda iki golü, iki kaynaktan
  const two=[{time:{elapsed:60},team:{id:'1895'},type:'Goal',detail:'Normal Goal',player:{name:'Oh Hyeon-Gyu'}},{time:{elapsed:61},team:{id:'1895'},type:'Goal',detail:'Normal Goal',player:{name:'Oh Hyeon-Gyu'}}];
  const twoP=two.map(e=>({...e,eventSourceType:'goal',team:{id:'1895',name:A.name}}));
  out.same_player_two_goals=mergeMatchEventHistory(two,twoP).filter(e=>matchEventCanonicalType(e)==='goal').length;
  // Olaylar farklı sırada gelir
  out.shuffled=goalsOf(evHTML(M(mergeMatchEventHistory([],espn.slice().reverse()),{home:1,away:3}),{}));
  // --- Ipswich 0-3 Newcastle (ESPN e:eng.1:401878744 / PitchAPI m_3jkanD): 9' O'Shea (Ipswich) kendi kalesine ---
  const IH={id:'373',name:'Ipswich Town'},IA={id:'361',name:'Newcastle United'};
  const ie=[{time:{elapsed:1},team:{id:'361'},type:'Goal',detail:'Normal Goal',player:{name:'Matias Fernandez-Pardo'}},{time:{elapsed:7},team:{id:'361'},type:'Goal',detail:'Normal Goal',player:{name:'Matias Fernandez-Pardo'}},{time:{elapsed:9},team:{id:'361'},type:'Goal',detail:'Own Goal',player:{name:"Dara O'Shea"}}];
  const IM=(events,goals,lineups)=>({fixture:{id:'e:eng.1:401878744',status:{short:'2H'}},league:{code:'eng.1'},teams:{home:IH,away:IA},goals,events,lineups:lineups||[]});
  out.og_final=goalsOf(evHTML(IM(ie,{home:0,away:3}),{}));
  out.og_live_lag=goalsOf(evHTML(IM(ie,{home:0,away:2}),{}));
  const lu=[{team:IH,startXI:[{player:{name:"Dara O'Shea"}}],substitutes:[]},{team:IA,startXI:[{player:{name:'Matias Fernandez-Pardo'}}],substitutes:[]}];
  out.og_live_lag_lineup=goalsOf(evHTML(IM(ie,{home:0,away:2},lu),{}));
  out.og_merge_pitch=mergeMatchEventHistory(ie,[{eventSourceType:'goal',type:'Goal',detail:'Own Goal',is_own_goal:true,team:{id:'361',name:'Newcastle United'},player:{name:"Dara O'Shea"},time:{elapsed:9,extra:0},score:{home:0,away:2}}]).filter(e=>matchEventCanonicalType(e)==='goal').length;
  // Kartlar ve dakika sırası: 45+2 ilk yarı golü 46'dan önce
  const order=mergeMatchEventHistory([],[{time:{elapsed:46},team:{id:'1'},type:'Card',detail:'Yellow Card',player:{name:'B'}},{time:{elapsed:45,extra:2},team:{id:'1'},type:'Goal',detail:'Normal Goal',player:{name:'A'}}]);
  out.order_45_2=order.map(e=>(e.time.elapsed)+(e.time.extra?'+'+e.time.extra:'')).join(',');
  out.card_kinds=['Yellow Card','Second Yellow','Red Card'].map(d=>{const h=evIcon({type:'Card',detail:d});return /yellow"/.test(h)?'sarı':/red"/.test(h)?'kırmızı':'gri'});
  out.tr_unknown=typeof trEventText==='function'?[trEventText('Excessive celebration'),trEventText('Foul'),trEventText('Some unknown english phrase')]:null;
  if(typeof fmtMatchMinute==='function'){
    out.minutes=[fmtMatchMinute(93,'2H'),fmtMatchMinute(94,'2H'),fmtMatchMinute(47,'1H'),fmtMatchMinute(48,'1H'),fmtMatchMinute(107,'ET',105),fmtMatchMinute(122,'ET'),fmtMatchMinute(60,'2H'),fmtMatchMinute(46,'2H')];
    setLiveMinute('mx',"93",'2H',90);out.live_minute=minOf('mx',null);
    const cell=statusCell({fixture:{id:'mx',status:{short:'2H',elapsed:'93',base:90,extra:3},date:new Date().toISOString()}});out.status_cell=cell.replace(/<[^>]+>/g,'');
    const ev=[{time:{elapsed:93,extra:0},team:{id:'1895'},type:'Card',detail:'Yellow Card',player:{name:'Z'}}];
    const d=document.createElement('div');d.innerHTML=evHTML({fixture:{id:9,status:{short:'FT'}},teams:{home:H,away:A},goals:{home:0,away:0},events:ev,lineups:[]},{});out.event_93_label=(d.querySelector('.match-event-minute')||{}).textContent;
  }
  return out;
});
console.log(JSON.stringify(res,null,0));await b.close();})();
