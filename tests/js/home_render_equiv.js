// Hız (19 Ara): ana sayfa render() lig bilgisini çağrı başına bir kez hesaplıyor ve listeyi parça parça ekliyor.
// Bu test 19 Aralık'ın gerçek fikstür listesiyle (ağ kapalı, saat sabit) her sekmede şunları doğrular:
//  - parça parça eklenen listenin son hâli, aynı bölümlerin tek seferde yazılmış hâliyle birebir aynı;
//  - lig bölümlerinin sırası, eski (belleksiz) sıralama koduyla hesaplanan sırayla aynı;
//  - ilk boyama yalnız ilk ekranı doldurur, liste bitince aria-busy kalkar; araya giren başka bir yazım eski parçaları iptal eder.
// Çıktıdaki hash'ler aynı betiği eski HTML'e karşı çalıştırıp karşılaştırmak için de kullanılır.
const {chromium}=require('playwright');const fs=require('fs'),zlib=require('zlib'),path=require('path'),crypto=require('crypto');
(async()=>{
  const rows=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname,'..','fixtures','fixtures_day_2026-12-19.json.gz'))).toString());
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:390,height:844}});// Ağ kapalı; görseller 1×1 saydam PNG ile yanıtlanır (açılmayan lig amblemi listeden kaldırıldığı için hash zamana bağlı olmasın).
  const PX=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==','base64');
  await pg.route(/^https?:\/\//,r=>r.request().resourceType()==='image'?r.fulfill({status:200,contentType:'image/png',body:PX}):r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.clock.setFixedTime(new Date('2026-12-19T20:00:00+03:00'));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(800);
  const tabs=['all','live','done','soon','fav'];const out={tabs:{}};
  await pg.evaluate(input=>{state.date=new Date('2026-12-19T12:00:00+03:00');state.data=dedupe(JSON.parse(JSON.stringify(input)));state.loading=false;state.cacheFallback=false;state.prev={};window.scrollTo(0,0);},rows);
  for(const k of tabs){
    const r=await pg.evaluate(async k=>{
      state.tab=k;state.prev={};
      const t0=performance.now();render();const syncMs=performance.now()-t0;
      const el=document.querySelector('#list');
      const firstRows=el.querySelectorAll('.m').length,busy=el.hasAttribute('aria-busy');
      while(el.hasAttribute('aria-busy'))await new Promise(r=>setTimeout(r,5));
      const finalHTML=el.innerHTML;
      // Eski (belleksiz) bölüm sırası: 19 Aralık öncesi render() sıralama kodu.
      const ms=filtered(),groups={};
      const lgKey=L=>{const t=lgT(L);return (t.country||'')+'|'+t.name};
      const lgOf=arr=>(arr.find(m=>m.league.code)||arr[0]).league;
      ms.forEach(m=>{const kk=lgKey(m.league);(groups[kk]=groups[kk]||[]).push(m)});
      const firstKick=kk=>Math.min(...groups[kk].map(m=>Date.parse(m.fixture&&m.fixture.date)||Infinity));
      const orderOf={};for(const kk of Object.keys(groups))orderOf[kk]=homeLeagueOrder(lgOf(groups[kk]));
      const keys=Object.keys(groups).sort((a,c)=>{
        const fa=isFavLeagueKey(a)?0:1,fb=isFavLeagueKey(c)?0:1;if(fa!==fb)return fa-fb;
        const oa=orderOf[a],ob=orderOf[c];if(oa!==ob)return oa-ob;
        const A=lgOf(groups[a]),B=lgOf(groups[c]),ra=rank(A),rb=rank(B);if(ra!==rb)return ra-rb;
        {const d=firstKick(a)-firstKick(c);if(d)return d;}
        const ta=lgT(A),tb=lgT(B);return ((ta.country||'~')+ta.name).localeCompare((tb.country||'~')+tb.name,'tr');
      });
      const domKeys=[...el.querySelectorAll('[data-lgstar]')].map(x=>x.getAttribute('data-lgstar'));
      // Tek seferde yazılmış hâl (kaydırılmış sayfa yolu): aynı HTML olmalı.
      let syncHTML=null;
      if(typeof setHomeListSections==='function'){
        const keepY=Object.getOwnPropertyDescriptor(window,'scrollY');
        Object.defineProperty(window,'scrollY',{configurable:true,get:()=>5000});
        state.prev={};render();syncHTML=el.innerHTML;
        if(keepY)Object.defineProperty(window,'scrollY',keepY);else delete window.scrollY;
        // İptal: parça ekleme sürerken başka bir yazım gelirse eski parçalar eklenmez.
        state.prev={};render();homeListReset().innerHTML='<div class="empty">x</div>';
        await new Promise(r=>setTimeout(r,400));
        var cancelled=el.innerHTML==='<div class="empty">x</div>'&&!el.hasAttribute('aria-busy');
      }
      return {rows:el.querySelectorAll('.m').length||(new DOMParser().parseFromString(finalHTML,'text/html').querySelectorAll('.m').length),sections:keys.length,firstRows,busy,syncMs:Math.round(syncMs),
        orderSame:JSON.stringify(domKeys)===JSON.stringify(keys),domSections:domKeys.length,finalHTML,syncSame:syncHTML==null?null:syncHTML===finalHTML,cancelled:syncHTML==null?null:cancelled};
    },k);
    // Kaynak bağlantısı (2 Oca 2027) listenin sonundadır; karşılaştırma lig bölümleri üzerinden yapılır.
    r.foot=(r.finalHTML.match(/<p class="ss-foot">.*?<\/p>$/)||[''])[0];r.finalHTML=r.finalHTML.slice(0,r.finalHTML.length-r.foot.length);
    r.hash=crypto.createHash('sha1').update(r.finalHTML).digest('hex').slice(0,16);r.len=r.finalHTML.length;if(process.env.SKH_DUMP)fs.writeFileSync(process.env.SKH_DUMP+'_'+k+'.html',r.finalHTML);delete r.finalHTML;
    out.tabs[k]=r;
  }
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
