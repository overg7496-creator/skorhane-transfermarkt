// Görev 5: lig özeti maç sayıları — aynı tablo iki kez gelse de her karşılaşma bir kez sayılır (simülasyon, masaüstü Chromium).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext()).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);
  const out=await pg.evaluate(()=>{
    const rows=Array.from({length:18},(_,i)=>({rank:i+1,team:{id:'t'+i,name:'Takım '+i},played:15,points:20}));
    const d={tables:[{name:'Super Lig',rows},{name:'Super Lig',rows:rows.map(r=>({...r}))}],season:2026,country:'Türkiye'};
    const text=(fx,kind)=>{const my={kind:'league',code:'tur.1',season:2026,data:{...d,fixtures:fx},pitchFixtures:fx,pitchFixturesLoaded:true,pitchMeta:{kind,rounds:[],undated:[]}},box=document.createElement('div');box.innerHTML=lgOverviewHTML(my,my.data);document.body.appendChild(box);const c=[...box.querySelectorAll('.ds-card')].find(x=>/Sayılarla sezon/.test(x.textContent)),t=c?c.innerText.replace(/\s+/g,' ').trim():null;box.remove();return t};
    const fx=(id,st,h,a)=>({fixture:{id,date:'2026-09-0'+id+'T17:00:00Z',status:{short:st}},goals:{home:h,away:a},teams:{home:{name:'A'},away:{name:'B'}}});
    const fixtures=[fx(1,'FT',2,1),fx(1,'FT',2,1),fx(2,'FT',0,0),fx(3,'NS',null,null),fx(4,'PST',null,null),fx(5,'AET',3,2)];
    const my={kind:'league',code:'tur.1',season:2026,data:d,pitchFixtures:fixtures};
    return {none:text([],''),league:text(fixtures,''),cup:text(fixtures,'cup'),nums:lgNums(lgModel(my),my)};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
