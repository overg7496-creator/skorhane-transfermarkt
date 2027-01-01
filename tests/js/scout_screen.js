// Madde 7 (22 Ara): Keşif Merkezi'nin bütün düğmeleri tarayıcıda (390 px) denenir. Her değişiklik TEK istek ve doğru adres üretir; depo
// dolarken sade mesaj çıkar ve dolunca kaybolur; bağlantı hatası kendiliğinden yeniden denenir; saklanan sonuç bağlantısız açılır.
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:390,height:844}});const pg=await ctx.newPage();const errs=[],nav=[];pg.on('pageerror',e=>errs.push(e.message));
// 22 Ara CI: sayfa test ortasında bir kez yeniden yüklendi (uygulamada yeniden yükleyen kod yok). Tekrarlarsa nereye ve ne zaman gidildiği görünsün.
const t0=Date.now();pg.on('framenavigated',f=>{if(f===pg.mainFrame())nav.push([Date.now()-t0,f.url().slice(-80)])});pg.on('crash',()=>nav.push([Date.now()-t0,'sayfa çöktü']));process.on('unhandledRejection',e=>{console.error(String(e&&e.stack||e)+'\ngezinmeler: '+JSON.stringify(nav));process.exit(1)});
const calls=[];let state='ready',fail=0;
const mk=u=>{const q=u.searchParams,codes=q.get('codes')==='all'?['tur.1','eng.1','esp.1']:q.get('codes').split(','),off=Number(q.get('offset')||0),total=120;
 const rows=Array.from({length:Math.min(50,total-off)},(_,i)=>({rank:off+i+1,id:'p_'+(off+i),name:'Oyuncu '+(off+i),code:codes[i%codes.length],team:'Takım',teams:['Takım'],teamLogo:'',value:q.get('per')==='p90'?0.91:90-off-i,apps:10,pos:'CB',age:24,marketValue:2e6,photo:'',tmId:''}));
 const busy=state==='fill';
 return {year:+q.get('season'),metric:q.get('metric'),per:q.get('per')||'total',total,pool:300,offset:off,limit:50,rows,coverage:{leagues:codes.length,ready:busy?0:codes.length,filling:busy?codes.length:0,waiting:0,empty:0,unavailable:0,completed:300,stored:busy?100:300,missing:busy?200:0,noStats:0},leagues:codes.map(c=>({code:c,state:busy?'filling':'ready',completed:100,stored:busy?33:100,noStats:0,players:40})),updatedAt:new Date().toISOString()}};
await pg.route('**/*',r=>{const s=r.request().url();if(s.startsWith('file:')||s.startsWith('data:'))return r.continue();const u=new URL(s);const h={'access-control-allow-origin':'*'};
 if(u.pathname==='/pitch-scout'){calls.push(u.search);if(fail>0){fail--;return r.fulfill({status:502,headers:h,contentType:'application/json',body:'{"error":"x"}'})}return r.fulfill({status:200,contentType:'application/json',headers:h,body:JSON.stringify(mk(u))})}
 return r.fulfill({status:200,contentType:'application/json',headers:h,body:'{}'})});
