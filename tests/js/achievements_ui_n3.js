// Madde 3 (21 Ara): Başarılar sekmesi arayüzü — önceden yükleme, doğum tarihinin gönderilmesi, ikinciliklerin ayrı bölümü, dürüst mesaj,
// geçici hatada "Tekrar dene", cihaz önbelleğinden anında açılış. Ağ yok; Worker yanıtı taklit edilir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:360,height:800}});const pg=await ctx.newPage();
  const errors=[],urls=[];let mode='ok';pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
  const J=o=>({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(o)});
  await pg.route(/^https?:\/\//,r=>{const u=r.request().url();
    if(/\/tm-player-achievements/.test(u)){urls.push(decodeURIComponent(u.split('?')[1]));
      if(mode==='ok')return r.fulfill(J({available:true,source:'Wikipedia',sourceUrl:'https://en.wikipedia.org/wiki/Oyuncu_A',sourceDate:'2026-12-26',trophies:[{title:'Süper Lig',team:'Galatasaray',season:'2022–23, 2023–24',count:2,type:'',place:''},{title:'Turkish Cup',team:'Galatasaray',season:'2023–24',count:null,type:'İkinci',place:'runner-up'}]}));
      if(mode==='none')return r.fulfill(J({available:false,trophies:[],message:"Wikipedia'da bu oyuncu için doğrulanmış kupa kaydı bulunamadı.",transient:false}));
      return r.fulfill(J({available:false,trophies:[],message:'Kupa kaynağı (Wikipedia) şu anda yanıt vermedi; biraz sonra yeniden denenecek.',transient:true}));}
    if(/\/team-honours/.test(u)){urls.push('T:'+decodeURIComponent(u.split('?')[1]));return r.fulfill(J({available:true,url:'https://en.wikipedia.org/wiki/X',title:'Galatasaray S.K. (football)',date:'2026-12-26',groups:[{group:'Domestic',items:[{title:'Süper Lig',count:26,years:[]}]}],runners:[{title:'Turkish Cup',count:6,years:['1980–81'],place:'runner-up'}]}));}
    return r.abort();});
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);
  await pg.evaluate(()=>{window.__till=async f=>{for(let i=0;i<200&&!f();i++)await new Promise(r=>setTimeout(r,50));return !!f()}});   // sabit bekleme yok: beklenen sonuç gelene dek (en çok 10 sn)
  const open=(name)=>pg.evaluate(async name=>{const w=ms=>new Promise(r=>setTimeout(r,ms));for(const f of ['loadPlayerWikiBio','loadPitchPlayerRecent'])window[f]=()=>{};
    showSheet();const j={bio:{'Doğum Tarihi':'19.02.1993'},player:{name},seasons:[]};cur={kind:'player',it:{name},tab:'ozet',f:'toplam',info:j,stats:j,infoLoaded:true,statsLoaded:true,wikiBioLoaded:true};renderPlayer();await __till(()=>cur.playerAchievementsLoaded||cur.playerAchievementsError);
    const loadedBeforeTab=!!cur.playerAchievementsLoaded;const t0=performance.now();document.querySelector('#shBody [data-pt="basarilar"]').click();const ms=performance.now()-t0;await __till(()=>cur.tab==='basarilar'&&!document.querySelector('#shBody .ds-skm')&&!document.querySelector('.sk-tab-ghost'));await w(50);
    const secs=[...document.querySelectorAll('#shBody .ds-card')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    const src=document.querySelector('#shBody .ds-src');return {loadedBeforeTab,ms:Math.round(ms),secs,src:src?src.innerText.replace(/\s+/g,' ').trim():'',link:src&&src.querySelector('a')?src.querySelector('a').href:'',retry:!!document.querySelector('[data-player-achievement-retry]')};},name);
  const out={};
  out.ok=await open('Oyuncu A');out.url=urls[0];
  mode='down';out.cached=await open('Oyuncu A');out.cachedCalls=urls.filter(u=>/Oyuncu\+?.?A/.test(u)).length;
  out.down=await open('Oyuncu B');mode='none';
  out.afterRetry=await pg.evaluate(async()=>{document.querySelector('[data-player-achievement-retry]').click();await __till(()=>cur.playerAchievementsLoaded);await new Promise(r=>setTimeout(r,50));return document.querySelector('#shBody .ds-card').innerText.replace(/\s+/g,' ').trim();});
  out.team=await pg.evaluate(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms));showSheet();cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[]}};tkOldTake(cur);cur.teamDataLoaded=true;renderTeam();await __till(()=>cur.wikiHonours);
    const before=!!cur.wikiHonours;document.querySelector('#shBody [data-tt="basarilar"]').click();await __till(()=>document.querySelector('.team-summary-achievements'));return {before,text:document.querySelector('.team-summary-achievements').innerText.replace(/\s+/g,' ')};});
  out.overflow=await pg.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
