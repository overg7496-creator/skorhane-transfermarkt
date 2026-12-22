// Görev 2: 10 oyunun yapay zekâya karşı uçtan uca oynanışı (masaüstü Chromium 360 px, çevrimdışı). Her oyunda rastgele geçerli
// hamlelerle oyun sonuna gidilir; hata, takılma, taşma ve "tekrar oyna/oyunlara dön" akışı ölçülür. Gerçek cihaz testi değildir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch(),HALF=2,rows=[];
  // Oyunlar iki sayfaya bölünür ve aynı anda oynanır; her oyun yine bir kez oynanır.
  await Promise.all(Array.from({length:HALF},async(_,part)=>{
  const pg=await b.newPage({viewport:{width:360,height:780}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();window.SKGAMES.open();});
  await pg.waitForTimeout(300);
  const ids=await pg.evaluate(()=>[...document.querySelectorAll('#skGames .sg-card[data-game]')].map(x=>x.dataset.game));
  for(const [n,id] of ids.entries()){
    if(n%HALF!==part)continue;
    const e0=errors.length;
    await pg.evaluate(id=>{document.querySelector('#skGames [data-g="hub"]')?.click();},id);
    await pg.evaluate(id=>{const c=document.querySelector('#skGames .sg-card[data-game="'+id+'"]');if(c)c.click();},id);
    await pg.waitForTimeout(150);
    await pg.evaluate(id=>{const c=document.querySelector('#skGames [data-mode="ai"][data-game="'+id+'"]');if(c)c.click();},id);
    let ended=false,clicks=0,stuck=0,overflow=false,lastHTML='';
    for(let k=0;k<1500&&!ended;k++){
      await pg.waitForTimeout(60);
      const st=await pg.evaluate(()=>{const r=document.getElementById('skGames');const t=r?r.innerText:'';const html=r?r.innerHTML.length+':'+t.slice(0,200):'';
        const end=/kazandı|Berabere|Oyun bitti|Maç berabere|Oyunlara dön/.test(t)&&!!r.querySelector('[data-g="hub"]:not(.sg-back)');
        const btns=[...r.querySelectorAll('button:not([disabled]):not(.sg-back), [data-pick]:not([disabled]), [data-act]')].filter(x=>!x.dataset.g&&!x.dataset.mode&&x.offsetParent!==null);
        return {end,n:btns.length,html,ov:document.documentElement.scrollWidth>window.innerWidth+1||(r&&r.scrollWidth>r.clientWidth+1)}});
      overflow=overflow||st.ov;
      if(st.end){ended=true;break}
      if(st.html===lastHTML)stuck++;else stuck=0;lastHTML=st.html;
      if(st.n){await pg.evaluate(()=>{const r=document.getElementById('skGames');const btns=[...r.querySelectorAll('button:not([disabled]):not(.sg-back), [data-pick]:not([disabled]), [data-act]')].filter(x=>!x.dataset.g&&!x.dataset.mode&&x.offsetParent!==null);const inp=r.querySelector('input[type=number],input[type=range]');if(inp){inp.value=String(Math.max(1,Number(inp.min||1)));inp.dispatchEvent(new Event('input',{bubbles:true}));}btns[Math.floor(Math.random()*btns.length)].click();});clicks++;}
      if(stuck>80)break;
    }
    const endText=await pg.evaluate(()=>(document.getElementById('skGames')||{}).innerText.replace(/\s+/g,' ').slice(-140));
    rows.push({n,id,ended,clicks,stuck:stuck>80,overflow,newErrors:errors.slice(e0),endText});
  }
  }));
  console.log(JSON.stringify(rows.sort((x,y)=>x.n-y.n)));await b.close();
})();
