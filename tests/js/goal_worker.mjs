// Madde 5 Worker: PitchAPI'nin ham gol skoru iki anlamda da gelse golden sonraki skor doğru çıkar (gerçek maçlar).
import fs from 'fs';import path from 'path';import {fileURLToPath} from 'url';
const src=fs.readFileSync(process.argv[2],'utf8'),here=path.dirname(fileURLToPath(import.meta.url));
const a=src.indexOf('function pitchEventToApp('),b=src.indexOf('function pitchStatsToApp(');
const norm=/\nconst pitchNorm\b[^\n]*/.exec(src);
const api=new Function((norm?norm[0]:'')+'\n'+src.slice(a,b)+';return {pitchEventsToApp};')();
const real=JSON.parse(fs.readFileSync(path.join(here,'..','fixtures','match_events_real.json'),'utf8'));
const out={leagues:{},bad:[],manisa:null,twice:true,partial:null};
for(const m of real){
  const teams=[{id:String(m.teams.home.id),name:m.teams.home.name},{id:String(m.teams.away.id),name:m.teams.away.name}];
  // Fikstürdeki score_before = sağlayıcının ham skoru (eski dönüştürücü +1 eklemeden önceki değer).
  const raw=m.events.filter(e=>e.score_before).map(e=>({event_type:'goal',is_own_goal:e.is_own_goal,is_penalty:e.detail==='Penalty',team:{id:e.team.id},player:{name:e.player.name},minute:e.time.elapsed,minute_added:e.time.extra,score_home:e.score_before.home,score_away:e.score_before.away}));
  if(!raw.length||raw.length<m.goals.home+m.goals.away)continue;
  const ev=api.pitchEventsToApp(raw,teams),last=ev[ev.length-1].score,L=out.leagues[m.league.code]||(out.leagues[m.league.code]=[0,0]);L[0]++;
  if(last.home===m.goals.home&&last.away===m.goals.away)L[1]++;else out.bad.push([m.teams.home.name,last]);
  if(m.teams.home.name==='Manisa FK')out.manisa=ev.map(e=>e.score.home+'-'+e.score.away);
  if(JSON.stringify(api.pitchEventsToApp(ev,teams).map(e=>e.score))!==JSON.stringify(ev.map(e=>e.score)))out.twice=false;
}
// Zincir kurulamıyorsa skor uydurulmaz.
const t=[{id:'1',name:'A'},{id:'2',name:'B'}];
out.partial=api.pitchEventsToApp([{event_type:'goal',team:{id:'1'},player:{name:'x'},minute:50,score_home:3,score_away:1}],t).map(e=>[e.score,e.score_before||null]);
console.log(JSON.stringify(out));
