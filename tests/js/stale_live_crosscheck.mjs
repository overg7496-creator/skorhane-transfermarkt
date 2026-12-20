// Sorun D: ESPN güncellenemeyince "canlı" kalan biten maç, PitchAPI günlük listesiyle doğrulanıp bitmiş gösterilir.
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=name=>{const re=new RegExp('(?:^|\\n)(?:async )?function '+name+'\\s*\\(');const m=re.exec(src);if(!m)throw new Error('yok: '+name);const i=m.index+(src[m.index]==='\n'?1:0);let d=0,k=src.indexOf('{',src.indexOf(')',i));for(;k<src.length;k++){if(src[k]=='{')d++;else if(src[k]=='}'){d--;if(!d)break}}return src.slice(i,k+1)};
const constLine=name=>{const m=new RegExp('\\nconst '+name+'\\b[^\\n]*').exec(src);if(!m)throw new Error('const yok: '+name);return m[0]};
const code=[constLine('SB_LIVE'),constLine('FINAL_SET'),'const FINAL_SEEN=new Map();','const TEAM_VARIANTS_MEMO=new Map();',constLine('pitchNorm'),constLine('pitchApiKey'),
 'async function cached(k,fn){return await fn();}','async function pitchApiJSON(){calls++;if(DAY==="err")throw new Error("HTTP 500");return {matches:DAY};}',
 grab('pitchUnwrapList'),grab('pitchMatchStatus'),grab('pitchTeamTextNorm'),grab('pitchTeamNameVariantsRaw'),grab('pitchTeamNameVariants'),grab('pitchTeamNameMatches'),grab('crossCheckStaleLive')].join('\n');
const build=()=>{const f=new Function(code.replace('calls++','__s.c++').replace('DAY==="err"','__s.d==="err"').replace('{matches:DAY}','{matches:__s.d}')+';return {crossCheckStaleLive,FINAL_SEEN};');return f;};
const S={c:0,d:[]};globalThis.__s=S;
const mod=build()();
const env={PITCH_API_KEY:'x'};
const now=Date.now(), kick=new Date(now-130*60e3).toISOString(), recent=new Date(now-50*60e3).toISOString();
const mk=(id,home,away,st,date,stale,gh,ga)=>({fixture:{id,date,status:{short:st,elapsed:'90'},...(stale?{dataStale:true,staleSince:'x',staleReason:'fetch-failed'}:{})},teams:{home:{name:home},away:{name:away}},goals:{home:gh,away:ga}});
const out={};
// 1) eski canlı + PitchAPI FT → FT ve resmî skor
S.d=[{id:'m1',home_team:{name:'Beşiktaş'},away_team:{name:'Gaziantep FK'},status:'finished',score_home:2,score_away:0}];S.c=0;
let L=[mk('e:tur.1:1','Besiktas','Gaziantep FK','2H',kick,true,1,0)];
await mod.crossCheckStaleLive(env,L,'2026-12-15');
out.finished=L[0].fixture.status.short+' '+L[0].goals.home+'-'+L[0].goals.away+' stale='+!!L[0].fixture.dataStale+' src='+L[0].fixture.status.statusSource+' calls='+S.c;
// 2) PitchAPI hâlâ canlı → dokunma
S.d=[{id:'m1',home_team:{name:'Beşiktaş'},away_team:{name:'Gaziantep FK'},status:'2h',score_home:1,score_away:0}];S.c=0;
L=[mk('e:tur.1:2','Besiktas','Gaziantep FK','2H',kick,true,1,0)];await mod.crossCheckStaleLive(env,L,'2026-12-15');
out.still_live=L[0].fixture.status.short;
// 3) taze (stale değil) veri veya 100 dk dolmadı → hiç istek yok
S.c=0;L=[mk('e:tur.1:3','Besiktas','Gaziantep FK','2H',kick,false,1,0),mk('e:tur.1:4','A','B','2H',recent,true,0,0)];await mod.crossCheckStaleLive(env,L,'2026-12-15');
out.no_request_when_not_needed=S.c;
// 4) isim eşleşmesi yok / iki aday → dokunma
S.d=[{home_team:{name:'Besiktas U19'},away_team:{name:'Gaziantep FK'},status:'finished',score_home:3,score_away:0}];
L=[mk('e:tur.1:5','Besiktas','Gaziantep FK','2H',kick,true,1,0)];await mod.crossCheckStaleLive(env,L,'2026-12-15');out.no_match=L[0].fixture.status.short;
// 5) resmî skor yoksa eski skorla 'bitti' gösterilmez
S.d=[{home_team:{name:'Besiktas'},away_team:{name:'Gaziantep FK'},status:'finished',score_home:null}];
L=[mk('e:tur.1:6','Besiktas','Gaziantep FK','2H',kick,true,1,0)];await mod.crossCheckStaleLive(env,L,'2026-12-15');out.null_score_kept=L[0].fixture.status.short+' '+L[0].goals.home+'-'+L[0].goals.away;
// 6) sağlayıcı hatası → sessizce değişmeden
S.d='err';L=[mk('e:tur.1:7','Besiktas','Gaziantep FK','2H',kick,true,1,0)];await mod.crossCheckStaleLive(env,L,'2026-12-15');out.provider_error=L[0].fixture.status.short;
// 7) anahtar yoksa istek yok
S.c=0;L=[mk('e:tur.1:8','Besiktas','Gaziantep FK','2H',kick,true,1,0)];await mod.crossCheckStaleLive({},L,'2026-12-15');out.no_key_calls=S.c;
out.final_seen=mod.FINAL_SEEN.has('e:tur.1:1');
console.log(JSON.stringify(out));
