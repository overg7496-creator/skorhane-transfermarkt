// Sorun 1/2/6 Worker testi: gerçek koddan fonksiyonlar çıkarılıp gerçek sağlayıcı verisi biçimiyle çalıştırılır.
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=name=>{const re=new RegExp('(?:^|\\n)(?:async )?function '+name+'\\s*\\(');const m=re.exec(src);if(!m)throw new Error('yok: '+name);const i=m.index+(src[m.index]==='\n'?1:0);let d=0,k=src.indexOf('{',src.indexOf(')',i));for(;k<src.length;k++){if(src[k]=='{')d++;else if(src[k]=='}'){d--;if(!d)break}}return src.slice(i,k+1)};
const constLine=name=>{const m=new RegExp('\\nconst '+name+'\\b[^\\n]*').exec(src);return m?m[0]:''};
const code=[constLine('SB_LIVE'),'const FINAL_SEEN = new Map(), LIVE_TRACK = new Map();',constLine('FINAL_SET'),constLine('pitchNorm'),grab('pitchEventToApp'),grab('clockParts'),grab('elapsedMinutes'),grab('statusOf'),grab('applyFinalGuard'),grab('normEvent')].join('\n');
const api=new Function(code+';return {pitchEventToApp,statusOf,applyFinalGuard,normEvent};')();
const out={};
const teams=[{id:'t_13kqMs',name:'Gaziantep FK'},{id:'t_0QAIlC',name:'Beşiktaş'}];
// Gerçek PitchAPI olay alanları (m_4EXqjt): skor golden ÖNCEKİ skor
const raw=[{event_type:'goal',team:{id:'t_0QAIlC'},player:{name:'Oh Hyeon-Gyu'},minute:74,score_home:0,score_away:0},
 {event_type:'goal',team:{id:'t_0QAIlC'},player:{name:'Oh Hyeon-Gyu'},minute:78,score_home:0,score_away:1},
 {event_type:'goal',team:{id:'t_13kqMs'},player:{name:'Sontje Hansen'},minute:87,score_home:0,score_away:2},
 {event_type:'goal',team:{id:'t_0QAIlC'},player:{name:'Dušan Vlahović'},minute:90,minute_added:3,score_home:1,score_away:2},
 {event_type:'yellowcard',detail:'Excessive celebration',team:{id:'t_13kqMs'},player:{name:'Sontje Hansen'},minute:90,minute_added:4}];
const ev=raw.map(e=>api.pitchEventToApp(e,teams));
out.goal_scores_after=ev.filter(e=>e.type==='Goal').map(e=>e.time.elapsed+(e.time.extra?'+'+e.time.extra:'')+' '+e.score.home+'-'+e.score.away+' '+e.score_basis+' credit='+(e.credit_team&&e.credit_team.id));
out.card=ev[4].type+'|'+ev[4].detail+'|'+ev[4].reason;
// Kendi kalesine gol (m_3jkanD): team = golün yazıldığı takım (Newcastle)
const og=api.pitchEventToApp({event_type:'goal',is_own_goal:true,team:{id:'t_2eQl9k'},player:{name:"Dara O'Shea"},minute:9,score_home:0,score_away:2},[{id:'t_2C9laO'},{id:'t_2eQl9k'}]);
out.own_goal=og.detail+' '+og.score.home+'-'+og.score.away+' credit='+og.credit_team.id;
const miss=api.pitchEventToApp({event_type:'penalty_missed',team:{id:'t_13kqMs'},player:{name:'X'},minute:30,score_home:0,score_away:0},teams);
out.missed_pen=miss.detail+' credit='+(miss.credit_team?'var':'yok')+' score='+miss.score.home;
// ESPN durumları
const st=(name,state,completed,clock)=>api.statusOf({type:{name,state,completed},displayClock:clock});
out.espn_status={ft:st('STATUS_FULL_TIME','post',true).short,ft_in_state:st('STATUS_FULL_TIME','in',true).short,aet:st('STATUS_FINAL_AET','post',true).short,pen:st('STATUS_FINAL_PEN','post',true).short,susp:st('STATUS_SUSPENDED','post',false).short,live2h:JSON.stringify(st('STATUS_SECOND_HALF','in',false,"90'+3'")),live1h:JSON.stringify(st('STATUS_FIRST_HALF','in',false,"45'+2'"))};
// Biten maç eski önbellekle canlıya dönmez
const fin={fixture:{id:'e:x:1',status:{short:'FT',elapsed:null}},goals:{home:2,away:1}};
api.applyFinalGuard([fin]);
const stale={fixture:{id:'e:x:1',status:{short:'2H',elapsed:'88'},dataStale:true},goals:{home:1,away:1}};
api.applyFinalGuard([stale]);
out.final_guard=stale.fixture.status.short+' '+stale.goals.home+'-'+stale.goals.away+' stale='+!!stale.fixture.dataStale;
const other={fixture:{id:'e:x:2',status:{short:'2H',elapsed:'60'}},goals:{home:0,away:0}};api.applyFinalGuard([other]);out.other_live_untouched=other.fixture.status.short;
// ESPN kendi kalesine gol (401878744): credit_team = team
const eo=api.normEvent({type:{type:'goal---own-goal',text:'Own Goal'},ownGoal:true,scoringPlay:true,team:{id:'361'},clock:{displayValue:"9'"},participants:[{athlete:{displayName:"Dara O'Shea"}}]});
out.espn_og=eo.detail+' credit='+eo.credit_team.id+' team='+eo.team.id;
console.log(JSON.stringify(out));