await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove()});
const out={};const last=()=>calls[calls.length-1],count=()=>calls.length;const wait=ms=>pg.waitForTimeout(ms);
// 1 Oca CI: yüklü makinede arama kutusunun isteği 800 ms içinde çıkmadı (0 istek sayıldı). Sabit süre yerine istek ve çizim beklenir; ardından ikinci istek çıkmadığını görmek için kısa süre durulur.
const sent=async(from,quiet=400)=>{for(let i=0;i<200&&(count()<=from||await pg.evaluate(()=>!!(cur&&cur.loading)));i++)await wait(50);await wait(quiet)};
await pg.evaluate(()=>openScouting());await sent(0);out.open=[count(),last()];out.rows=await pg.evaluate(()=>document.querySelectorAll('.scx-row').length);
{const c=count();await pg.click('[data-scout-show-more]');await sent(c,200)}out.more=[last(),await pg.evaluate(()=>document.querySelectorAll('.scx-row').length),await pg.evaluate(()=>document.querySelector('[data-scout-show-more]')&&document.querySelector('[data-scout-show-more]').textContent)];
await pg.click('[data-scout-group="hucum"]');await wait(100);let n=count();await pg.click('[data-scout-metric-chip="goals"]');await sent(n,300);out.metric=[count()-n,last(),await pg.evaluate(()=>document.querySelector('.scx-val').textContent)];
n=count();await pg.click('[data-scout-per="p90"]');await sent(n,300);out.per=[count()-n,last(),await pg.evaluate(()=>document.querySelector('.scx-val').textContent)];
await pg.click('[data-scx-dd="pos"]>summary');await wait(100);n=count();await pg.click('[data-scout-position="CB"]');await pg.click('[data-scout-position="LB"]');await sent(n,600);out.pos=[count()-n,last()];
await pg.click('[data-scx-dd="lg"]>summary');await wait(100);n=count();await pg.click('[data-scout-preset="big5"]');await sent(n,300);out.big5=[count()-n,last(),await pg.evaluate(()=>document.querySelector('.scx-lgsplit').textContent.slice(0,60))];
n=count();await pg.click('.sc-lglist [data-scout-lg="tur.1"]');await pg.click('.sc-lglist [data-scout-lg="ned.1"]');await sent(n,700);out.leagues=[count()-n,last()];
n=count();await pg.fill('[data-scout-query]','osi');await sent(n,600);out.query=[count()-n,last()];n=count();await pg.fill('[data-scout-query]','');await sent(n,600);
n=count();await pg.selectOption('[data-scout-filter="season"]','2023');await sent(n,300);out.season=[count()-n,last()];
// doldurma mesajı
state='fill';await pg.click('[data-scout-preset="tur"]');await wait(300);out.fillText=await pg.evaluate(()=>{const e=document.querySelector('.scx-fill');return e&&e.textContent});out.timerSet=await pg.evaluate(()=>!!cur.timer);
// 23 Ara CI (PR #228 ve #236): eski Chromium, sayfadaki sözü DevTools üzerinden beklerken "Execution context was destroyed" verdi; gezinme yoktu. Beklenen artık söz değil, ekrandaki sonuç.
state='ready';await pg.evaluate(()=>{loadScouting(cur,{silent:true})});for(let i=0;i<50;i++){out.fillGone=await pg.evaluate(()=>!document.querySelector('.scx-fill')&&!document.querySelector('.scx-note.warn'));if(out.fillGone)break;await wait(200)}
out.noTimer=await pg.evaluate(()=>{const c=cur.coverage;return c.filling+c.waiting===0});
// gerçekten eksik veri: yalnız o zaman uyarı
out.warn=await pg.evaluate(()=>{const keep=cur.leagueState;cur.leagueState=new Map([['tur.1',{code:'tur.1',state:'ready',completed:100,stored:80,noStats:20,players:5}],['lva.1',{code:'lva.1',state:'noseason',completed:0,stored:0,noStats:0,players:0}]]);renderScouting();const t=[...document.querySelectorAll('.scx-note.warn')].map(e=>e.textContent);cur.leagueState=keep;renderScouting();return t});
// hata: iki kez 502, üçüncüde başarı
fail=2;n=count();await pg.evaluate(()=>{cur.rows=[];cur.season=2022;loadScouting(cur)});await wait(8500);out.retry=[count()-n,await pg.evaluate(()=>[cur.error,cur.rows.length])];
// yanıt hiç gelmezse (iptale de uymayan bağlantı): istek süresi dolunca bırakılır, ortak istek listesinde kalmaz, ekran yeniden sorup açılır
out.guard=await pg.evaluate(async()=>{const realFetch=window.fetch,realSet=window.setTimeout;let lost=0,asked=0;window.fetch=(u,o)=>{if(String(u).includes('/pitch-scout')){asked++;if(!lost){lost++;return new Promise(()=>{})}}return realFetch(u,o)};window.setTimeout=(f,ms,...a)=>realSet(f,ms===30000?500:ms,...a);
 cur.season=2021;loadScouting(cur);await new Promise(r=>realSet(r,300));const stuck=[cur.loading,skInflight.size];await new Promise(r=>realSet(r,2700));window.fetch=realFetch;window.setTimeout=realSet;return [lost,asked,stuck,cur.loading,cur.stale,cur.error,cur.rows.length,skInflight.size]});
// çevrimdışı: saklanan sonuç anında açılır
fail=99;await pg.evaluate(()=>openScouting());await wait(400);out.offline=await pg.evaluate(()=>[cur.rows.length,document.querySelectorAll('.scx-row').length,cur.error]);
out.errs=errs;out.text=await pg.evaluate(()=>/PitchAPI isteği|[Tt]arama|[Kk]ısmi|sağlayıcı eşleşmesi|undefined|NaN|\[object/.test(document.querySelector('#shBody').textContent));
console.log(JSON.stringify(out));await b.close();})();
