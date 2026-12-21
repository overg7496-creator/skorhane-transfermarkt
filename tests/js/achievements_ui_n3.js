// Madde 3 (21 Ara): Başarılar sekmesi arayüzü — önceden yükleme, doğum tarihinin gönderilmesi, ikinciliklerin ayrı bölümü, dürüst mesaj,
// geçici hatada "Tekrar dene", cihaz önbelleğinden anında açılış. Ağ yok; Worker yanıtı taklit edilir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:360,height:800}});const pg=await ctx.newPage();
  const errors=[],urls=[];let mode='ok';pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
  const J=o=>({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(o)});
  await pg.route(/^https?:\/\//,r=>{const u=r.request().url();
    if(/\/tm-player-achievements/.test(u)){urls.push(decodeURIComponent(u.split('?')[1]));
      if(mode==='ok')return r.fulfill(J({available:true,source:'Wikipedia',trophies:[{title:'Süper Lig',team:'Galatasaray',season:'2022–23, 2023–24',count:2,type:'',place:''},{title:'Turkish Cup',team:'Galatasaray',season:'2023–24',count:null,type:'İkinci',place:'runner-up'}]}));
      if(mode==='none')return r.fulfill(J({available:false,trophies:[],message:"Wikipedia'da bu oyuncu için doğrulanmış kupa kaydı bulunamadı.",transient:false}));
      return r.fulfill(J({available:false,trophies:[],message:'Kupa kaynağı (Wikipedia) şu anda yanıt vermedi; biraz sonra yeniden denenecek.',transient:true}));}
    if(/\/team-honours/.test(u)){urls.push('T:'+decodeURIComponent(u.split('?')[1]));return r.fulfill(J({available:true,url:'https://en.wikipedia.org/wiki/X',groups:[{group:'Domestic',items:[{title:'Süper Lig',count:26,years:[]}]}],runners:[{title:'Turkish Cup',count:6,years:['1980–81'],place:'runner-up'}]}));}
    return r.abort();});
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);
  const open=(name)=>pg.evaluate(async name=>{const w=ms=>new Promise(r=>setTimeout(r,ms));for(const f of ['loadPlayerWikiBio','loadPitchPlayerRecent'])window[f]=()=>{};
    showSheet();const j={bio:{'Doğum Tarihi':'19.02.1993'},player:{name},seasons:[]};cur={kind:'player',it:{name},tab:'ozet',f:'toplam',info:j,stats:j,infoLoaded:true,statsLoaded:true,wikiBioLoaded:true};renderPlayer();await w(400);
    const loadedBeforeTab=!!cur.playerAchievementsLoaded;const t0=performance.now();document.querySelector('#shBody [data-pt="basarilar"]').click();const ms=performance.now()-t0;await w(400);
    const secs=[...document.querySelectorAll('#shBody .player-history-section')].map(x=>x.innerText.replace(/\s+/g,' '));
    return {loadedBeforeTab,ms:Math.round(ms),secs,retry:!!document.querySelector('[data-player-achievement-retry]')};},name);
  const out={};
  out.ok=await open('Oyuncu A');out.url=urls[0];
  mode='down';out.cached=await open('Oyuncu A');out.cachedCalls=urls.filter(u=>/Oyuncu\+?.?A/.test(u)).length;
  out.down=await open('Oyuncu B');mode='none';
  out.afterRetry=await pg.evaluate(async()=>{document.querySelector('[data-player-achievement-retry]').click();await new Promise(r=>setTimeout(r,400));return document.querySelector('#shBody .player-history-section').innerText.replace(/\s+/g,' ');});
  out.team=await pg.evaluate(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms));showSheet();cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[]}};renderTeam();await w(300);
    const before=!!cur.wikiHonours;document.querySelector('#shBody [data-tt="basarilar"]').click();await w(400);return {before,text:document.querySelector('.team-summary-achievements').innerText.replace(/\s+/g,' ')};});
  out.overflow=await pg.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
