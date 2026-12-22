// Madde 1 (22 Ara): basketbol listesinin ekran düzeni. Lig sırası sunucunun verdiği sıradır; sonucu/skoru bilinmeyen maç dürüstçe yazılır.
// Masaüstü Chromium 360/430 px (gerçek Android testi değildir). Ağ kapalı.
const {chromium}=require('playwright');
const L=(order,name,country,slug)=>({order,name,country,slug,logo:''}),T=(name,score)=>({name,slug:name.toLowerCase(),logo:'',score});
const m=(id,league,h,a,st,x={})=>({id,slug:id,time:'2026-12-19T14:00:00Z',status:st,statusText:'',src:'SportScore',league,home:h,away:a,...x});
const BODY={date:'2026-12-19',board:1,incomplete:true,leaguesLeft:12,notice:'',items:[
  m('nba1',L(101,'NBA','ABD','nba'),T('Utah Jazz',null),T('Denver Nuggets',null),'NS',{src:'ESPN',time:'2026-12-19T23:00:00Z'}),
  m('acb1',L(204,'Liga ACB','İspanya','acb'),T('Real Madrid',70),T('Barcelona',71),'AET'),
  m('ph1',L(1050,'Filipinler MPBL','Filipinler','mpbl'),T('Abra Weavers',null),T('Quezon Huskers',null),'FT',{statusText:'Skor yok'}),
  m('bsl1',L(1,'Basketbol Süper Ligi','Türkiye','bsl'),T('Fenerbahçe Tarfin',51),T('Pınar Karşıyaka',60),'LIVE',{statusText:'3. Periyot'}),
  m('el1',L(100,'EuroLeague','Avrupa','euroleague'),T('Anadolu Efes',null),T('Olympiacos',null),'NS',{pending:true,statusText:'Sonuç bekleniyor'}),
  m('tbl1',L(2,'Türkiye Basketbol Ligi','Türkiye','tbl'),T('Harem Spor',null),T('Gençlik Final Spor',null),'PST',{statusText:'Yarıda kaldı'}),
  m('bsl2',L(1,'Basketbol Süper Ligi','Türkiye','bsl'),T('Beşiktaş',80),T('TOFAŞ',78),'FT'),
  m('wkbl',L(1087,'Kore Kadınlar Ligi (WKBL)','Güney Kore','wkbl'),T('Samsung (K)',null),T('Woori (K)',null),'NS',{tbd:true,time:'2026-12-19T21:00:00Z'})
]};
(async()=>{
  const b=await chromium.launch(),res={};
  for(const [width,theme] of [[360,'dark'],[430,'light']]){
    const pg=await b.newPage({viewport:{width,height:860}});await pg.route(/^https?:\/\//,r=>r.abort());const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(300);
    res[width]=await pg.evaluate(async([BODY,theme])=>{
      const a=document.getElementById('skAuth');if(a)a.remove();try{dismissSplash()}catch(_){}document.querySelectorAll('#splash,.splash').forEach(x=>x.remove());document.body.classList.toggle('light',theme==='light');
      window.api=async u=>/^\/basketball/.test(u)?JSON.parse(JSON.stringify(BODY)):{};state.tab='all';state.q='';setSport('basketball');
      for(let i=0;i<40&&document.querySelectorAll('.bb-row').length<BODY.items.length;i++)await new Promise(r=>setTimeout(r,100));
      const txt=e=>e.innerText.replace(/\s+/g,' ').trim(),q=s=>[...document.querySelectorAll(s)];
      const out={heads:q('#list .bb-lg .lh b').map(txt),rows:q('#list .bb-row .bb-st').map(txt),notes:q('#list .pnote').map(txt),count:txt(document.querySelector('#cnt')),
        cut:q('#list .bb-st').filter(e=>e.scrollWidth>e.clientWidth+1).length,overflow:document.documentElement.scrollWidth>innerWidth+1,bad:/undefined|null|NaN|\[object/.test(document.querySelector('#list').innerText)};
      state.tab='soon';renderBasketball();out.soon=q('#list .bb-row').length;state.tab='done';renderBasketball();out.done=q('#list .bb-row').length;state.tab='all';state.q='turkiye';renderBasketball();out.search=q('#list .bb-lg').length;return out;
    },[BODY,theme]);res[width].errors=errors;await pg.close();
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
