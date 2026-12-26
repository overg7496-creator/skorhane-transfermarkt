// Madde 32 (19 Ara): transfer sekmesi — bedel yoksa "Bedel bilinmiyor", tarih yoksa Wikipedia yılı (yalnız tek eşleşmede),
// Wikipedia bilgi kutusundaki kulüp kariyeri (kiralık yazısı, süren dönem). 360 px, ağ yok, sahte window.api.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};const calls=[],T=x=>x.innerText.replace(/\s+/g,' ').trim(),q=s=>[...document.querySelectorAll('#shBody '+s)].filter(x=>!x.closest('.sk-tab-ghost')),wait=ms=>new Promise(x=>setTimeout(x,ms));
    const career=[{years:'2015–2019',from:'2015',to:'2019',team:'Trabzonspor',loan:false,apps:87,goals:20},{years:'2019–2024',from:'2019',to:'2024',team:'Lille',loan:false,apps:96,goals:15},{years:'2022',from:'2022',to:'2022',team:'CSKA Moscow',loan:true,apps:10,goals:8},{years:'2022–2023',from:'2022',to:'2023',team:'Trabzonspor',loan:true,apps:13,goals:3},{years:'2024–',from:'2024',to:'',team:'Olympiacos',loan:false,apps:21,goals:2}];
    window.api=async(p)=>{calls.push(p);if(p.startsWith('/player-wiki-bio?'))return {matched:true,qid:'Q20',infoboxCareer:career,infoboxUrl:'https://en.wikipedia.org/wiki/Yusuf_Yaz%C4%B1c%C4%B1',clubs:[]};return {};};
    const it={name:'Yusuf Yazıcı',team:'Olympiacos',pos:'Attacking Midfield'};
    cur={kind:'player',it,tab:'transferler',info:{player:{name:'Yusuf Yazıcı'},bio:{'Doğum Tarihi':'29 Ocak 1997'},about:'',transfers:[
      {from:'Lille',to:'Olympiacos',date:'',fee:'-',kind:'Transfer'},
      {from:'Lille',to:'Trabzonspor',date:'',fee:'',kind:'Kiralık'},
      {from:'Trabzonspor',to:'Lille',date:'2019-07-01',fee:'16,5 mil. €',kind:'Transfer'}]},infoLoaded:true,stats:null};
    showSheet();renderPlayer();for(let i=0;i<60&&!cur.wikiBioLoaded;i++)await wait(50);await wait(60);
    r.transfers=q('.transfer-history-row').map(T);
    r.titles=q('.ds-hd h3').map(T);r.more=q('.ds-wide').map(T);
    r.source=!!document.querySelector('#shBody a[href*="wikipedia.org/wiki/Yusuf"]');
    r.calls=calls.filter(c=>c.startsWith('/player-wiki-bio?')).length;
    r.overflow=document.documentElement.scrollWidth>360;
    // "Kulüp kariyerini göster" düğmesi Kariyer sekmesini açar
    document.querySelector('#shBody .ds-wide[data-pt="kariyer"]').click();await wait(700);r.tab=cur.tab;
    r.career=q('.px-tb.two .px-tr:not(.hd)').map(T);r.overflow2=document.documentElement.scrollWidth>360;
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
