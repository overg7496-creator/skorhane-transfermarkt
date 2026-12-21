// Madde 5: gol satırındaki skor. GERÇEK maç verisi (tests/fixtures/match_events_real.json) + kurgulanmış uç durumlar + canlı akış.
// Kullanım: node tests/js/goal_ledger.js <index.html>  → JSON
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const real=JSON.parse(fs.readFileSync(path.join(__dirname,'..','fixtures','match_events_real.json'),'utf8'));
(async()=>{const b=await chromium.launch();const pg=await b.newPage();const errors=[];pg.on('pageerror',e=>errors.push(e.message));
await pg.route(/^https?:\/\//,r=>r.abort());await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(300);
const res=await pg.evaluate(real=>{
  const rowsOf=(m,view)=>{const d=document.createElement('div');d.innerHTML=evHTML(m,view||{});return [...d.querySelectorAll('.match-event-row.goal')].filter(r=>!/k-(missed|disallowed)/.test(r.className)).map(r=>({min:r.querySelector('.match-event-minute').textContent.replace("'",''),side:r.classList.contains('home')?'home':r.classList.contains('away')?'away':'',name:r.querySelector('.match-event-name').textContent,score:(r.querySelector('.match-goal-score')||{}).textContent||'',kind:(r.className.match(/k-([\w-]+)/)||[])[1]}))};
  const out={real:[],dup:0};
  for(const m of real){
    const rows=rowsOf(m);let h=0,a=0,ok=rows.length===m.goals.home+m.goals.away;
    for(const r of rows){r.side==='home'?h++:a++;if(r.score!==h+'–'+a)ok=false}
    // Yeniden açma: aynı olaylar 5 kez daha gelir (önbellek + canlı uç); satırlar değişmemeli.
    let ev=m.events;for(let i=0;i<5;i++)ev=mergeMatchEventHistory(ev,m.events);const again=JSON.stringify(rowsOf({...m,events:ev}))===JSON.stringify(rows);
    // Aynı maç ters anlamlı sağlayıcı skoruyla gelse de satır skoru değişmez (önce ↔ sonra).
    const flip=m.events.map(e=>{if(!e.score_before)return e;const s=matchGoalRawScore(e);return {...e,score_before:{home:s.home+1,away:s.away},score:{home:9,away:9}}});
    out.real.push({id:m.fixture.id,code:m.league.code,t:m.teams.home.name+' '+m.goals.home+'-'+m.goals.away+' '+m.teams.away.name,rows,ok:ok&&h===m.goals.home&&a===m.goals.away,again,sameUnderWrongProviderScore:JSON.stringify(rowsOf({...m,events:flip}).map(r=>[r.min,r.score]))===JSON.stringify(rows.map(r=>[r.min,r.score]))||rows.length>1&&new Set(rows.map(r=>r.min)).size<rows.length});
  }
  const H={id:'1',name:'Ev FK'},A={id:'2',name:'Dep SK'};
  const g=(min,side,name,x={})=>({type:'Goal',detail:'Normal Goal',team:side==='h'?H:A,player:{name},time:{elapsed:min,extra:x.extra||0},...x});
  const M=(events,h,a,st='FT',id='t'+Math.random())=>({fixture:{id,status:{short:st}},league:{code:'x'},teams:{home:H,away:A},goals:{home:h,away:a},events,lineups:[]});
  const S=(m,v)=>rowsOf(m,v).map(r=>r.min+' '+(r.score||'·')+(r.side==='away'?' d':' e'));
  out.syn={
    tekGol:S(M([g(23,'h','A')],1,0)),
    kendiKalesine:S(M([g(9,'a','O Shea',{detail:'Own Goal',is_own_goal:true}),g(50,'h','B')],1,1)),
    penaltiVeKacan:S(M([g(11,'h','P',{detail:'Penalty'}),g(40,'a','K',{detail:'Missed Penalty'}),g(60,'a','L')],1,1)),
    varIptal:S(M([g(10,'h','A'),g(30,'h','B',{detail:'Goal Disallowed - offside'}),g(80,'a','C')],1,1)),
    uzatma:S(M([g(45,'h','A',{extra:2}),g(46,'a','B'),g(90,'h','C',{extra:5}),g(93,'h','D')],3,1)),
    ayniDakika:S(M([g(60,'a','X',{score_before:{home:1,away:0}}),g(60,'h','Y',{score_before:{home:0,away:0}})],1,1)),
    uyusmazlik:S(M([g(10,'h','A')],3,0)),
    ciftKayit:S(M([{type:'Goal',detail:'Normal Goal',team:{id:'1'},player:{name:'Tamble'},time:{elapsed:11,extra:null}},g(11,'h','Tamble Monteiro',{score_before:{home:0,away:0}}),g(30,'a','Z',{score_before:{home:1,away:0}})],1,1)),
    ikiGercekGol:S(M([g(60,'h','Aynı Oyuncu',{score_before:{home:0,away:0}}),g(61,'h','Aynı Oyuncu',{score_before:{home:1,away:0}})],2,0)),
    seriPenalti:S(M([g(20,'h','A'),g(70,'a','B'),g(120,'h','C',{detail:'Penalty Shootout'}),g(120,'a','D',{detail:'Penalty Shootout'})],1,1,'PEN'))};
  // Canlı akış: gol → skor geç gelir → skor gelir → ikinci gol → VAR iptali → aynı yanıt tekrar tekrar.
  const id='live1',v={kind:'match'},seq=[],step=(ev,h,a,st='1H')=>seq.push(S(M(ev,h,a,st,id),v).join(' | ')+' @'+h+'-'+a);
  const e1=g(12,'h','A'),e2=g(30,'a','B'),e3=g(55,'a','C');
  step([],0,0);step([e1],0,0);step([e1],1,0);step([e1,e2],1,0);step([e1,e2],1,1);step([e1,e2],1,1);step([e1],1,1);step([e1,e2,e3],1,2,'2H');step([e1,e2,e3],1,1,'2H');step([e1,e2],1,1,'2H');step([e1,e2,e3],1,2,'FT');
  out.live=seq;
  try{out.log=JSON.parse(localStorage.getItem('sk_goal_log:v1')||'[]').map(x=>x.reason+' '+x.skor+' '+x.olay)}catch(_){out.log=[]}
  // Dönüştürücü tekrar çalışsa da ve TFF 1. Lig'in "golden sonra" skoru gelse de sonuç aynı.
  const tm={fixture:{id:'tff',status:{short:'FT'}},league:{code:'tur.2'},teams:{home:{id:'t_h',name:'Manisa FK'},away:{id:'t_a',name:'Sarıyer'}},goals:{home:2,away:1},pitchTeamMap:{t_h:'home',t_a:'away'},lineups:[]};
  const raw=[{type:'goal',minute:5,team:{id:'t_h'},player:{name:'A'},score_home:1,score_away:0},{type:'goal',minute:20,team:{id:'t_h'},player:{name:'B'},score_home:2,score_away:0},{type:'goal',minute:70,team:{id:'t_a'},player:{name:'C'},score_home:2,score_away:1}];
  const once=raw.map(x=>pitchClientEventToApp(x,tm)),twice=once.map(x=>pitchClientEventToApp(x,tm));
  out.tff=[S({...tm,events:once}),S({...tm,events:twice})];
  return out;
},real);
res.errors=errors;console.log(JSON.stringify(res));await b.close();})();
