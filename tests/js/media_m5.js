// Madde 5 (20 Ara): Medya ekranı (yatay lig kartları, Medya|Özetler, büyük video kartı: süre/tarih/başlık), lig ve takım ekranında
// Medya ve Özetler sekmeleri. Ağ sahte; masaüstü Chromium 360/390/412/430 px, açık ve koyu tema — gerçek Android testi değildir.
const {chromium}=require('playwright');
const shotDir=process.argv[3]||'';
(async()=>{
  const b=await chromium.launch();const res={};
  for(const theme of ['dark','light'])for(const width of [360,390,412,430]){
    const pg=await b.newPage({viewport:{width,height:820}});await pg.emulateMedia({reducedMotion:'reduce'});/* sekme geçişinin kısa ömürlü içerik kopyası sayıma girmesin */await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
    await pg.evaluate(t=>{const a=document.getElementById('skAuth');if(a)a.remove();try{localStorage.clear()}catch(_){}document.body.classList.toggle('light',t==='light')},theme);
    const out=await pg.evaluate(async()=>{
      const r={};const calls=[];const wait=ms=>new Promise(x=>setTimeout(x,ms));
      const iso=h=>new Date(Date.now()-h*3600e3).toISOString();
      const BC={broadcaster:'beIN SPORTS',league:'Trendyol Süper Lig',channels:[{id:'UCPe9vNjHF1kEExT5kHwc7aw',name:'beIN SPORTS Türkiye',url:'https://www.youtube.com/@beINSPORTSTurkiye'}],rights:'https://www.hurriyet.com.tr/x',rightsNote:'TFF duyurusu (Hürriyet)',verified:'2026-12-20'};
      const hl=[['v0000000001','Galatasaray - Alanyaspor - Highlights/Özet | Trendyol Süper Lig - 2026/27',2,581],['v0000000002','Kasımpaşa - Fenerbahçe | 17. Hafta MAÇ ÖZETİ | Trendyol Süper Lig - 2026/27',20,3723],['v0000000003','Beşiktaş - Trabzonspor | 17. Hafta MAÇ ÖZETİ | Trendyol Süper Lig - 2026/27',30,612],['v0000000004','Göztepe - Samsunspor | 17. Hafta MAÇ ÖZETİ | Trendyol Süper Lig - 2026/27',200,0]];
      let slow=false;
      window.api=async(path)=>{calls.push(path);if(slow)await wait(400);
        if(path.startsWith('/highlights?')){
          const q=new URLSearchParams(path.split('?')[1]);
          if(q.get('code')==='uefa.champions')return {available:false,items:[],message:'Türkiye yayıncısının özetleri bulunamadı.',reason:'no-matching-video',...BC,broadcaster:'TRT',league:'UEFA Şampiyonlar Ligi'};
          if(q.get('code')==='ned.1')return {available:false,items:[],message:'Türkiye yayıncısının özetleri bulunamadı.',reason:'no-verified-broadcaster'};
          let items=hl.map(([id,title,h,d],i)=>({id,title,published:iso(h),channel:'beIN SPORTS Türkiye',thumb:'',embeddable:i!==3,duration:d}));
          if(q.get('team'))items=items.filter(x=>x.title.includes(q.get('team')));
          return {available:true,items,...BC};
        }
        if(path.startsWith('/media?'))return {available:true,via:'verified',channelSource:'tff.org resmî sosyal medya listesi (Süper Lig)',latest:iso(3),items:[{id:'m0000000001',title:'Haftanın golleri — Trendyol Süper Lig 17. Hafta',published:iso(3),channel:'Trendyol Süper Lig',thumb:'',embeddable:true,duration:245}]};
        return {items:[],groups:[]};};
      // Hub Medya
      openHub('media');await wait(120);
      let body=document.getElementById('shBody');
      r.hubTitle=document.getElementById('shTitle').textContent;
      r.leagueCards=body.querySelectorAll('[data-hub-media]').length;
      r.leagueCardPics=body.querySelectorAll('[data-hub-media] .sk-lgw').length;
      r.leagueStripScrolls=(()=>{const s=body.querySelector('[data-hub-media]').parentElement;return s.scrollWidth>s.clientWidth&&getComputedStyle(s).overflowX==='auto';})();
      r.selected=(body.querySelector('[data-hub-media].on')||{}).innerText||'';
      r.modes=[...body.querySelectorAll('[data-md-mode]')].map(x=>x.innerText+(x.classList.contains('on')?'*':''));
      r.firstCall=calls.find(c=>c.startsWith('/media?'))||'';
      r.mediaCard=(body.querySelector('.md-card')||{}).innerText||'';
      r.durBadge=(body.querySelector('.md-dur')||{}).innerText||'';
      body.querySelector('[data-md-mode="ozet"]').click();await wait(120);body=document.getElementById('shBody');
      r.ozetCall=calls.find(c=>c.startsWith('/highlights?'))||'';
      r.ozetCards=body.querySelectorAll('.md-card').length;
      r.ozetDur=[...body.querySelectorAll('.md-dur')].map(x=>x.innerText);
      r.bc=(body.querySelector('.md-bc')||{}).innerText||'';
      r.teamChips=[...body.querySelectorAll('[data-md-team]')].map(x=>x.innerText);
      const fb=[...body.querySelectorAll('[data-md-team]')].find(x=>x.innerText==='Fenerbahçe');if(fb)fb.click();await wait(60);body=document.getElementById('shBody');
      r.afterTeam=[...body.querySelectorAll('.md-card b')].map(x=>x.innerText);
      r.ytOnly=(body.querySelector('a.hub-video')||{}).href||'';
      const thumbRect=(body.querySelector('.md-thumb')||document.body).getBoundingClientRect();r.thumbW=Math.round(thumbRect.width);r.thumbRatio=+(thumbRect.width/thumbRect.height).toFixed(2);
      const tapTargets=[...body.querySelectorAll('[data-md-mode],[data-hub-media]')].map(x=>x.getBoundingClientRect()).filter(x=>x.height<40||x.width<40).length;r.smallTargets=tapTargets;
      r.overflow=document.documentElement.scrollWidth>document.documentElement.clientWidth+1||[...body.querySelectorAll('.md-card,.md-bc,.ds-seg')].some(x=>x.getBoundingClientRect().right>document.documentElement.clientWidth+1);
      // Oynatıcı
      body.querySelector('[data-md-team=""]').click();await wait(40);document.querySelector('#shBody button.hub-video').click();await wait(60);
      const modal=document.getElementById('hubVideoModal');
      r.modal={src:(modal.querySelector('iframe')||{}).src||'',fs:!!modal.querySelector('iframe[allowfullscreen]'),full:!!modal.querySelector('[data-hub-video-full]'),open:/YouTube'da aç/.test(modal.innerText)};
      modal.remove();
      // Doğrulanmış yayıncı yok / özet yok
      document.querySelector('[data-hub-media="uefa.champions"]').click();await wait(80);
      r.ucl=(document.querySelector('#shBody .md-empty,#shBody .ds-empty')||{}).innerText||'';r.uclBc=(document.querySelector('#shBody .md-bc')||{}).innerText||'';
      document.querySelector('[data-hub-media="ned.1"]').click();await wait(80);
      r.ned=(document.querySelector('#shBody .md-empty,#shBody .ds-empty')||{}).innerText||'';
      // Takım kartı (hub) → yalnız o takım
      document.querySelector('[data-hub-media="team:Galatasaray|tur.1"]').click();await wait(80);
      r.hubTeamCall=calls.filter(c=>c.startsWith('/highlights?')).pop();
      // Yükleniyor iskeleti
      slow=true;document.querySelector('[data-hub-media="eng.1"]').click();await wait(30);
      r.skeleton=document.querySelectorAll('#shBody .md-skel').length;r.skelText=/yükleniyor/i.test(document.querySelector('#shBody .md-grid').innerText);await wait(500);slow=false;
      // Geri tuşu
      r.backBeforeClose=typeof goPrev==='function';
      hideSheet();
      // Lig ekranı sekmeleri
      showSheet();cur={kind:'league',name:'Süper Lig',code:'tur.1',tab:'medya',season:2026,seasons:[],data:{name:'Süper Lig',country:'Turkey',season:'2026/27',fixtures:[],tables:[]},pitchFixturesLoaded:true,leagueHistoryLoaded:true,tmLeagueAchievementsLoaded:true,pitchStandingsLoaded:true};
      renderLeague();await wait(100);
      r.leagueTabs=[...document.querySelectorAll('#shBody [data-ltab]')].map(x=>x.innerText);
      r.leagueMedia=document.querySelectorAll('#shBody .md-card').length;
      document.querySelector('#shBody [data-ltab="ozetler"]').click();await wait(100);
      r.leagueOzetCall=calls.filter(c=>c.startsWith('/highlights?')).pop();r.leagueOzet=document.querySelectorAll('#shBody .md-card').length;
      r.leagueOverflow=document.documentElement.scrollWidth>document.documentElement.clientWidth+1;
      // Takım ekranı Özetler
      cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[]}};
      teamTab('ozetler');await wait(120);
      r.teamTabs=[...document.querySelectorAll('#shBody [data-tt]')].map(x=>x.innerText.trim());
      r.teamOzetCall=calls.filter(c=>c.startsWith('/highlights?')).pop();
      r.teamOzet=[...document.querySelectorAll('#shBody .md-card b')].map(x=>x.innerText);
      r.teamChipsHidden=document.querySelectorAll('#shBody [data-md-team]').length===0;
      r.teamOverflow=document.documentElement.scrollWidth>document.documentElement.clientWidth+1;
      return r;});
    if(shotDir&&(width===360||width===430)){
      await pg.evaluate(()=>{hideSheet();openHub('media');});await pg.waitForTimeout(150);
      await pg.evaluate(()=>{document.querySelector('[data-md-mode="ozet"]').click();});await pg.waitForTimeout(150);
      await pg.screenshot({path:shotDir+'/m5-hub-ozet-'+theme+'-'+width+'.png'});
      await pg.evaluate(()=>{document.querySelector('[data-md-mode="medya"]').click();});await pg.waitForTimeout(150);
      await pg.screenshot({path:shotDir+'/m5-hub-medya-'+theme+'-'+width+'.png'});
    }
    out.errors=errors;res[theme+width]=out;await pg.close();
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
