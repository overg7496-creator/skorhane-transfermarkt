// Madde 7: maç sekmeleri yatay animasyonla geçer; skor başlığı hareket etmez; parmakla kaydırma sekme değiştirir; dikey
// kaydırma sekme değiştirmez. Simülasyon (ağ yok), masaüstü Chromium dokunmatik bağlam; gerçek Android değildir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true});const pg=await ctx.newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(700);
  const out=await pg.evaluate(async()=>{
    const m={fixture:{id:'t1',date:'2026-12-14T17:00:00Z',status:{short:'FT'},venue:{}},league:{id:'tur.1',code:'tur.1',name:'Süper Lig',country:'Türkiye'},teams:{home:{id:'1',name:'Galatasaray'},away:{id:'2',name:'Fenerbahçe'}},goals:{home:2,away:1},events:[],lineups:[],statistics:[]};
    showSheet();cur={kind:'match',id:'t1',tab:'ozet',data:m,base:m,matchCacheHydrated:false,matchStatsAttempted:true,h2hLoaded:true,iddaaLoaded:true,matchStErr:'x'};
    window.loadMatchStatistics=()=>{};window.loadMatchH2H=()=>{};window.loadIddaaOdds=()=>{};window.loadMatchStandings=()=>{};
    renderMatch();
    const head=document.querySelector('#shBody .sb-row');const headTop=head.getBoundingClientRect().top;
    const r={};
    document.querySelector('#shBody [data-mt="kadro"]').click();
    await new Promise(r=>setTimeout(r,60));
    r.ghostDuring=!!document.querySelector('#shBody .match-tab-ghost');
    r.paneMoving=getComputedStyle(document.querySelector('#shBody .match-tab-pane')).transform!=='none';
    await new Promise(r=>setTimeout(r,450));
    r.tabAfterTap=cur.tab;r.ghostAfter=!!document.querySelector('#shBody .match-tab-ghost');
    r.headSameNode=document.querySelector('#shBody .sb-row')===head;r.headMoved=Math.abs(document.querySelector('#shBody .sb-row').getBoundingClientRect().top-headTop)>1;
    const ink=document.querySelector('#shBody .match-tab-ink'),on=document.querySelector('#shBody [data-mt].on');
    r.inkOnActive=Math.abs(parseFloat(ink.style.transform.replace(/[^0-9.\-]/g,''))-on.offsetLeft)<2;
    // Dokunmatik kaydırma: sola kaydır → sonraki sekme (İstatistik)
    const vp=document.querySelector('#shBody .match-tab-pane');
    const touch=(type,x,y)=>{const t=new Touch({identifier:1,target:vp,clientX:x,clientY:y});vp.dispatchEvent(new TouchEvent(type,{touches:type==='touchend'?[]:[t],changedTouches:[t],bubbles:true,cancelable:true}))};
    touch('touchstart',300,400);for(let x=290;x>=120;x-=20)touch('touchmove',x,404);touch('touchend',120,404);
    await new Promise(r=>setTimeout(r,450));r.afterSwipeLeft=cur.tab;
    touch('touchstart',100,400);for(let x=110;x<=300;x+=20)touch('touchmove',x,402);touch('touchend',300,402);
    await new Promise(r=>setTimeout(r,450));r.afterSwipeRight=cur.tab;
    // Dikey hareket sekme değiştirmemeli
    touch('touchstart',200,500);for(let y=490;y>=250;y-=20)touch('touchmove',205,y);touch('touchend',205,250);
    await new Promise(r=>setTimeout(r,300));r.afterVertical=cur.tab;
    // Kısa yatay hareket (eşik altı) sekmeyi değiştirmez
    touch('touchstart',200,400);touch('touchmove',185,401);touch('touchmove',170,401);touch('touchend',170,401);
    await new Promise(r=>setTimeout(r,300));r.afterSmall=cur.tab;
    r.overflow=document.documentElement.scrollWidth>window.innerWidth+1;
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
