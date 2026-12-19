// Madde 47 + Madde 11 (19 Ara): basketbol listesinde takım adına dokununca takım profili, satıra dokununca maç detayı (çeyrek
// skorları); kadrodan oyuncu profili; aramada "Basketbolcu" ve "Tümü" türleri, son aramalar. Ağ sahte (simülasyon), masaüstü
// Chromium 360 px ve 430 px — gerçek Android cihaz testi değildir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const res={};
  for(const width of [360,430]){
    const pg=await b.newPage({viewport:{width,height:800}});await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();try{localStorage.clear()}catch(_){}});
    const out=await pg.evaluate(async()=>{
      const r={};const calls=[];const wait=ms=>new Promise(x=>setTimeout(x,ms));
      const team={available:true,matched:true,qid:'Q100',name:'Galatasaray MCT Technic',wdName:'Galatasaray Basketbol',country:'Turkey',logo:'',founded:'1911',venue:'Sinan Erdem Dome',city:'İstanbul',leagues:['Basketbol Süper Ligi'],coach:'Yakup Sekizkök',countryLabel:'Türkiye',about:'Galatasaray Basketbol, İstanbul merkezli basketbol takımıdır.',aboutLang:'tr',wikiUrl:'https://tr.m.wikipedia.org/wiki/x',
        honours:{available:true,title:'Galatasaray S.K. (men\'s basketball)',url:'https://en.wikipedia.org/wiki/x',groups:[{group:'Domestic competitions',items:[{title:'Turkish Super League',count:5,years:['1968–69','1984–85','1989–90','2012–13']}]}]},
        squad:[{name:'John Smith With A Very Long Surname Example',slug:'john-smith',photo:'',pos:'G',country:'United States',heightCm:198}],sources:['Wikidata','Wikipedia (tr)','SportScore']};
      window.api=async(path)=>{calls.push(path);
        if(path.startsWith('/bb-team?'))return /slug=medical/.test(path)?{available:false,matched:false,name:'Medical Park Trabzonspor',country:'Turkey',squad:[],message:'Wikidata\'da adı ve ülkesi (Turkey) tutan basketbol takımı bulunamadı.'}:team;
        if(path.startsWith('/bb-player?'))return {available:true,qid:'Q200',verifiedBy:'club',name:'John Smith',born:'1995-03-04',birthPlace:'Chicago',citizenship:['United States'],heightCm:198,positions:['Şutör guard'],clubs:[{team:'Old Club',from:'2019',to:'2024'},{team:'Galatasaray Basketbol',from:'2024',to:''}],awards:[{title:'EuroLeague MVP',years:['2023']}],about:'',sources:['Wikidata']};
        if(path.startsWith('/bb-match?'))return {available:true,status:'FT',statusText:'Finished',home:{name:'Medical Park Trabzonspor',slug:'medical-park-trabzonspor',score:80},away:{name:'Galatasaray MCT Technic',slug:'galatasaray-sk',score:78},venue:'Hayri Gür Spor Salonu',city:'Trabzon',periods:[{label:'Q1',home:22,away:23},{label:'Q2',home:18,away:13},{label:'Q3',home:14,away:23},{label:'Q4',home:26,away:19}],stats:[{key:'Points',label:'Sayı',home:'80',away:'78'}],box:{home:[{name:'Shaquille Harrison',pts:7,reb:7,ast:6,min:'32'}],away:[]}};
        if(path.startsWith('/basketball?'))return {source:'SportScore',items:[{id:'medical-park-trabzonspor-vs-galatasaray-sk',slug:'medical-park-trabzonspor-vs-galatasaray-sk',time:'2026-12-18T16:00:00+00:00',status:'FT',statusText:'Finished',league:{name:'Basketbol Super Ligi',country:'Turkey',logo:''},home:{name:'Medical Park Trabzonspor',slug:'medical-park-trabzonspor',logo:'',score:80},away:{name:'Galatasaray MCT Technic',slug:'galatasaray-sk',logo:'',score:78}}]};
        if(path.startsWith('/search?')&&/type=basketball/.test(path))return {items:/smith/i.test(path)?[{id:'Q200',qid:'Q200',name:'John Smith',team:'Galatasaray Basketbol',country:'United States',born:'1995',type:'basketball'}]:[]};
        if(path.startsWith('/search?')&&/type=all/.test(path))return {sections:{player:[{name:'Arda Güler',team:'Real Madrid',tm:'861410'}],team:[{name:'Galatasaray',country:'Turkey',league:'Süper Lig',code:'tur.1',id:'432'}],league:[]}};
        return {items:[]};};
      setSport('basketball');await wait(150);
      r.rows=document.querySelectorAll('[data-bb-row].bb-row').length;
      // takım adına dokun → takım profili
      document.querySelector('.bb-tn[data-bb-team="away"]').click();await wait(200);
      r.teamKind=cur&&cur.kind;r.teamCall=calls.find(c=>c.startsWith('/bb-team?'))||'';
      r.teamTitle=document.getElementById('shTitle').innerText;
      r.teamBio=[...document.querySelectorAll('.referee-bio > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
      r.teamOverflow=document.getElementById('shBody').scrollWidth>document.getElementById('shBody').clientWidth+1||document.documentElement.scrollWidth>window.innerWidth+1;
      document.querySelector('[data-bb-tab="basarilar"]').click();await wait(50);
      r.honours=[...document.querySelectorAll('.bb-hon-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
      document.querySelector('[data-bb-tab="kadro"]').click();await wait(50);
      r.squad=document.querySelectorAll('[data-bb-player]').length;
      r.squadOverflow=document.documentElement.scrollWidth>window.innerWidth+1;
      document.querySelector('[data-bb-player="0"]').click();await wait(150);
      r.playerKind=cur&&cur.kind;r.playerCall=calls.find(c=>c.startsWith('/bb-player?'))||'';
      r.playerBio=[...document.querySelectorAll('.referee-bio > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
      r.clubs=[...document.querySelectorAll('.bb-clubs > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
      r.verified=/kulüp kaydıyla doğrulandı/.test(document.getElementById('shBody').innerText);
      goPrev();goPrev();await wait(50);r.backToList=!cur||cur.kind==null;
      hideSheet();await wait(50);
      // satıra dokun → maç detayı (çeyrek skorları)
      cur=null;document.querySelector('.bb-row .bb-st').click();await wait(200);
      r.matchKind=cur&&cur.kind;r.matchCall=calls.find(c=>c.startsWith('/bb-match?'))||'';
      r.quarters=[...document.querySelectorAll('.bb-q thead th')].map(x=>x.innerText);
      r.qRow=[...document.querySelectorAll('.bb-q tbody tr:first-child td')].map(x=>x.innerText);
      r.matchOverflow=document.documentElement.scrollWidth>window.innerWidth+1;
      // ekip adı maç ekranında takım profiline götürür
      document.querySelector('[data-bb-mteam="home"]').click();await wait(150);
      r.fromMatchTeam=(calls.filter(c=>c.startsWith('/bb-team?')).pop()||'');
      r.unmatchedMsg=(document.querySelector('#shBody .empty')||{}).innerText||'';
      // arama: Tümü varsayılan, Basketbolcu türü, son aramalar
      openSearch();await wait(50);
      r.defaultType=cur.type;
      const grid=document.querySelector('.search-type-grid');r.chipsOneRow=new Set([...grid.children].map(x=>Math.round(x.getBoundingClientRect().top))).size===1;r.gridScrolls=grid.scrollWidth>grid.clientWidth;
      const i=document.getElementById('psq');i.value='gala';i.dispatchEvent(new Event('input'));await wait(500);
      r.allSections=[...document.querySelectorAll('.ps2-sec-head b')].map(x=>x.innerText);
      document.querySelector('[data-st="basketball"]').click();await wait(50);
      i.value='smith';i.dispatchEvent(new Event('input'));await wait(500);
      r.bbRows=[...document.querySelectorAll('#psr .ps2-row')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
      document.querySelector('#psr .ps2-row').click();await wait(150);
      r.searchOpened=cur&&cur.kind;r.searchCall=calls.filter(c=>c.startsWith('/bb-player?')).pop();
      openSearch();await wait(50);
      r.recent=[...document.querySelectorAll('.search-recent-item')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
      document.querySelector('[data-recent-clear]').click();await wait(50);
      r.recentCleared=!document.querySelector('.search-recent-item');
      r.pageOverflow=document.documentElement.scrollWidth>window.innerWidth+1;
      return r;
    });
    if(process.argv[3])await pg.screenshot({path:process.argv[3].replace('.png','-'+width+'.png')});
    out.errors=errors;res['w'+width]=out;await pg.close();
  }
  console.log(JSON.stringify(res));await b.close();
})();
