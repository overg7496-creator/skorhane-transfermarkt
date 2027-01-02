// Madde 3.d (21 Ara): ortak sekme bileşeni (SKTabs) bütün ekranlarda: dokunarak geçişte eski içerik kayarak çıkar, gösterge çizgisi
// etkin sekmeye gider, etkin sekme görünür alana kaydırılır; yatay parmak hareketi sonraki/önceki sekmeye geçer; dikey hareket ve
// eşik altı hareket sekme değiştirmez; sol kenardan başlayan hareket (sistem geri hareketi) yok sayılır; hareketi azalt açıkken
// animasyon yapılmaz. Simülasyon (ağ yok), masaüstü Chromium dokunmatik bağlam; gerçek Android değildir.
const {chromium}=require('playwright');
(async()=>{
  const width=+(process.argv[3]||360);
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width,height:800},hasTouch:true,isMobile:true});const pg=await ctx.newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(700);
  const out=await pg.evaluate(async()=>{
    const wait=ms=>new Promise(r=>setTimeout(r,ms));
    for(const f of ['loadPlayerInfo','loadPlayerStats','loadPlayerAchievements','loadPlayerWikiBio','loadTeam','loadLeague','loadHub','loadPlayerTransfers','loadPlayerInjuries'])if(typeof window[f]==='function')window[f]=()=>{};
    const screens={
      player:()=>{showSheet();const j={bio:{'Doğum Tarihi':'1993-02-19'},seasons:[],achievements:[]};cur={kind:'player',it:{name:'Mauro Icardi'},tab:'ozet',f:'toplam',info:j,stats:j,infoLoaded:true,statsLoaded:true,playerAchievementsLoaded:true,wikiBioLoaded:true};renderPlayer();return '#shBody .player-reference-tabs';},
      coach:()=>{showSheet();const j={role:'coach',bio:{},coach:[],honours:{available:true,groups:[]}};cur={kind:'player',it:{name:'Okan Buruk',role:'coach'},tab:'profil',f:'toplam',info:j,stats:j,infoLoaded:true,statsLoaded:true};renderPlayer();return '#shBody .player-reference-tabs';},
      team:()=>{showSheet();cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[]}};renderTeam();return '#shBody .team-reference-tabs';},
      league:()=>{showSheet();cur={kind:'league',name:'Süper Lig',code:'tur.1',tab:'ozet',season:2026,seasons:[],data:{name:'Süper Lig',country:'Turkey',season:'2026/27',fixtures:[],tables:[]},pitchFixturesLoaded:true,leagueHistoryLoaded:true,tmLeagueAchievementsLoaded:true,pitchStandingsLoaded:true};renderLeague();return '#shBody .league-main-tabs';},
      hubRecords:()=>{const fake=()=>({available:true,asOf:'2026-12-01',url:'',rows:Array.from({length:30},(_,i)=>({rank:i+1,player:'Oyuncu '+(i+1),extra:'Forward',country:'Portekiz',total:900-i,span:'2001–present'}))});window.loadHubData=v=>{if(v&&v.page==='records'&&!v.data){v.recKey=v.recKey||'goals';v.data=fake();renderHub();}};hideSheet();openHub('records');return '#shBody .sw-bar';},
      hubUefa:()=>{window.loadHubData=()=>{};hideSheet();openHub('uefa');cur.data={available:true,asOf:'2026-12-01',associations:Array.from({length:30},(_,i)=>({rank:i+1,name:'Turkey',total:50-i,seasons:[{season:'2026–27',value:5}]})),clubs:Array.from({length:30},(_,i)=>({rank:i+1,name:'Galatasaray',country:'Turkey',total:80-i,seasons:[{season:'2026–27',value:5}]}))};renderHub();return '#shBody .sw-bar';},
      search:()=>{hideSheet();openSearch();return '#pst';},
    };
    // Geçiş animasyonu eklendi mi? Yavaş makinede 40 ms sonra animasyon bitmiş olabilir; bu yüzden eklenme anı izlenir.
    const watchGhost=()=>{let seen=false;const o=new MutationObserver(l=>{for(const m of l)for(const n of m.addedNodes)if(n.classList&&n.classList.contains('sk-tab-ghost'))seen=true;});o.observe(document.body,{childList:true,subtree:true});return async()=>{for(let k=0;k<40&&!seen;k++){seen=!!document.querySelector('.sk-tab-ghost');if(!seen)await wait(25)}o.disconnect();return seen;};};
    const res={};
    const tabState=sel=>{const bar=document.querySelector(sel);if(!bar)return null;const l=SKTabs.items(bar);return {n:l.length,i:l.findIndex(SKTabs.active),label:(l.find(SKTabs.active)||{}).textContent};};
    for(const [name,open] of Object.entries(screens)){
      const r={};try{
        const sel=open();await wait(150);
        let bar=document.querySelector(sel);if(!bar){res[name]={missing:true};continue;}
        r.start=tabState(sel);
        // 1) dokunarak geçiş (ikinci sekme)
        const ghost=watchGhost();SKTabs.items(bar)[1].click();await wait(40);
        r.ghostDuringTap=await ghost();
        await wait(450);r.afterTap=tabState(sel);r.ghostLeft=!!document.querySelector('.sk-tab-ghost');
        bar=document.querySelector(sel);const ink=bar.querySelector('.sk-tab-ink'),on=SKTabs.items(bar).find(SKTabs.active);
        r.ink=!!ink&&Math.abs(parseFloat((ink.style.transform.match(/-?[\d.]+/)||[0])[0])-on.offsetLeft)<2;
        r.activeVisible=on.offsetLeft+on.offsetWidth<=bar.scrollLeft+bar.clientWidth+2&&on.offsetLeft>=bar.scrollLeft-2;
        // 2) parmakla sola kaydırma → sonraki sekme
        const target=()=>{if(sel==='#pst')return document.querySelector('#psr .ds-hd')||document.querySelector('#psr');let n=document.querySelector(sel).nextElementSibling;while(n&&(n.classList.contains('sk-tab-ghost')||!n.getBoundingClientRect().height))n=n.nextElementSibling;return n||document.querySelector(sel).parentElement;};
        const touch=(el,type,x,y)=>{const t=new Touch({identifier:1,target:el,clientX:x,clientY:y});el.dispatchEvent(new TouchEvent(type,{touches:type==='touchend'?[]:[t],changedTouches:[t],bubbles:true,cancelable:true}))};
        const swipe=(x0,x1,y0,y1,el)=>{el=el||target();touch(el,'touchstart',x0,y0);const n=10;for(let k=1;k<=n;k++)touch(el,'touchmove',x0+(x1-x0)*k/n,y0+(y1-y0)*k/n);touch(el,'touchend',x1,y1);};
        const W=innerWidth,Y=Math.min(innerHeight-60,(target().getBoundingClientRect().top+10)|0);r.y=Y;
        swipe(W*0.8,W*0.25,Y,Y+3);await wait(450);r.afterSwipeLeft=tabState(sel);
        swipe(W*0.25,W*0.85,Y,Y+3);await wait(450);r.afterSwipeRight=tabState(sel);
        swipe(W*0.5,W*0.52,Y+200>innerHeight-10?Y:Y+200,Y,);await wait(300);r.afterVertical=tabState(sel);
        swipe(W*0.5,W*0.5-24,Y,Y);await wait(300);r.afterSmall=tabState(sel);
        swipe(8,W*0.8,Y,Y);await wait(300);r.afterEdge=tabState(sel);
        r.overflow=document.documentElement.scrollWidth>innerWidth+1;
      }catch(e){r.err=String(e&&e.message||e).slice(0,200)}
      res[name]=r;
    }
    // Alt sekmeler: takım Maçlar (yarışma çipleri + Yaklaşan/Sonuçlar/Tümü). İç çubuğun sonuna gelince kaydırma ana sekmeye geçer.
    {const r={};try{
      const mk=(id,d,st,h,a)=>({fixture:{id,date:d,status:{short:st}},league:{name:'Süper Lig'},teams:{home:{id:1,name:'Galatasaray'},away:{id:2,name:'Rakip '+id}},goals:{home:h,away:a}});
      const ms=[mk(1,'2026-11-01T17:00:00Z','FT',2,0),mk(2,'2026-11-08T17:00:00Z','FT',1,1),mk(3,'2027-01-10T17:00:00Z','NS',null,null)];
      showSheet();cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'maclar',comp:-1,teamMatchFilter:'upcoming',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[{name:'Süper Lig',matches:ms},{name:'Türkiye Kupası',matches:[{...mk(4,'2026-12-16T17:00:00Z','FT',1,0),league:{name:'Türkiye Kupası'}}]}]}};tkOldTake(cur);cur.teamDataLoaded=true;renderTeam();await wait(120);
      const chips=document.querySelector('#shBody [data-tc]').parentElement;r.chipsBar=SKTabs.isBar(chips);
      const ghost=watchGhost();SKTabs.items(chips)[1].click();await wait(40);r.chipGhost=await ghost();await wait(400);r.chipAfter=cur.comp;
      document.querySelector('#shBody [data-tc="-1"]').click();await wait(400);
      const list=()=>{const f=document.querySelector('#shBody [data-team-mf]').parentElement;let n=f.nextElementSibling;while(n&&n.classList.contains('sk-tab-ghost'))n=n.nextElementSibling;return n||f;};
      const touch=(el,type,x,y)=>{const t=new Touch({identifier:1,target:el,clientX:x,clientY:y});el.dispatchEvent(new TouchEvent(type,{touches:type==='touchend'?[]:[t],changedTouches:[t],bubbles:true,cancelable:true}))};
      const swipeL=()=>{const el=list(),Y=Math.min(innerHeight-40,(el.getBoundingClientRect().top+20)|0),W=innerWidth;touch(el,'touchstart',W*0.8,Y);for(let k=1;k<=10;k++)touch(el,'touchmove',W*0.8-(W*0.55)*k/10,Y+1);touch(el,'touchend',W*0.25,Y+1);};
      const seq=[cur.teamMatchFilter+'/'+cur.tab];
      for(let k=0;k<3;k++){swipeL();await wait(450);seq.push((cur.teamMatchFilter||'')+'/'+cur.tab);}
      r.seq=seq.join(' > ');
    }catch(e){r.err=String(e&&e.message||e).slice(0,200)}
    res.nested=r;}
    // Kare ölçümü: geçiş sırasında requestAnimationFrame aralıkları (masaüstü Chromium; cihaz ölçümü değildir).
    {const r={};try{
      showSheet();cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[]}};renderTeam();await wait(150);
      const gaps=[];let last=performance.now(),run=true;const tick=t=>{gaps.push(t-last);last=t;if(run)requestAnimationFrame(tick)};requestAnimationFrame(tick);
      SKTabs.items(document.querySelector('#shBody .team-reference-tabs'))[1].click();await wait(320);run=false;
      gaps.shift();r.frames=gaps.length;r.maxGap=Math.round(Math.max(...gaps));r.avgGap=+(gaps.reduce((a,b)=>a+b,0)/gaps.length).toFixed(1);
    }catch(e){r.err=String(e&&e.message||e).slice(0,200)}
    res.fps=r;}
    // Hareketi azalt: animasyon/kopya yok, sekme yine değişir.
    {const r={};try{
      const mm=window.matchMedia;window.matchMedia=q=>/reduced-motion/.test(q)?{matches:true,addListener(){},removeListener(){}}:mm.call(window,q);
      showSheet();cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[]}};renderTeam();await wait(120);
      SKTabs.items(document.querySelector('#shBody .team-reference-tabs'))[2].click();await wait(30);r.ghost=!!document.querySelector('.sk-tab-ghost');r.tab=cur.tab;
      window.matchMedia=mm;
    }catch(e){r.err=String(e&&e.message||e).slice(0,200)}
    res.reduced=r;}
    return res;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
