// Madde 8 (20 Ara): İkili Rekabet sekmesinde "Tüm zamanlar · Wikipedia" bloğu. Ağ kapalı; /h2h-wiki yanıtı sahte.
// Durumlar: (a) birincil kaynakta son maçlar var + Wikipedia toplamı (ayrı blok, sayılar birleştirilmez), (b) birincil boş,
// yalnız Wikipedia, (c) Wikipedia'da madde yok (dürüst not), (d) çakışma: birincil maç sayısı Wikipedia toplamından büyük →
// Wikipedia gösterilmez. Masaüstü Chromium 360/390/412/430 px, açık/koyu (gerçek Android testi değildir).
const {chromium}=require('playwright');
const WIKI={available:true,title:'The Intercontinental Derby (football)',section:'Head to head',url:'https://en.wikipedia.org/wiki/The_Intercontinental_Derby_(football)#Head_to_head',
  asOf:'2026-10-26',lastEdited:'2026-12-10T19:22:11Z',validation:'wikidata-p1923',hasGoals:true,
  total:{label:'Total',played:407,homeWins:150,draws:125,awayWins:132,homeGoals:547,awayGoals:510},
  official:{label:'Total official matches',played:285,homeWins:102,draws:93,awayWins:90,homeGoals:375,awayGoals:351},
  competitions:[{label:'Süper Lig',played:139,homeWins:53,draws:46,awayWins:40},{label:'Turkish Cup',played:27,homeWins:3,draws:10,awayWins:14},{label:'Turkish Super Cup',played:8,homeWins:2,draws:2,awayWins:4},{label:'Istanbul Football League',played:82,homeWins:33,draws:24,awayWins:25},{label:'Exhibition games',played:122,homeWins:48,draws:32,awayWins:42}]};
(async()=>{
  const b=await chromium.launch();const res={};
  const shots=process.argv[3]||'';
  const widths=shots?[360,390,412,430]:[360,430],themes=shots?['dark','light']:['dark'];
  for(const theme of themes)for(const width of widths){
    const pg=await b.newPage({viewport:{width,height:860}});await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(300);
    const run=async(name,primaryRows,wiki)=>{
      await pg.evaluate(([primaryRows,wiki,theme])=>{
        const a=document.getElementById('skAuth');if(a)a.remove();document.body.classList.toggle('light',theme==='light');
        try{localStorage.clear()}catch(_){}
        window.__apiCalls=[];window.api=async u=>{window.__apiCalls.push(u);if(/^\/h2h-wiki/.test(u))return wiki;if(/^\/match-h2h/.test(u))return {h2h:primaryRows.length?{recent_matches:primaryRows}:null,source:'Transfermarkt'};return {};};
        showSheet();
        const m={fixture:{id:7001,date:'2026-12-21T17:00:00Z',status:{short:'NS'}},league:{code:'tur.1',name:'Süper Lig'},teams:{home:{id:'436',name:'Fenerbahçe'},away:{id:'432',name:'Galatasaray'}},goals:{home:null,away:null},events:[],lineups:[],statistics:[],pitch:{}};
        cur={kind:'match',id:'e:tur.1:7001',data:m,base:m,tab:'h2h',matchCacheHydrated:true,stPrefetchStarted:true,previewPrefetchStarted:true,probableLoaded:true};renderMatch();
      },[primaryRows,wiki,theme]);
      await pg.waitForTimeout(250);
      const r=await pg.evaluate(()=>{const body=document.getElementById('shBody'),w=body.querySelector('.h2h-wiki');
        return {primaryCards:body.querySelectorAll('.h2h-summary:not(.h2h-wiki-sum)').length,primaryNote:[...body.querySelectorAll('.ds-hd small,.ds-src')].filter(x=>!x.closest('.h2h-wiki')).map(x=>x.innerText.trim()),
          wikiState:w?w.dataset.h2hWiki:'',wikiNums:w?[...w.querySelectorAll('.h2h-wiki-sum b')].map(x=>x.innerText):[],wikiLines:w?[...w.querySelectorAll('.h2h-wiki-line')].map(x=>x.innerText):[],
          wikiText:w?w.innerText.replace(/\s+/g,' ').slice(0,600):'',src:(w&&w.querySelector('.h2h-wiki-src a')||{}).href||'',comps:w?w.querySelectorAll('.h2h-wiki-tr:not(.h2h-wiki-th)').length:0,
          empty:(body.querySelector('.h2h-empty')||{}).innerText||'',apiCalls:window.__apiCalls.slice(),
          overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth+1||[...body.querySelectorAll('.h2h-wiki *')].some(el=>el.getBoundingClientRect().right>window.innerWidth+1)}});
      if(shots&&(name==='both'||name==='wikiOnly')){
        await pg.evaluate(()=>{const d=document.querySelector('#shBody .h2h-wiki-comps');if(d)d.open=true;const w=document.querySelector('#shBody .h2h-wiki');if(w)w.scrollIntoView({block:'start'});});
        await pg.waitForTimeout(80);await pg.screenshot({path:shots+'/m8-'+name+'-'+theme+'-'+width+'.png'});
      }
      return r;
    };
    const recent=[...Array(5)].map((_,i)=>({home:{name:i%2?'Galatasaray':'Fenerbahçe'},away:{name:i%2?'Fenerbahçe':'Galatasaray'},score_home:i%3,score_away:1,time_utc:'202'+(5-i%2)+'-0'+(i+3)+'-10T17:00:00Z',finished:true}));
    const out={};
    out.both=await run('both',recent,WIKI);
    out.wikiOnly=await run('wikiOnly',[],WIKI);
    out.none=await run('none',[],{available:false,reason:'no-rivalry-article',message:"Wikipedia'da bu iki takım için doğrulanmış bir rekabet maddesi bulunamadı."});
    out.noneWithPrimary=await run('noneWithPrimary',recent,{available:false,reason:'no-rivalry-article',message:"Wikipedia'da bu iki takım için doğrulanmış bir rekabet maddesi bulunamadı."});
    out.conflict=await run('conflict',[...Array(12)].map((_,i)=>recent[i%5]),{...WIKI,total:{...WIKI.total,played:10,homeWins:4,draws:3,awayWins:3},official:null});
    out.errors=errors;res[theme+width]=out;await pg.close();
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
