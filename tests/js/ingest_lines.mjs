// Depoya yazılan oyuncu satırları testi (Worker gerçek kodu, PitchAPI/Supabase taklit; yanıt biçimi gerçek PitchAPI yanıtlarından):
// - iki takımda aynı adlı farklı oyuncu (m_1149TE: Víctor Guzmán) → yalnız kendi takımındaki ilk 11 sayılır
// - gelişmiş listede tam adla gelen aynı oyuncu ("Javon East" / "Javon Romario East") → tek satır
// - kartlar maç olaylarından, topla buluşma/pas/faul oyuncu istatistiğinden
// - takvim yılı ligi: sağlayıcı sezonu "2026" ise istek season=2026 ile yapılır (2026/2027 değil)
import fs from 'fs';
const file=process.argv[2];
const st=(k,v,extra)=>({key:k,stat:Object.assign({type:'integer',value:v},extra||{})});
const P=(id,name,team,mins,rating,more)=>({player:{id,name},team_id:team,stats:[{key:'top_stats',stats:Object.assign({'Minutes played':st('minutes_played',mins),'Rating':st('rating_title',rating),'Touches':st('touches',40),'Accurate passes':st('accurate_passes',20,{type:'fractionWithPercentage',total:28}),'Fouls committed':st('fouls',2),'Was fouled':st('was_fouled',1)},more||{})}]});
const home=Array.from({length:11},(_,i)=>P('ph'+i,'Ev Oyuncu '+i,'tH',90,7)).concat([P('p_1MjP0h','Víctor Guzmán','tH',14,6.2),P('p_east','Javon East','tH',28,5.8)]);
const away=Array.from({length:10},(_,i)=>P('pa'+i,'Dep Oyuncu '+i,'tA',90,6.5)).concat([P('p_2fRSS0','Víctor Guzmán','tA',90,7.1)]);
const adv=[{player:{id:'p_east_full',name:'Javon Romario East'},team_id:'tH',stats:[{key:'attack',stats:{'Total shots':st('total_shots',3)}}]}];
const lineups={home:{starters:home.slice(0,11).map(p=>({player_id:p.player.id,name:p.player.name})),subs:[{player_id:'p_1MjP0h',name:'Víctor Guzmán'},{player_id:'p_east',name:'Javon East'}]},
  away:{starters:away.map(p=>({player_id:p.player.id,name:p.player.name})),subs:[]}};
const events=[{event_type:'yellowcard',team:{id:'tA'},player:{name:'Víctor Guzmán'},minute:30},{event_type:'yellowcard',team:{id:'tH'},player:{name:'Ev Oyuncu 2'},minute:50},{event_type:'redcard',detail:'Second yellow',team:{id:'tH'},player:{name:'Ev Oyuncu 2'},minute:80}];
const leagues=[{id:'l_chi',name:'Liga de Primera',seasons:['2024','2025','2026'],country_code:'CHI'}];
const J=(b,s=200)=>new Response(JSON.stringify(b),{status:s,headers:{'content-type':'application/json'}});
let put=null;const persisted={};const seasonsAsked=[];
globalThis.fetch=async(url,opt)=>{const u=decodeURIComponent(String(url));
  if(u.includes('/v1/leagues/')&&u.includes('/matches')){const season=new URL(String(url)).searchParams.get('season');seasonsAsked.push(season);
    if(season!=='2026')return J({error:'Futbol verisi şu anda alınamadı.'},400);
    return J({matches:[{id:'m_test01',status:'FT',time_utc:'2026-12-13T20:00:00Z',home_team:{id:'tH',name:'Ev'},away_team:{id:'tA',name:'Dep'},score_home:2,score_away:1}]})}
  if(u.endsWith('/v1/leagues'))return J({leagues});
  if(u.includes('/advanced/players'))return J({players:adv});
  if(u.includes('/players'))return J({players:home.concat(away)});
  if(u.includes('/lineups'))return J(lineups);
  if(u.includes('/events'))return J({events});
  if(u.includes('/rpc/sk_cache_get')){const k=JSON.parse(opt.body).p_key;return J(persisted[k]?{body:persisted[k],expires_at:new Date(Date.now()+864e5).toISOString()}:null)}
  if(u.includes('/rpc/sk_cache_put')){const b=JSON.parse(opt.body);persisted[b.p_key]=b.p_body;return J(null)}
  if(u.includes('/rpc/sk_pitch_known'))return J([]);
  if(u.includes('/rpc/sk_pitch_put')){put=JSON.parse(opt.body).p_rows;return J(null)}
  return J([],200)};
const src=fs.readFileSync(file,'utf8')+'\nexport const __t={pitchIngestLeague};';
const tmp='/tmp/skorhane-ingest-test.mjs';fs.writeFileSync(tmp,src);
const mod=await import(tmp+'?'+Date.now());
const env={SUPABASE_URL:'https://db.example.co',SUPABASE_SERVICE_ROLE_KEY:'k',PITCH_API_KEY:'pk'};
const r=await mod.__t.pitchIngestLeague(env,'chi.1',2026,6).catch(e=>({error:String(e.message||e)}));
const lines=put&&put[0]?put[0].lines:[];
const by=n=>lines.filter(l=>l[1]===n);
const out={ingest:r.error||('ingested '+r.ingested+' season '+r.season),seasonsAsked,
  startersHome:lines.filter(l=>l[2]==='tH'&&l[12]===1).length,startersAway:lines.filter(l=>l[2]==='tA'&&l[12]===1).length,
  guzmanHomeStarter:by('Víctor Guzmán').filter(l=>l[2]==='tH').map(l=>l[12]),eastLines:lines.filter(l=>/East/.test(l[1])).length,eastShots:(by('Javon East')[0]||[])[16],
  cardsAwayGuzman:(by('Víctor Guzmán').find(l=>l[2]==='tA')||[])[10],cardsEv2:[(by('Ev Oyuncu 2')[0]||[])[10],(by('Ev Oyuncu 2')[0]||[])[11]],
  extended:(by('Ev Oyuncu 0')[0]||[]).slice(28,33)};
console.log(JSON.stringify(out));
