// Takım sezon özeti: doğru takım seçimi, belirsiz adda veri gösterilmemesi, ligdeki sıraya göre güçlü/gelişime açık yönler.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skt-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { pitchTeamSeasonSummary };\n');
const teams=Array.from({length:6},(_,i)=>({id:'t_'+i,name:['Galatasaray','Fenerbahçe','Beşiktaş','Trabzonspor','Göztepe','Samsunspor'][i]}));
const table=teams.map((t,i)=>({id:t.id,name:t.name,matches:15,goals_pm:3-i*0.4,conceded_pm:0.8+i*0.3,points_pm:2.5-i*0.3,clean_sheet_pct:40-i*5,xg_pm:2-i*0.2,xga_pm:1+i*0.1,shots_pm:18-i,sot_pm:7-i*0.5,shots_against_pm:9+i,keypasses_pm:12-i,def_actions_pm:20+i,ext_matches:i===0?5:1,pass_acc:85-i}));
let calls=[];
globalThis.fetch=async(u,o)=>{const s=String(u&&u.url||u);calls.push(s.split('/').pop());
  const body=s.includes('sk_cache_get')?null:s.includes('sk_pitch_team_names')?teams:s.includes('sk_pitch_team_season')?{matches:15,wins:12}:s.includes('sk_pitch_league_team_table')?table:null;
  return new Response(JSON.stringify(body),{status:200,headers:{'content-type':'application/json'}});};
const w=await import(f);
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k'};
const gs=await w.pitchTeamSeasonSummary(env,'tur.1',2026,'Galatasaray');
const sam=await w.pitchTeamSeasonSummary(env,'tur.1',2026,'Samsunspor');
const none=await w.pitchTeamSeasonSummary(env,'tur.1',2026,'Kasımpaşa');
console.log(JSON.stringify({gsAvail:gs.available,gsTeam:gs.team&&gs.team.name,gsStrengths:gs.strengths.map(x=>x.key+':'+x.rank+'/'+x.of),gsWeak:gs.weaknesses.length,
  passAccOnlyWhenCovered:gs.metrics.some(m=>m.key==='pass_acc'),samWeak:sam.weaknesses.map(x=>x.key),samPassAcc:sam.metrics.some(m=>m.key==='pass_acc'),
  noneAvail:none.available,noneReason:none.reason}));
