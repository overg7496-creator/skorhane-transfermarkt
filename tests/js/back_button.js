// Android WebView geri tuşu benzetimi: onBackPressed(){ if(webView.canGoBack()) goBack(); else finish(); }
const {chromium}=require('playwright');const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});const errs=[];pg.on('pageerror',e=>errs.push(String(e)));
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
  if(u.includes('/ig-feed'))return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify({posts:[{id:'1',account:'a',name:'A',type:'VIDEO',product:'REELS',time:new Date().toISOString(),image:'',video:'',permalink:'https://www.instagram.com/reel/X/',album:[],caption:'c',likes:1,comments:1}],failed:[]})});
  return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'})});
await pg.goto('file://'+file);await pg.addStyleTag({content:'#splash{display:none!important}'});await pg.waitForTimeout(900);
await pg.evaluate(()=>{try{window.SKAUTH.closeAuthModal()}catch(_){}});
let exited=false;
const press=async()=>{const can=await pg.evaluate(()=>navigation.canGoBack);if(!can){exited=true;return 'EXIT'}await pg.evaluate(()=>history.back());await pg.waitForTimeout(350);return 'back'};
const st=()=>pg.evaluate(()=>({sheet:sheetOpen,kind:cur&&cur.kind,drawer:drawerOpen,ai:!document.getElementById('skAiOverlay').hidden,disc:!!(window.SKDISCOVER&&SKDISCOVER.isOpen()),viewer:!!document.querySelector('.rvw'),games:document.body.classList.contains('sg-open'),mod:!!document.querySelector('.sk-ai-module-overlay'),auth:SKAUTH.isAuthOpen()}));
const R={};
// 1) Lig → (kaydır) → oyuncu → geri: lig ve kaydırma korunur → geri: ana ekran
await pg.evaluate(()=>{openLeague('Süper Lig','tur.1')});await pg.waitForTimeout(500);
await pg.addStyleTag({content:'#shBody{min-height:4000px!important}'});await pg.evaluate(()=>{document.getElementById('sheet').scrollTop=900});await pg.waitForTimeout(150);
await pg.evaluate(()=>{const prev=cur;openPlayer({name:'Victor Osimhen',team:'Galatasaray',pos:'CF',tm:'401923'});if(cur&&!cur.prev)cur.prev=prev});await pg.waitForTimeout(400);
R.playerOpen=(await st()).kind;
await press();R.afterBack1=await st();R.scroll=await pg.evaluate(()=>{const sh=document.getElementById('sheet');return {saved:cur&&cur._scroll,now:sh.scrollTop,max:sh.scrollHeight-sh.clientHeight}});
await press();R.afterBack2=await st();
// 2) Menü
await pg.evaluate(()=>openDrawer());await pg.waitForTimeout(200);await press();R.drawerClosed=!(await st()).drawer;
// 3) AI + modül penceresi
await pg.evaluate(()=>document.getElementById('skAiMatchOpen').click());await pg.waitForTimeout(400);
await pg.evaluate(()=>document.querySelector('[data-sk-ai-module="tactics"]').click());await pg.waitForTimeout(300);
const a0=await st();await press();const a1=await st();await press();const a2=await st();R.ai={opened:a0.ai&&a0.mod,firstBackClosesModuleOnly:!a1.mod&&a1.ai,secondBackClosesAi:!a2.ai};
// 4) Keşfet → Reels görüntüleyici
await pg.evaluate(()=>SKDISCOVER.open());await pg.waitForTimeout(500);
await pg.evaluate(()=>{document.querySelector('[data-kd-tab="reels"]').click()});await pg.waitForTimeout(200);
await pg.evaluate(()=>{const r=document.querySelector('[data-kd-reel]');r&&r.click()});await pg.waitForTimeout(300);
const k0=await st();await press();const k1=await st();await press();const k2=await st();R.kesfet={opened:k0.disc&&k0.viewer,firstBackClosesViewer:!k1.viewer&&k1.disc,secondBackClosesKesfet:!k2.disc};
// 5) Arayüz ← ile kapatıp sonra sistem geri: fazladan girdi kalmamalı (tek basışta çıkış uyarısı gelmeli, uygulama kapanmamalı)
await pg.evaluate(()=>{openLeague('Süper Lig','tur.1')});await pg.waitForTimeout(300);await pg.evaluate(()=>document.getElementById('shBack').click());await pg.waitForTimeout(200);
// 6) Oyunlar
await pg.evaluate(()=>SKGAMES.open());await pg.waitForTimeout(200);await press();R.gamesClosed=!(await st()).games;
// 7) Giriş penceresi
await pg.evaluate(()=>SKAUTH.openLogin());await pg.waitForTimeout(200);await press();R.authClosed=!(await st()).auth;
// 8) Ana ekran: 1. basış uyarı (kapanmaz), 2. basış çıkış
const h1=await press();R.home1={result:h1,exited};const h2=await press();R.home2={result:h2,exited};
// 9) Uyarıdan sonra 2,6 sn beklenirse koruma geri gelir, tek basış kapatmaz
exited=false;await pg.goto('file://'+file);await pg.waitForTimeout(700);await pg.evaluate(()=>{try{window.SKAUTH.closeAuthModal()}catch(_){}});
await press();await pg.waitForTimeout(2700);const w=await press();R.afterTimeout={result:w,exited};
R.errors=errs.slice(0,3);
console.log(JSON.stringify(R));await b.close()})();
