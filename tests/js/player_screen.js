// Oyuncu ve teknik direktör ekranı (26 Ara, madde 17 ve 23): gerçek yanıtlarla (Franculino, Luis Enrique) bütün sekmeler; koyu/açık, 360–430 px, Türkçe ve İngilizce.
// Çalıştırma: node player_screen.js <index.html'nin tam yolu> → son satırda JSON
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
(async()=>{
  const F=JSON.parse(fs.readFileSync(path.join(__dirname,'../fixtures/player_screen.json'),'utf8')),b=await chromium.launch(),out={};
  const J=o=>({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(o)});
  async function run(who,W,theme,lang){
    const c=await b.newContext({viewport:{width:W,height:800}}),p=await c.newPage(),errors=[],asked={};p.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
    await p.addInitScript(([t,l])=>{localStorage.setItem('canliskor.theme',t);localStorage.setItem('canliskor.language',l)},[theme,lang]);
    await c.route(/^https?:\/\//,r=>{const u=new URL(r.request().url()),a=F[who].answers[u.pathname];if(!a)return r.abort();asked[u.pathname]=(asked[u.pathname]||0)+1;return r.fulfill(J(a))});
    // Beklenen sonuç gelene dek bekler (sabit süre yok); iskelet kalkmış, sekme geçişi bitmiş olmalı. Geçiş, dokunuştan sonraki ilk karede başlar: önce iki kare beklenir.
    const calm=async()=>{await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
      await p.waitForFunction(()=>{const q=document.querySelector('#shBody');return q&&q.querySelector('.px-head')&&!q.querySelector('.sk-tab-ghost')&&!q.querySelector('.ds-skm')
        &&!document.getAnimations().some(a=>a.playState==='running'&&!(a instanceof CSSAnimation)&&a.effect&&a.effect.target&&a.effect.target.closest&&a.effect.target.closest('#shBody'))},null,{timeout:20000})};
    await p.goto('file://'+process.argv[2]);await p.evaluate(()=>{for(const s of ['#skAuth','#splash'])document.querySelector(s)?.remove()});await p.evaluate(it=>{showSheet();openPlayer(it)},F[who].it);await calm();
    const see=()=>p.evaluate(()=>{const q=document.querySelector('#shBody'),W=innerWidth,bad=[],small=[],wide=[];
      const w=document.createTreeWalker(q,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const t=n.nodeValue.trim(),e=n.parentElement;if(!t||!e||!e.getClientRects().length)continue;if(/undefined|NaN|\[object|\bnull\b/.test(t))bad.push(t.slice(0,60));const f=parseFloat(getComputedStyle(e).fontSize);if(f<11)small.push(f+' '+t.slice(0,30));
        if(!e.closest('.stabs,.chips,.player-match-chips,.ds-strip,.px-form')){const g=document.createRange();g.selectNodeContents(n);const x=g.getBoundingClientRect();if(x.right>W+1||x.left<-1)wide.push(t.slice(0,40));}}
      const L=[];q.querySelectorAll('[aria-label],[title]').forEach(e=>{for(const a of ['aria-label','title'])if(e.getAttribute(a))L.push(e.getAttribute(a))});
      return {text:q.innerText.replace(/\s+/g,' ').trim(),bad,small,wide,labels:L,cards:q.querySelectorAll('.ds-card').length,flow:document.documentElement.scrollWidth>W||q.scrollWidth>q.clientWidth+1}});
    const tabs=await p.evaluate(()=>[...document.querySelectorAll('#shBody .player-reference-tabs [data-pt]')].map(e=>e.dataset.pt)),R={tabs:{},asked,errors};
    for(const t of tabs){
      await p.evaluate(t=>document.querySelector('#shBody .player-reference-tabs [data-pt="'+t+'"]').click(),t);await p.waitForFunction(t=>cur.tab===t,t);await calm();
      await p.evaluate(()=>document.querySelectorAll('#shBody details').forEach(d=>{d.open=true}));R.tabs[t]=await see();
      if(t==='kariyer'&&who==='player')for(const m of ['milli','toplam']){await p.evaluate(m=>document.querySelector('#shBody [data-career-mode="'+m+'"]').click(),m);await p.waitForFunction(m=>document.querySelector('#shBody [data-career-mode="'+m+'"]').matches('.on,[aria-selected="true"],[aria-pressed="true"]'),m);await calm();R.tabs[t+'-'+m]=await see();}
    }
    // Sekme çubuğu aşağı kaydırınca üstte sabit kalır
    await p.evaluate(()=>document.querySelector('#shBody .player-reference-tabs [data-pt]').click());await calm();
    R.sticky=await p.evaluate(async()=>{const s=document.querySelector('#sheet');s.scrollTop=700;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));const a=document.querySelector('#shBody .player-reference-tabs').getBoundingClientRect().top;return [s.scrollTop>300,Math.round(a)]});
    R.touch=await p.evaluate(()=>[...document.querySelectorAll('#shBody .player-reference-tabs [data-pt],#shBody .px-acts button')].map(e=>Math.round(e.getBoundingClientRect().height)));
    if(who==='coach'){R.fav=await p.evaluate(()=>{document.querySelector('#shBody [data-player-fav]').click();return readPlayerFavorites().map(x=>[x.name,x.role||'',x.wiki||''])});}
    await c.close();return R;
  }
  const jobs=[['tr360','player',360,'dark','tr'],['tr430','player',430,'light','tr'],['en390','player',390,'dark','en'],['td360','coach',360,'light','tr'],['td412','coach',412,'dark','tr'],['tden','coach',390,'light','en']];
  await Promise.all([0,1].map(async k=>{for(let i=k;i<jobs.length;i+=2){const [n,...a]=jobs[i];try{out[n]=await run(...a)}catch(e){out[n]={fatal:String(e&&e.message||e).slice(0,300)}}}}));
  console.log(JSON.stringify(out));await b.close();
})();
