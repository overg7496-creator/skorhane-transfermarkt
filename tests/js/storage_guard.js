// Madde 12 (22 Ara): cihaz deposu dolduğunda AI, favori, tema ve önbellek yazmaları hata vermez; yalnız önbellek silinir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={},wait=ms=>new Promise(x=>setTimeout(x,ms)),chunk='x'.repeat(200000);
    const total=()=>{let n=0;for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);n+=k.length+localStorage.getItem(k).length}return n};
    // Depoyu son karaktere kadar doldur (eski sürümün bıraktığı gibi, kapıdan geçmeden).
    const fill=prefix=>{let i=0;try{for(;;i++)localStorage.setItem(prefix+i,JSON.stringify({t:1700000000000+i,d:chunk}))}catch(_){}for(let n=20000;n>=1;n=Math.floor(n/2))try{for(;;)localStorage.setItem(prefix+'k'+n+'_'+Math.random(),'y'.repeat(n))}catch(_){}return i};
    const toasts=()=>[...document.querySelectorAll('#favorite-toast-host>div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    localStorage.clear();const user={'skorhane_player_favorites_v1':'[{"id":"1","name":"Arda"}]','favs':'["7"]','skorhane.auth.v1':'{"access_token":"a"}','skorhane_iddaa_prematch_cache_v2':'{"k":{"savedAt":1}}','canliskor.theme':'dark'};
    for(const [k,v] of Object.entries(user))localStorage.setItem(k,v);
    r.filled=fill('skapi:v1:/x?')>10;
    let raw='';try{localStorage.setItem('skorhane.ai.activeThread.v1','z'.repeat(100))}catch(e){raw=e.name}r.rawError=raw;
    // SkorHane AI: gerçek akış, sahte sunucu; 300 bin karakterlik yanıt ve 1 MB görsel.
    const calls=[];const msgs=Array.from({length:500},(_,i)=>({id:i+1,role:i%2?'assistant':'user',content:'mesaj '+(i+1),created_at:'2026-12-22T00:00:00Z'}));
    window.fetch=async(u,o)=>{const q=JSON.parse(o.body);calls.push(q.action);const body={session:{session_token:'tok'},preferences:{preferences:{}},new:{conversation:{id:'c1'}},chat:{reply:'yanıt '.repeat(50000),conversation_id:'c2',assistant_message_id:'m1'},messages:{messages:msgs}}[q.action]||{};return new Response(JSON.stringify(body),{status:200,headers:{'Content-Type':'application/json'}})};
    SkorHaneAIClient.open();await wait(200);
    const input=document.getElementById('skAiImageInput'),dt=new DataTransfer();dt.items.add(new File([new Uint8Array(1048576)],'foto.png',{type:'image/png'}));input.files=dt.files;input.dispatchEvent(new Event('change'));await wait(200);
    await SkorHaneAIClient.send('Uzun analiz yap');await wait(150);
    r.aiErrors=[...document.querySelectorAll('.sk-ai-error')].map(x=>x.textContent);r.aiReply=(document.querySelector('#skAiMessages .assistant')||{innerText:''}).innerText.length>200000;
    r.thread=JSON.parse(localStorage.getItem('skorhane.ai.activeThread.v1')||'null');r.calls=calls.slice();r.session=localStorage.getItem('skorhane.ai.session.v1');
    r.user=Object.entries(user).every(([k,v])=>localStorage.getItem(k)===v);r.toast=toasts();
    let imageStored=false;for(let i=0;i<localStorage.length;i++)if((localStorage.getItem(localStorage.key(i))||'').includes('AAAAAAAAAAAAAAAAAAAAAAAA'))imageStored=true;r.imageStored=imageStored;
    // Çok uzun sohbet: son 60 mesaj çizilir, eskiler istenince gelir.
    await SkorHaneAIClient.loadConversation('c2','main');await wait(100);const n=()=>document.querySelectorAll('#skAiMessages .sk-ai-row').length;
    r.long=[n(),document.querySelector('.sk-ai-older').textContent];document.querySelector('.sk-ai-older').click();r.long.push(n(),document.querySelector('.sk-ai-older').textContent);
    SkorHaneAIClient.close();
    // Depo yalnız kullanıcı verisiyle dolu: hiçbir şey silinmez, hata da fırlatılmaz.
    localStorage.clear();fill('benim_veri');const before=localStorage.length;document.querySelectorAll('#favorite-toast-host>div').forEach(x=>x.remove());
    r.full=[skStore.set('canliskor.soundEffects','o'.repeat(5000)),skStore.set('skapi:v1:/y',chunk),localStorage.length===before];
    let threw='';try{applyTheme('light');applyTheme('dark');state.favs.add('9');skStore.set('favs',JSON.stringify([...state.favs]))}catch(e){threw=e.name}r.threw=threw;
    // Toplam sınır: 60 büyük önbellek kaydı yazılsa da depo 3,5 milyon karakteri aşmaz ve en yeniler kalır.
    localStorage.clear();skStore.trim();for(let i=0;i<60;i++)skStore.set('skapi:v1:/z'+i,JSON.stringify({t:1800000000000+i,d:chunk}));
    r.bounded=[total()<=3600000,!!localStorage.getItem('skapi:v1:/z59'),!localStorage.getItem('skapi:v1:/z0')];
    // Kayıtlı oranlar 250 maçta birkaç MB olabiliyordu; artık 700 bin karakter.
    localStorage.clear();const market=Array.from({length:120},(_,i)=>({name:'Market '+i,outcomes:Array.from({length:6},(_,k)=>({name:'Seçim '+k,odd:1.5+k}))}));
    for(let i=0;i<90;i++)iddaaSavePrematchSnapshot({fixture:{date:'2026-12-'+String(1+i%28).padStart(2,'0')+'T17:00:00Z'},teams:{home:{name:'Ev'+i},away:{name:'Dep'+i}}},{markets:market});
    const odds=localStorage.getItem('skorhane_iddaa_prematch_cache_v2')||'';r.odds=[odds.length<=700000,odds.includes('ev89')||odds.includes('Ev89')||Object.keys(JSON.parse(odds)).length>5];
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
