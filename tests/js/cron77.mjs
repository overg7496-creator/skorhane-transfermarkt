// 77 lig arka plan işleme testi: Worker gerçek kodu; PitchAPI / Supabase taklit. Alt istek sayısı ve dönüş süresi ölçülür.
const file=process.argv[2];
const W0=await import('fs').then(fs=>fs.readFileSync(file,'utf8'));
const aliasObj=(()=>{const i=W0.indexOf('const PITCH_EXTRA_LEAGUE_ALIASES = {');let d=0,j=W0.indexOf('{',i);for(let k=j;k<W0.length;k++){if(W0[k]=='{')d++;else if(W0[k]=='}'){d--;if(!d)return eval('('+W0.slice(j,k+1)+')')}}})();
const leagues=Object.entries(aliasObj).map(([code,al],i)=>({id:'l_'+i,name:al[0],seasons:['2026/2027','2025/2026']}));
let sub=0,store={};const persisted={};
const J=(b,s=200)=>new Response(JSON.stringify(b),{status:s,headers:{'content-type':'application/json'}});
globalThis.fetch=async(url,opt)=>{sub++;const u=decodeURIComponent(String(url));
  if(u.includes('/v1/leagues/')&&u.includes('/matches')){const id=u.split('/v1/leagues/')[1].split('/')[0];const n=Number(id.slice(2));
    // her 5. ligde 3 yeni bitmiş maç var
    const ms=n%5===0?[1,2,3].map(k=>({id:'m_'+id+k,status:'FT',date:'2026-12-13',home_team:{id:'h',name:'H'},away_team:{id:'a',name:'A'},score_home:1,score_away:0})):[];return J({matches:ms})}
  if(u.endsWith('/v1/leagues')||u.includes('/v1/leagues?'))return J({leagues});
  if(u.includes('/v1/matches/')){return J({players:Array.from({length:22},(_,i)=>({player:{id:'p'+i,name:'P'+i},team_id:i<11?'h':'a',stats:[{key:'top stats',stats:{'Minutes played':{stat:{value:90}},rating_title:{stat:{value:7}}}}]}))})}
  if(u.includes('/rpc/sk_cache_get')){const k=JSON.parse(opt.body).p_key;return J(persisted[k]?{body:persisted[k],expires_at:new Date(Date.now()+864e5).toISOString()}:null)}
  if(u.includes('/rpc/sk_cache_put')){const b=JSON.parse(opt.body);persisted[b.p_key]=b.p_body;return J(null)}
  if(u.includes('/rpc/sk_pitch_known')){return J(store[JSON.parse(opt.body).p_code]||[])}
  if(u.includes('/rpc/sk_pitch_put')){const rows=JSON.parse(opt.body).p_rows||[];for(const r of rows){const c=r.league_code||r.code;(store[c]=store[c]||[]).push(r.match_id)}return J(null)}
  if(u.includes('/rest/v1/'))return J([]);
  return J({},404)};
const W=(await import(file)).default;
const env={SUPABASE_URL:'https://db.example.co',SUPABASE_SERVICE_ROLE_KEY:'k',PITCH_API_KEY:'pk'};
const maxSub=[];const seen=new Set();let ticks=0;
for(;ticks<40;ticks++){sub=0;const ps=[];await W.scheduled({},env,{waitUntil(p){ps.push(p)}});await Promise.allSettled(ps);maxSub.push(sub);
  const st=persisted['pitch:cron-state:v2'];if(st&&st.leagues)Object.keys(st.leagues).forEach(c=>seen.add(c));if(seen.size>=st.leagueCount)break}
const st=persisted['pitch:cron-state:v2'];
console.log(JSON.stringify({leagueCount:st.leagueCount,coveredLeagues:seen.size,ticksToCoverAll:ticks+1,maxSubrequestsPerTick:Math.max(...maxSub),avgSub:Math.round(maxSub.reduce((a,b)=>a+b,0)/maxSub.length),storedLeagues:Object.keys(store).length,errors:Object.values(st.leagues).filter(x=>x.error).length,sampleError:(Object.entries(st.leagues).find(([c,x])=>x.error)||[])[1]?.error||'',tur1:st.leagues['tur.1']}));
