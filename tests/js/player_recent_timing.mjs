const file=process.argv[2];const DB=150;let calls=[];const t0=Date.now();
const wait=ms=>new Promise(r=>setTimeout(r,ms));
globalThis.fetch=async(url,opt)=>{const u=decodeURIComponent(String(url));calls.push([Date.now()-t0,u.split('/rest/v1/')[1]?.slice(0,50)||u.slice(0,50)]);
  if(u.includes('/rest/v1/rpc/sk_cache_get')||u.includes('sk_response_cache')){await wait(20);return new Response('[]',{status:200,headers:{'content-type':'application/json'}})}
  if(u.includes('/rest/v1/rpc/sk_cache_put')){await wait(300);return new Response('null',{status:200,headers:{'content-type':'application/json'}})}
  if(u.includes('/rest/v1/rpc/sk_pitch_player_any')){await wait(DB);return new Response(JSON.stringify([{match_id:'m_aaaaaa',league_code:'tur.1',played_at:'2026-11-03',home:{id:'h',name:'GS'},away:{id:'a',name:'X'},score:{home:1,away:0},line:['p_x','Victor Osimhen','h',0,0,90,7.5,null,1,0]}]),{status:200,headers:{'content-type':'application/json'}})}
  if(u.includes('/rest/v1/tm_players')){await wait(DB);return new Response(JSON.stringify([{tm_id:'401923',name:'Victor Osimhen',team_name:'Galatasaray'}]),{status:200,headers:{'content-type':'application/json'}})}
  if(u.includes('/rest/v1/tm_appearances')){await wait(DB);return new Response('[]',{status:200,headers:{'content-type':'application/json'}})}
  if(u.includes('/rest/v1/')){await wait(DB);return new Response('[]',{status:200,headers:{'content-type':'application/json'}})}
  return new Response('{}',{status:404});};
const W=(await import(file)).default;
const env={SUPABASE_URL:'https://db.example.co',SUPABASE_SERVICE_ROLE_KEY:'k',PITCH_API_KEY:'x'};
const bg=[];const ctx={waitUntil(p){bg.push(p)}};
// İlk istek kodun derlenmesini de taşır (yavaş makinede yüzlerce ms); art arda üç ayrı oyuncu sorulur, en iyi süre yazılır. Sıralı akış hiçbirinde ~660 ms'nin altına inemez.
let best=1e9,j;for(const tm of ['401923','401924','401925']){
  const q=process.argv[3]==='name'?'name=Victor%20Osimhen%20'+tm+'&team=Galatasaray':'tm='+tm+'&name=Victor%20Osimhen';calls=[];
  const s=Date.now(),r=await W.fetch(new Request('https://x/pitch-player-recent?'+q+'&code=tur.1&season=2026'),env,ctx);j=await r.json();best=Math.min(best,Date.now()-s);await Promise.allSettled(bg.splice(0));if((j.matches||[]).length!==1)break;
}
console.log(file.padEnd(10),process.argv[3]||'tm','yanıt ms:',best,'| maç:',(j.matches||[]).length,'| kaynak:',j.source,'| istekler:',calls.map(c=>c[0]+':'+c[1].split('?')[0]).join(' '));
