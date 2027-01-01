// P1-5: 10 oyun — her oyunun kendi teması, ortak bitiş ekranı (kazandın/kaybettin/berabere), "Tekrar oyna", geri tuşu
// (oyun → lobi → salon → kapanış), geçersiz hamle uyarısı ve 360/412 px taşma kontrolü. Yapay zekâya karşı rastgele geçerli
// hamlelerle uçtan uca oynanır. Masaüstü Chromium (çevrimdışı); gerçek Android cihaz testi değildir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const result={widths:{},sealedInvalid:null,errors:[]};
  await Promise.all([360,412].map(async width=>{
    const pg=await b.newPage({viewport:{width,height:800}});const errors=[];
    pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
    pg.on('console',m=>{if(m.type()==='error'&&!/net::ERR|Failed to load resource|fetch/i.test(m.text()))errors.push('console: '+m.text().slice(0,160))});
    await pg.route(/^https?:\/\//,r=>r.abort());
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();window.SKGAMES.open();});
    await pg.waitForTimeout(200);
    const ids=await pg.evaluate(()=>[...document.querySelectorAll('#skGames .sg-card[data-game]')].map(x=>x.dataset.game));
    const out=[];
    for(const id of ids){
      const e0=errors.length;
      await pg.evaluate(()=>window.SKGAMES.back&&document.body.classList.contains('sg-open')&&document.querySelector('#skGames .sg-grid')?0:null);
      await pg.evaluate(()=>{if(!document.body.classList.contains('sg-open'))window.SKGAMES.open();const h=document.querySelector('#skGames .sg-end [data-g="hub"]');if(h)h.click();});
      await pg.evaluate(id=>{const c=document.querySelector('#skGames .sg-card[data-game="'+id+'"]');if(c)c.click();},id);
      await pg.waitForTimeout(80);
      const lobby=await pg.evaluate(()=>({howto:!!document.querySelector('#skGames .sg-howto'),theme:document.getElementById('skGames').className}));
      await pg.evaluate(id=>{const c=document.querySelector('#skGames [data-mode="ai"][data-game="'+id+'"]');if(c)c.click();},id);
      let ended=false,overflow=false,stuck=0,last='';
      for(let k=0;k<1500&&!ended;k++){
        await pg.waitForTimeout(50);
        const st=await pg.evaluate(()=>{const r=document.getElementById('skGames');const end=r.querySelector('.sg-end[data-outcome]');
          const btns=[...r.querySelectorAll('button:not([disabled]):not(.sg-back)')].filter(x=>!x.dataset.g&&!x.dataset.mode&&x.offsetParent!==null);
          return {end:end?end.dataset.outcome:'',n:btns.length,sig:r.innerHTML.length+':'+r.innerText.slice(0,160),ov:document.documentElement.scrollWidth>window.innerWidth+1||r.scrollWidth>r.clientWidth+1}});
        overflow=overflow||st.ov;
        if(st.end){ended=st.end;break}
        if(st.sig===last)stuck++;else stuck=0;last=st.sig;
        if(st.n)await pg.evaluate(()=>{const r=document.getElementById('skGames');const btns=[...r.querySelectorAll('button:not([disabled]):not(.sg-back)')].filter(x=>!x.dataset.g&&!x.dataset.mode&&x.offsetParent!==null);const inp=r.querySelector('#sgBid');if(inp){inp.value=String(Math.max(0,Math.min(Number(inp.max)||0,Math.round(Math.random()*20))));}btns[Math.floor(Math.random()*btns.length)].click();});
        if(stuck>120)break;
      }
      const theme=await pg.evaluate(()=>document.getElementById('skGames').className);
      // Tekrar oyna: yeni oyun başlar, bitiş ekranı kalkar, tema korunur
      const again=await pg.evaluate(()=>{const a=document.querySelector('#skGames .sg-end [data-g="again"]');if(!a)return false;a.click();return !document.querySelector('#skGames .sg-end')&&!!document.querySelector('#skGames .sg-vs')});
      // Geri: oyun → lobi → salon
      const back1=await pg.evaluate(()=>{window.SKGAMES.back();return !!document.querySelector('#skGames .sg-howto')});
      const back2=await pg.evaluate(()=>{window.SKGAMES.back();return !!document.querySelector('#skGames .sg-grid')&&document.getElementById('skGames').className===''});
      out.push({id,lobbyHowto:lobby.howto,lobbyTheme:lobby.theme==='sg-t-'+id,theme:theme==='sg-t-'+id,ended,again,back1,back2,overflow,newErrors:errors.slice(e0)});
    }
    // Salonda geri → oyunlar kapanır
    const closed=await pg.evaluate(()=>{window.SKGAMES.back();return !document.body.classList.contains('sg-open')});
    if(width===360){
      // Geçersiz hamle: kapalı zarfta negatif / bütçe üstü / boş teklif gönderilmez, neden yazılır
      await pg.evaluate(()=>{window.SKGAMES.open();document.querySelector('#skGames .sg-card[data-game="sealed"]').click();document.querySelector('#skGames [data-mode="ai"][data-game="sealed"]').click();});
      await pg.waitForSelector('#skGames #sgBid');
      const tryBid=async v=>pg.evaluate(v=>{const i=document.getElementById('sgBid');i.value=v;document.querySelector('#skGames [data-bid]').click();return {err:(document.getElementById('sgBidErr')||{}).textContent||'',still:!!document.getElementById('sgBid')}},v);
      result.sealedInvalid={neg:await tryBid('-5'),over:await tryBid('9999'),empty:await tryBid(''),frac:await tryBid('2.5'),ok:await tryBid('10')};
    }
    result.widths[width]={games:out,closed};result.errors.push(...errors);
    await pg.close();
  }));
  console.log(JSON.stringify(result));await b.close();
})();
