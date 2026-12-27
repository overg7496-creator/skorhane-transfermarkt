// Takım ekranı (26 Ara, madde 23, 17 ve 16): gerçek yanıtlarla (Galatasaray 2026/27, Türkiye) bütün sekmeler; koyu/açık, 360–430 px, Türkçe ve İngilizce; gerçek dokunuş.
// Çalıştırma: node team_screen.js <index.html'nin tam yolu> → son satırda JSON
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),zlib=require('zlib');
(async()=>{
  const F=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname,'../fixtures/team_screen/page.json.gz')))),b=await chromium.launch(),out={},NOW=new Date('2026-12-26T19:00:00Z');
  const PNG=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=','base64'),page=fs.readFileSync(process.argv[2],'utf8');
  const KEYS={gs:['t_15TWxO','tur.1','Galatasaray','Galatasaray'],tur:['t_3f7BVa','','Turkiye','Türkiye'],x:['t_yok','','Örnek SK','Örnek SK']};
  async function open(W,theme,lang,answer){
    const c=await b.newContext({viewport:{width:W,height:800},isMobile:true,hasTouch:true,serviceWorkers:'block',locale:'tr-TR',timezoneId:'Europe/Istanbul'}),p=await c.newPage(),R={errors:[],asked:{}};
    p.on('pageerror',e=>R.errors.push(String(e.message).slice(0,200)));await p.clock.setFixedTime(NOW);
    await p.addInitScript(([t,l])=>{localStorage.setItem('canliskor.theme',t);localStorage.setItem('canliskor.language',l)},[theme,lang]);
    await p.route('**/*',async r=>{const u=new URL(r.request().url()),J=(o,status=200)=>r.fulfill({status,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(o)});
      if(u.hostname==='app.test')return r.fulfill({status:200,contentType:'text/html; charset=utf-8',body:page});if(!/workers\.dev$/.test(u.hostname))return /\.(png|jpg|webp|svg)|combiner|wikimedia/.test(u.href)?r.fulfill({status:200,contentType:'image/png',body:PNG}):r.abort();
      const k=u.pathname+(u.searchParams.get('moves')?'+moves':'')+(u.pathname==='/pitch-team-standings'?':'+u.searchParams.get('code'):'');if(!/^\/(?:fixtures|league-logos|pitch-day-cards|client-error)/.test(k))R.asked[k]=(R.asked[k]||0)+1;const a=await answer(u,k,R.asked[k]);return a&&a.status?J(a.body||{error:'x'},a.status):J(a||{})});
    await p.goto('https://app.test/',{waitUntil:'domcontentloaded'});await p.evaluate(()=>{for(const s of ['#skAuth','#splash'])document.querySelector(s)?.remove()});
    // Beklenen sonuç gelene dek bekler (sabit süre yok): iskelet kalkmış, sekme geçişi bitmiş olmalı
    const calm=async(loading=false)=>{await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
      await p.waitForFunction(l=>{const q=document.querySelector('#shBody');return q&&q.querySelector('.px-head')&&!q.querySelector('.sk-tab-ghost')&&(l||!q.querySelector('.ds-skm,.tar-wait,.md-skel'))
        &&!document.getAnimations().some(a=>a.playState==='running'&&!(a instanceof CSSAnimation)&&a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('#shBody'))},loading,{timeout:20000})};
    const go=async(k)=>{await p.evaluate(k=>{showSheet();openTeam(JSON.stringify([...k,'','','','']))},KEYS[k])};
    const tab=async t=>{await p.locator('#shBody .team-reference-tabs [data-tt="'+t+'"]').evaluate(e=>e.click());await p.waitForFunction(t=>cur.tab===t,t);await calm()};
    const tap=async(sel,i=0)=>{await p.locator('#shBody '+sel).nth(i).tap();await calm()};
    const see=()=>p.evaluate(()=>{const q=document.querySelector('#shBody'),W=innerWidth,bad=[],small=[],wide=[],low=[];
      const w=document.createTreeWalker(q,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const t=n.nodeValue.trim(),e=n.parentElement;if(!t||!e||!e.getClientRects().length||e.closest('option'))continue;if(/undefined|NaN|\[object|\bnull\b/.test(t))bad.push(t.slice(0,60));if(e.closest('[aria-hidden]'))continue;const f=parseFloat(getComputedStyle(e).fontSize);if(f<11&&!e.closest('.md-sec,.md-list'))small.push(f+' '+t.slice(0,30));
        if(!e.closest('.stabs,.chips,.player-match-chips,.ds-strip,.tar-bars,.md-seg,.md-list,.md-sec')){const g=document.createRange();g.selectNodeContents(n);const x=g.getBoundingClientRect();if(x.right>W+1||x.left<-1)wide.push(t.slice(0,40));}}
      q.querySelectorAll('button,select,[role=tab],.m,.tk-fm').forEach(e=>{const r=e.getBoundingClientRect();if(r.width&&r.height&&r.height<43.5&&!e.closest('.md-sec,.md-list'))low.push(Math.round(r.height)+' '+(e.className||e.tagName)+' '+e.innerText.slice(0,20))});
      return {text:q.innerText.replace(/\s+/g,' ').trim(),bad,small,wide,low,flow:document.documentElement.scrollWidth>W||q.scrollWidth>q.clientWidth+1}});
    const lines=sel=>p.evaluate(sel=>[...document.querySelectorAll('#shBody '+sel)].map(e=>e.innerText.replace(/\s+/g,' ').trim()),sel);
    return {c,p,R,calm,go,tab,tap,see,lines};
  }
  const real=who=>(u,k)=>{const q=u.searchParams;
    if(u.pathname==='/team-screen')return who==='gs'?F.gs:F.tur;if(k==='/team-season+moves')return F.moves;if(u.pathname==='/team-season')return q.get('season')?F.now:F.list;if(u.pathname==='/team-honours')return who==='gs'?F.hon:{available:false};
    if(u.pathname==='/pitch-team-standings')return who==='gs'&&q.get('code')==='tur.1'?{...F.table,notice:'Sınama notu: kaynakta 2 maç eksik.'}:q.get('code')==='fifa.world'?F.world:{found:true,tables:[],rounds:[]};if(u.pathname==='/media')return who==='gs'?F.media:{available:false,items:[]};if(u.pathname==='/highlights')return who==='gs'?F.hl:{available:false,items:[]};return {}};
  async function walk(who,W,theme,lang){
    const D=who==='gs'&&W===430?{...F.gs,comps:F.gs.comps.map((c,i)=>i?c:{...c,P:c.P.map((p,k)=>k?p:p.map((v,j)=>j===10||j===11?null:v))})}:null; /* kartı bilinmeyen oyuncu */
    const S=await open(W,theme,lang,D?(u,k)=>u.pathname==='/team-screen'?D:real(who)(u,k):real(who)),{p,R}=S;await S.go(who);await S.calm();R.tabs={};R.first={...R.asked};
    R.names=await p.evaluate(()=>[...document.querySelectorAll('#shBody .team-reference-tabs [data-tt]')].map(e=>[e.dataset.tt,e.innerText.trim()]));
    for(const [t] of R.names){await S.tab(t);R.tabs[t]=await S.see();}
    await S.tab('ozet');R.head=(await S.lines('.px-head'))[0];R.next=(await S.lines('.tk-nx'))[0];R.table=await S.lines('.tk-tb .tk-r');R.mine=await S.lines('.tk-tb .tk-r.me');R.comps=await S.lines('.tk-cr');R.form=await S.lines('.tk-fm');R.hist=await p.evaluate(()=>{const l=[...document.querySelectorAll('#shBody .tar-bars [data-tarseason]')];return {n:l.length,c:l.filter(e=>e.querySelector('.c')||e.matches('.c')).length,last:l.at(-1).className+' '+(l.at(-1).getAttribute('aria-label')||l.at(-1).title)}}).catch(()=>null);
    R.sticky=await p.evaluate(async()=>{const s=document.querySelector('#sheet');s.scrollTop=700;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));const a=document.querySelector('#shBody .team-reference-tabs').getBoundingClientRect().top,o=[s.scrollTop>300,Math.round(a)];s.scrollTop=0;return o});
    await S.tab('maclar');R.fx={};for(const f of ['upcoming','recent','all']){if(await p.evaluate(f=>!document.querySelector('#shBody [data-team-mf="'+f+'"]').matches('.on'),f))await S.tap('[data-team-mf="'+f+'"]');R.fx[f]=[await p.locator('#shBody .m.ds-m,#shBody .ds-m.off').count(),(await S.lines('.tk-tot'))[0]||''];}
    if(await p.locator('#shBody [data-tc="0"]').count()){await S.tap('[data-tc="0"]');R.fx.league=[await p.locator('#shBody .m.ds-m').count(),(await S.lines('.tk-tot'))[0]||''];}
    // "Tümü" düğmesi listeyi açar; dokunulan düğmenin yerine gelen oyuncu satırı aynı dokunuşla açılmamalı
    await S.tab('liderler');const all=p.locator('#shBody .ls-all'),n0=await p.locator('#shBody .ls-row').count();R.best=await S.lines('.ls-card .ls-row');
    if(await all.count()){await all.first().scrollIntoViewIfNeeded();const box=await all.first().boundingBox();await p.touchscreen.tap(box.x+box.width/2,box.y+box.height/2);await S.calm();R.more=[await p.evaluate(()=>cur.kind+'/'+cur.tab),n0,await p.locator('#shBody .ls-row').count()];}
    await S.tab('istat');R.stat=await p.evaluate(()=>[...document.querySelectorAll('#shBody .tk-pc')].map(e=>[e.innerText.replace(/\s+/g,' ').trim(),e.matches('.hi')?'hi':e.matches('.lo')?'lo':'']));
    if(await p.locator('#shBody [data-tstat="player"]').count()){await S.tap('[data-tstat="player"]');R.players=await S.lines('.tk-pr:not(.hd)');R.playersSeen=await S.see();if(D){await S.tap('[data-tk-cols="disiplin"]');R.cards=await S.lines('.tk-pr');}}
    await S.tab('kadro');R.squad=await S.lines('.tk-m');
    await S.tab('puan');if(who==='tur')await S.tap('[data-stcomp="fifa.world"]');R.puan=[await p.locator('#shBody .ptb').count(),await S.lines('.ptb tr.me')];if(await p.locator('#shBody [data-tk-groups]').count()){await S.tap('[data-tk-groups]');R.puanAll=await p.locator('#shBody .ptb').count();R.groupsSeen=await S.see();}
    R.end=await p.evaluate(()=>cur.kind);await S.c.close();return R;
  }
  // Durumlar: ilk iki istek düşer, üçüncüsü gelir; sunucu "bekle" der; kaynakta hiç olmayan kulüp; bağlantı yok
  async function states(){
    const o={};let S=await open(360,'dark','tr',(u,k,n)=>u.pathname==='/team-screen'?n<2?{status:502}:F.gs:real('gs')(u,k));await S.go('gs');await S.calm(true);o.loading=await S.see();o.skel=await S.p.locator('#shBody .ds-skm').count();await S.p.waitForFunction(()=>document.querySelector('#shBody .tk-tb'),null,{timeout:20000});o.again=S.R.asked['/team-screen'];o.e1=S.R.errors;await S.c.close();
    S=await open(360,'light','tr',(u,k,n)=>u.pathname==='/team-screen'?n<3?{found:false,wait:true}:F.gs:real('gs')(u,k));await S.go('gs');await S.p.waitForFunction(()=>document.querySelector('#shBody .tk-tb'),null,{timeout:40000});o.wait=S.R.asked['/team-screen'];o.e2=S.R.errors;await S.c.close();
    S=await open(390,'dark','tr',u=>u.pathname==='/team-screen'?{found:false}:u.pathname==='/team'?{team:{id:'',name:'Örnek SK'},groups:[],fixtures:[]}:u.pathname==='/team-season'?{found:false,wait:false,years:[]}:u.pathname==='/team-honours'?{available:false}:{});await S.go('x');await S.calm();o.none={};for(const t of ['ozet','maclar','puan','istat','liderler','kadro','transfer','basarilar']){await S.tab(t);o.none[t]=await S.see();}o.e3=S.R.errors;await S.c.close();
    let up=false;S=await open(412,'light','tr',(u,k)=>up?real('gs')(u,k):{status:503});await S.go('gs');await S.p.waitForSelector('#shBody [data-team-retry]',{timeout:60000});await S.calm(true);o.down=await S.see();up=true;await S.p.locator('#shBody [data-team-retry]').first().tap();await S.p.waitForFunction(()=>document.querySelector('#shBody .tk-tb'),null,{timeout:20000});o.back=true;o.e4=S.R.errors;await S.c.close();return o;
  }
  const jobs=[['gs360',()=>walk('gs',360,'dark','tr')],['tur390',()=>walk('tur',390,'light','tr')],['gs430',()=>walk('gs',430,'light','tr')],['gsen',()=>walk('gs',390,'dark','en')],['turen',()=>walk('tur',360,'dark','en')],['states',states]].filter(j=>!process.argv[3]||process.argv[3].split(',').includes(j[0]));
  await Promise.all([0,1,2].map(async()=>{for(let j;j=jobs.shift();){try{out[j[0]]=await j[1]()}catch(e){out[j[0]]={fatal:String(e&&e.stack||e).slice(0,600)}}}}));
  console.log(JSON.stringify(out));await b.close();
})();
