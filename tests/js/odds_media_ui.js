// Madde 36-37, 40-45 (19 Ara): oran ekranında yedek sağlayıcı kaynak notu, yalnız dolu grup sekmeleri, kota mesajı ve
// yenilenme zamanı; takım sayfası "Medya" sekmesi (gömülemeyen video YouTube'a bağlanır). Ağ sahte, masaüstü Chromium
// 360/430 px — gerçek Android cihaz testi değildir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const res={};
  for(const width of [360,430]){
    const pg=await b.newPage({viewport:{width,height:800}});await pg.emulateMedia({reducedMotion:'reduce'});/* sekme geçişinin kısa ömürlü içerik kopyası sayıma girmesin */await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();try{localStorage.clear()}catch(_){}});
    const out=await pg.evaluate(async()=>{
      const r={};const calls=[];const wait=ms=>new Promise(x=>setTimeout(x,ms));let mode='intl';
      window.api=async(path)=>{calls.push(path);
        if(path.startsWith('/iddaa-odds?')){
          if(mode==='intl')return {source:'international',provider:'dino.markets',available:true,markets:[
            {id:'moneyline_3way',name:'Maç Sonucu (1-X-2)',type:'1x2',period:'fulltime',details:'Kaynak: Pinnacle',outcomes:[{id:'1',label:'1',odd:1.8},{id:'X',label:'X',odd:3.6},{id:'2',label:'2',odd:4.5}]},
            {id:'total:2.5',name:'Toplam Gol Alt/Üst 2.5',type:'over/under',period:'fulltime',outcomes:[{id:'over:2.5',label:'Üst 2.5',odd:1.9},{id:'under:2.5',label:'Alt 2.5',odd:1.95}]},
            {id:'spread:1',name:'Handikap (Asya)',type:'handicap',period:'fulltime',outcomes:[{id:'home:-1',label:'Ev -1',odd:2.1},{id:'away:1',label:'Deplasman +1',odd:1.75}]}],
            bookmakerNote:'Bu pazarlar İddaa\'dan değil, dino.markets üzerinden uluslararası bahis şirketlerinden alındı.'};
          return {source:'iddaa',provider:'OddsPapi',available:false,quotaLimited:true,retryAt:'2027-01-01T00:00:00.000Z',markets:[],message:'Oran sağlayıcısının aylık ücretsiz kotası doldu (240/250).',fallbackTried:[{provider:'dino.markets',error:'dino.markets aylık ücretsiz kredisi doldu.'}]};
        }
        if(path.startsWith('/media?'))return {available:true,via:'verified',channelSource:'Wikidata resmî kanal kaydı (P2397)',latest:'2026-12-18T20:00:00Z',items:[
          {id:'AAAAAAAAAAA',title:'Maç özeti — çok uzun bir başlık örneği ki satıra sığmasın diye yazıldı',published:'2026-12-18T20:00:00Z',channel:'Galatasaray',thumb:'',embeddable:true},
          {id:'BBBBBBBBBBB',title:'Basın toplantısı',published:'2026-12-17T20:00:00Z',channel:'Galatasaray',thumb:'',embeddable:false}]};
        return {items:[],groups:[]};};
      const raw={fixture:{id:77,date:'2026-12-20T17:00:00Z',status:{short:'NS'}},league:{code:'tur.1',name:'Süper Lig'},teams:{home:{name:'Galatasaray'},away:{name:'Fenerbahçe'}}};
      await openOddsPicker(raw);await wait(150);
      const root=document.getElementById('iddaaPicker');
      r.oddsCall=calls.find(c=>c.startsWith('/iddaa-odds?'))||'';
      r.tabs=[...root.querySelectorAll('[data-iddaa-tab]')].map(x=>x.innerText.trim());
      r.source=(root.querySelector('.iddaa-picker-source')||{}).innerText||'';
      r.head=(root.querySelector('.odds-picker-head small')||{}).innerText||'';
      r.markets=root.querySelectorAll('.iddaa-picker-market').length;
      root.querySelector('[data-iddaa-tab="handicap"]').click();await wait(80);
      r.handicapMarkets=[...root.querySelectorAll('.iddaa-picker-market h4')].map(x=>x.innerText);
      r.oddsShown=/1[.,]8|4[.,]5/.test(root.querySelector('.iddaa-picker-scroll').innerText);
      r.pickerOverflow=root.scrollWidth>document.documentElement.clientWidth+1||document.documentElement.scrollWidth>document.documentElement.clientWidth+1;
      closeOddsPicker();
      mode='quota';await openOddsPicker({...raw,fixture:{...raw.fixture,id:78},teams:{home:{name:'Beşiktaş'},away:{name:'Trabzonspor'}}});await wait(150);
      const t=document.getElementById('iddaaPicker').querySelector('.iddaa-picker-scroll').innerText;
      r.quota={title:/Oran kotası doldu/.test(t),retry:/Kota yenilenme zamanı: 1 Ocak/.test(t),tried:/Yedek kaynaklar: dino\.markets/.test(t)};
      closeOddsPicker();
      // Takım sayfası Medya sekmesi
      showSheet();cur={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet',season:2026,data:{team:{id:1,name:'Galatasaray',country:'Turkey'},groups:[]}};
      teamTab('medya');await wait(200);
      const body=document.getElementById('shBody');
      r.teamTabs=[...body.querySelectorAll('[data-tt]')].map(x=>x.innerText.trim());
      r.mediaCall=calls.find(c=>c.startsWith('/media?'))||'';
      r.videoButtons=body.querySelectorAll('button.hub-video[data-hub-video]').length;
      const link=body.querySelector('a.hub-video');r.ytLink=link?link.getAttribute('href'):'';
      r.note=(body.querySelector('.pnote')||{}).innerText||'';
      r.teamOverflow=document.documentElement.scrollWidth>document.documentElement.clientWidth+1||[...body.querySelectorAll('.hub-video')].some(x=>x.getBoundingClientRect().right>document.documentElement.clientWidth+1);
      body.querySelector('button.hub-video').click();await wait(80);
      const modal=document.getElementById('hubVideoModal');
      r.modal={iframe:!!(modal&&modal.querySelector('iframe[allowfullscreen]')),full:!!(modal&&modal.querySelector('[data-hub-video-full]')),open:/YouTube'da aç/.test(modal?modal.innerText:'')};
      // Madde 27: tam FIFA listesi (211 satır benzetimi), oklar ve satırdan millî takım profili (aynı tarih)
      const fr=[];for(let i=1;i<=211;i++)fr.push({rank:i,team:i===33?'Türkiye':i===16?'USA':i===28?"Côte d'Ivoire":'Team'+i,points:2000-i,change:i===33?-2:i===16?1:0,code:''});
      window.api=async(path)=>{calls.push(path);
        if(path.startsWith('/rankings?kind=fifa'))return {available:true,full:true,asOf:'25 November 2026',previous:'7 October 2026',next:'31 March 2027',trendReliable:true,count:211,rows:fr};
        if(path.startsWith('/national-team?'))return {available:true,name:'Türkiye millî futbol takımı',fifa:{rank:33,points:1556.22,change:-2,asOf:'25 November 2026'},infobox:[{group:'FIFA ranking',label:'Current',value:'31 (7 October 2026)'}]};
        return {items:[]};};
      hideSheet();openHub('home');openHub('fifa');await wait(200);
      const rows=[...document.querySelectorAll('.hub-row')];
      r.fifaRows=rows.length;r.fifaMeta=document.querySelector('.hub-meta').innerText;
      r.trRow=(rows.find(x=>x.classList.contains('me'))||{}).innerText||'';r.usRow=rows[15].innerText.replace(/\s+/g,' ').trim();r.civRow=rows[27].innerText.replace(/\s+/g,' ').trim();
      r.fifaNote=[...document.querySelectorAll('.pnote')].map(x=>x.innerText).join(' ');
      r.fifaOverflow=document.documentElement.scrollWidth>document.documentElement.clientWidth+1;
      rows[32].click();await wait(200);
      r.ntCall=calls.filter(c=>c.startsWith('/national-team?')).pop()||'';
      r.ntCurrent=([...document.querySelectorAll('.referee-bio div')].map(x=>x.innerText.replace(/\s+/g,' ').trim()).find(x=>/Güncel FIFA/.test(x)))||'';
      return r;});
    out.errors=errors;res['w'+width]=out;await pg.close();
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
