// Görev 10: maç İstatistik sekmesi farklı veri biçimlerinde çökmemeli (simülasyon; masaüstü Chromium).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext()).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);
  const out=await pg.evaluate(()=>{
    const base={fixture:{id:'x',status:{short:'FT'}},teams:{home:{id:'1',name:'A'},away:{id:'2',name:'B'}},goals:{home:1,away:0}};
    const cases={
      arrayOk:{...base,statistics:[{team:{id:'1'},statistics:[{type:'Shots on Goal',value:5},{type:'Ball Possession',value:'55%'}]},{team:{id:'2'},statistics:[{type:'Shots on Goal',value:2},{type:'Ball Possession',value:'45%'}]}]},
      objectStats:{...base,statistics:{home:{shots:3}}},
      sideStatsObject:{...base,statistics:[{team:{id:'1'},statistics:{'Shots on Goal':4,'Corner Kicks':{value:6}}},{team:{id:'2'},statistics:null}]},
      nullItems:{...base,statistics:[null,{team:null,statistics:[null,{type:null,value:3},{name:'Fouls',value:{displayValue:'12'}}]}]},
      noTeams:{fixture:{id:'y',status:{short:'FT'}},statistics:[]},
      pitchGroups:{...base,statistics:[],pitch:{stats:{periods:[{period:'ALL',groups:[{items:[null,{title:'Corners',home:{value:4},away:5}]},{items:null}]}]}}},
      pitchLiveObject:{...base,statistics:[],pitch:{live:{teams:{home:{possession:{nested:1}},away:null}}}}
    };
    const r={};
    for(const [k,m] of Object.entries(cases)){try{const h=statHTML(m);r[k]={ok:true,obj:/\[object Object\]/.test(h),hasRows:/stat|Şut|Korner|Faul|Topa/.test(h)}}catch(e){r[k]={ok:false,err:String(e.message).slice(0,100)}}}
    // maç önü (başlamamış maç) kısmi veri
    const ns={...base,fixture:{id:'z',status:{short:'NS'}}};
    try{const h=matchPreviewHTML(ns,{matchPreview:{home:{players:[{name:'X',goals:2}],matches:10}}});r.previewPartial={ok:true,empty:/maç önü verisi şu anda alınamıyor/.test(h)}}catch(e){r.previewPartial={ok:false,err:String(e.message).slice(0,100)}}
    try{matchPreviewHTML({fixture:{id:'q',status:{short:'NS'}}},{matchPreview:{}});r.previewNoTeams={ok:true}}catch(e){r.previewNoTeams={ok:false,err:String(e.message).slice(0,100)}}
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
