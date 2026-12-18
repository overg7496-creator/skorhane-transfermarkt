// GERÇEK VERİ: oyuncu profili açılış süresi ve istek dökümü (ilk ve ikinci açılış) + Kariyer metin/bayrak kontrolü.
// Masaüstü Chromium 412 px; gerçek Android değil. Süreler GitHub Actions makinesinden (ABD) ölçülür.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:412,height:900}});const pg=await ctx.newPage();
  const reqs=[];pg.on('requestfinished',async r=>{const u=r.url();if(!/workers\.dev/.test(u))return;const t=r.timing();reqs.push({u:u.replace(/^https:\/\/[^/]+/,'').split('?')[0],q:u.split('?')[1]||'',ms:Math.round(t.responseEnd),at:Date.now()})});
  await pg.goto('file://'+file);await pg.waitForTimeout(3000);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn))return Date.now()-s;await pg.waitForTimeout(100);}return null;};
  const players=[['Victor Osimhen','401923','Galatasaray'],['Harry Kane','132098','Bayern Munich'],['Arda Güler','861410','Real Madrid'],['Kerem Aktürkoğlu','410158','Fenerbahçe'],['Kylian Mbappé','342229','Real Madrid'],['Lamine Yamal','937958','Barcelona'],['Mauro Icardi','68863','Galatasaray'],['Edin Džeko','29081','Fenerbahçe'],['Ciro Immobile','105521','Beşiktaş'],['Erling Haaland','418560','Manchester City']];
  const out=[];
  for(const pass of ['first','second']){
    for(const [name,tm,team] of players){
      reqs.length=0;const t0=Date.now();
      await pg.evaluate(p=>{showSheet();openPlayer(p)},{name,tm,team});
      const head=await waitFor(()=>{const b=document.getElementById('shBody');return !!(b&&b.querySelector('.player-hero,.phero,.ph,.player-head,.pinfo'))&&!/yükleniyor/i.test((b.querySelector('.pinfo')||b).innerText.slice(0,80))},30000);
      const info=await waitFor(()=>!!(cur&&cur.info),30000);
      const full=await waitFor(()=>!!(cur&&cur.info&&!cur.profilePending&&(cur.pitchRecentEnrichmentAttempted||cur.pitchRecentError)),30000);
      await pg.waitForTimeout(800);
      const r={pass,name,headMs:head,infoMs:info,fullMs:full,nReq:reqs.length,dup:Object.entries(reqs.reduce((a,x)=>{const k=x.u+'?'+x.q;a[k]=(a[k]||0)+1;return a},{})).filter(([,n])=>n>1).map(([k,n])=>k.slice(0,80)+' x'+n),slow:reqs.filter(x=>x.ms>1500).map(x=>x.u+' '+x.ms+'ms')};
      if(pass==='first'&&['Victor Osimhen','Harry Kane','Arda Güler'].includes(name)){
        await pg.evaluate(()=>{const el=document.querySelector('[data-pt="kariyer"]');if(el)el.click()});await pg.waitForTimeout(4000);
        await pg.evaluate(()=>{const el=document.querySelector('[data-career-mode="milli"]');if(el)el.click()});await pg.waitForTimeout(800);
        r.kariyer=await pg.evaluate(()=>{const t=(document.getElementById('shBody').innerText||'');return {syncText:/PitchAPI maç verisiyle|Transfermarkt kaydı daha güncel|bu alanlar boş bırakıldı/.test(t),flags:document.querySelectorAll('#shBody .career-nat-flag').length}});
      }
      out.push(r);await pg.evaluate(()=>hideSheet());await pg.waitForTimeout(300);
    }
  }
  console.log(JSON.stringify(out));await b.close();
})();
