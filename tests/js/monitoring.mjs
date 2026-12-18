// İzleme sistemi testi: Worker'ın gerçek kodu, taklit ESPN / PitchAPI / Supabase ile çalıştırılır.
const file=process.argv[2];
const sc={live:'67',espnDown:false,pitchStatus:200};const rpc=[];let offset=0;
// Saat sabitlenir (İstanbul öğlen): test gece yarısı (UTC 21:00) civarında gün değişimine takılıp rastgele başarısız oluyordu.
const RealDate=Date,BASE=RealDate.parse('2026-12-16T09:00:00Z'),START=RealDate.now();
globalThis.Date=class extends RealDate{constructor(...a){a.length?super(...a):super(BASE+(RealDate.now()-START)+offset)}static now(){return BASE+(RealDate.now()-START)+offset}};
let realNow=()=>BASE+(RealDate.now()-START);
const nowIso=new Date().toISOString();
const ev=(code,id,clock,hs,as)=>({id,date:nowIso,status:{type:{state:'in',name:'STATUS_SECOND_HALF'},displayClock:clock},competitions:[{competitors:[{homeAway:'home',team:{id:'h'+id,displayName:'Home '+code},score:hs},{homeAway:'away',team:{id:'a'+id,displayName:'Away '+code},score:as}]}]});
globalThis.fetch=async(url,opt)=>{const u=String(url);
  if(u.includes('/scoreboard')){const code=u.split('/soccer/')[1].split('/')[0];if(sc.espnDown)return new Response('err',{status:503});
    if(code==='eng.1')return Response.json({events:[ev(code,'901',sc.live+"'",'2','1')]});return Response.json({events:[]})}
  if(u.includes('pitchapi')){if(sc.pitchStatus!==200)return new Response(JSON.stringify({error:{code:'X'}}),{status:sc.pitchStatus});return Response.json({data:[]})}
  if(u.includes('/rest/v1/rpc/sk_monitor_record')){rpc.push(JSON.parse(opt.body));return new Response('null',{status:200,headers:{'content-type':'application/json'}})}
  if(u.includes('/rest/v1/rpc/sk_health_summary'))return Response.json({providers:[],incidents:[],live:{tracked:1,stale:0}});
  if(u.includes('/rest/v1/rpc/sk_health_data_checks'))return Response.json({matches:3257,player_goals_exceed_score:0});
  if(u.includes('/rest/v1/rpc/sk_health_league_coverage'))return Response.json([{league:'tur.1',matches:135,days_since_last:0,rating_share:.95}]);
  if(u.includes('/rest/v1/'))return new Response('[]',{status:200,headers:{'content-type':'application/json'}});
  return new Response('{}',{status:404});};
const W=(await import(file)).default;
const env={SUPABASE_URL:'https://db.example.co',SUPABASE_SERVICE_ROLE_KEY:'srv-key',PITCH_API_KEY:'pk_SECRET_123'};
const ctx={waitUntil(p){}};
const today=new Date(Date.now()+3*3600e3).toISOString().slice(0,10);
const fx=async()=>{const r=await W.fetch(new Request('https://x/fixtures?date='+today+'&part=0'),env,ctx);const j=await r.json();const m=(j.response||[]).find(x=>String(x.fixture.id).includes('901'));return m?{elapsed:m.fixture.status.elapsed,stale:!!m.fixture.dataStale,reason:m.fixture.staleReason||''}:null};
const out={};
out.t0=await fx();
offset+=9*60e3;out.after7minNoChange=await fx();          // canlı akış durdu → gecikme tespit
sc.live='75';offset+=10e3;out.afterUpdate=await fx();       // veri yeniden akıyor → toparlandı
sc.espnDown=true;offset+=30e3;out.providerDown=await fx();  // ESPN çöktü → son veri "eski" işaretli
sc.espnDown=false;sc.live='76';offset+=30e3;out.providerBack=await fx();
// PitchAPI hata/başarı ve anahtar temizleme
sc.pitchStatus=500;await W.fetch(new Request('https://x/pitch-league-catalog?nocache='+Math.random()),env,ctx).catch(()=>{});
// Zorunlu yazım (cron sonunda olduğu gibi)
await W.scheduled({},{...env,PITCH_API_KEY:''},{waitUntil(p){return p}});
await new Promise(r=>setTimeout(r,50));
const flat=rpc.flatMap(x=>x.p_stats||[]),live=rpc.flatMap(x=>x.p_live||[]);
const sum=p=>flat.filter(r=>r.provider===p).reduce((a,r)=>({ok:a.ok+r.ok,fail:a.fail+r.fail}),{ok:0,fail:0});
out.flushCalls=rpc.length;out.espn=sum('espn');out.pitch=sum('pitchapi');
out.secretLeak=JSON.stringify(rpc).includes('pk_SECRET_123')||JSON.stringify(rpc).includes('srv-key');
out.liveRows=live.length;out.liveRow=live[0]&&{status:live[0].status,elapsed:live[0].elapsed,score:live[0].score};
// Yönetici ucu
const adm=async(e,h)=>{const r=await W.fetch(new Request('https://x/admin/health',{headers:h||{}}),e,ctx);return r.status};
out.adminNoToken=await adm(env);out.adminWrong=await adm({...env,ADMIN_TOKEN:'a'.repeat(24)},{'x-admin-token':'b'.repeat(24)});
const okR=await W.fetch(new Request('https://x/admin/health',{headers:{'x-admin-token':'a'.repeat(24)}}),{...env,ADMIN_TOKEN:'a'.repeat(24)},ctx);const okJ=await okR.json();
out.adminOk={status:okR.status,hasSummary:!!okJ.summary,checks:okJ.dataChecks&&okJ.dataChecks.matches,leak:JSON.stringify(okJ).includes('pk_SECRET_123')};
console.log(JSON.stringify(out));
