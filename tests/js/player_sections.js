// Sorun 7 testi: oyuncu profili bölümleri (Son Maç Performansı, Oyuncu Özellikleri, Güçlü/Gelişime Açık Yönler, Maçlar).
// Senaryolar: yarış (son maçlar profilden önce gelir), oyuncu değişince eski yanıt, API hatası, boş yanıt, sekme değişimi.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage();
const recent=n=>Array.from({length:n},(_,i)=>({date:'2026-12-'+String(14-i).padStart(2,'0'),league:'Süper Lig',home:{name:'Galatasaray'},away:{name:'Rakip '+i},isHome:true,scoreHome:2,scoreAway:1,goals:i%2,assists:0,minutes:90,rating:7.2,statGroups:[{key:'attack',label:'Hücum',metrics:[{key:'shots',label:'Shots',value:3},{key:'key_passes',label:'Key passes',value:2},{key:'successful_dribbles',label:'Dribbles',value:1}]},{key:'defence',label:'Savunma',metrics:[{key:'recoveries',label:'Recoveries',value:4},{key:'tackles',label:'Tackles',value:1},{key:'interceptions',label:'Interceptions',value:1}]}]}));
let scenario='race';
await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
  const url=new URL(u),p=url.pathname;let body={},delay=0,status=200;
  if(p==='/pitch-player-recent'){const who=url.searchParams.get('name');
    if(scenario==='race'){delay=50;body={matches:recent(8),seasonStats:{matches:8,goals:4,assists:0}};}
    if(scenario==='switch'){delay=who==='Oyuncu A'?1500:100;body={matches:who==='Oyuncu A'?[{...recent(1)[0],away:{name:'A-RAKİBİ'}}]:recent(3)};}
    if(scenario==='error'){status=500;body={error:'PitchAPI geçici hata'};}
    if(scenario==='empty'){body={matches:[]};}
  }
  else if(p==='/player-profile'){delay=scenario==='race'?600:50;body={profileReady:true,name:'Victor Osimhen',tmId:'401923',bio:{'Şu Anki Takım':'Galatasaray','Mevki':'Santrafor'},recentMatches:[],currentTeamName:'Galatasaray',pitchCode:'tur.1'};}
  else if(p==='/player-profile-resolve'){body={found:true,tmId:'401923'};}
  if(delay)await new Promise(res=>setTimeout(res,delay));
  return r.fulfill({status,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)})});
await pg.goto('file://'+file);await pg.waitForTimeout(400);
await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();try{localStorage.clear()}catch(_){}});
const sections=()=>pg.evaluate(()=>{const t=document.getElementById('shBody').textContent;return {last:/Son Maç Performansı/.test(t)&&!/Son maç verileri yükleniyor|doğrulanmış son maç verisi bulunamadı/.test(t),traits:/Oyuncu Özellikleri/.test(t)&&!/yeterli gelişmiş maç istatistiği yayınlanmadı/.test(t),analysis:/Güçlü ve Gelişime Açık Yönler/.test(t),recentCount:(cur.pitchRecentMatches||[]).length,err:cur.pitchRecentError||''}});
const out={};
await pg.evaluate(()=>openPlayer({name:'Victor Osimhen',tm:'401923',team:'Galatasaray',pitchId:'p_2rRKt0',pitchCode:'tur.1'}));
await pg.waitForTimeout(1500);out.race=await sections();
await pg.evaluate(()=>{cur.tab='maclar';renderPlayer()});await pg.waitForTimeout(200);
out.race_matches_tab=await pg.evaluate(()=>(cur.pitchRecentMatches||[]).length>0&&!/yükleniyor/.test(document.getElementById('shBody').textContent.slice(0,4000)));
scenario='switch';
await pg.evaluate(()=>openPlayer({name:'Oyuncu A',tm:'1',team:'Galatasaray',pitchId:'p_A',pitchCode:'tur.1'}));
await pg.waitForTimeout(150);
await pg.evaluate(()=>openPlayer({name:'Oyuncu B',tm:'2',team:'Galatasaray',pitchId:'p_B',pitchCode:'tur.1'}));
await pg.waitForTimeout(2200);
out.switch_b_has_a_data=await pg.evaluate(()=>(cur.pitchRecentMatches||[]).some(m=>m.away&&m.away.name==='A-RAKİBİ'));
out.switch_b_count=await pg.evaluate(()=>(cur.pitchRecentMatches||[]).length);
scenario='error';
await pg.evaluate(()=>openPlayer({name:'Oyuncu C',tm:'3',team:'Galatasaray',pitchId:'p_C',pitchCode:'tur.1'}));
await pg.waitForTimeout(1500);
out.error=await pg.evaluate(()=>({err:cur.pitchRecentError,profileShown:/Oyuncu C|Victor/.test(document.getElementById('shBody').textContent),stillLoadingForever:cur.pitchRecentLoading&&!cur.pitchRecentRequestPending}));
scenario='empty';
await pg.evaluate(()=>openPlayer({name:'Oyuncu D',tm:'4',team:'Galatasaray',pitchId:'p_D',pitchCode:'tur.1'}));
await pg.waitForTimeout(1200);
out.empty=await pg.evaluate(()=>({loading:cur.pitchRecentLoading,msg:/doğrulanmış son maç verisi bulunamadı|yükleniyor/.exec(document.getElementById('shBody').textContent)?.[0]||''}));
console.log(JSON.stringify(out));await b.close();})();
