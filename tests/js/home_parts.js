// Ana sayfa: 20 liglik parçalar istenir (size=20, 8 parça + SportScore), maçlar bir kez görünür; bir parça 500 verse de
// diğer parçaların maçları gösterilir. Masaüstü Chromium, 412 px mobil boyut taklidi.
const {chromium}=require('playwright');
const file=process.argv[2];
const mk=(id,code,st,h,a)=>({fixture:{id,date:new Date().toISOString(),status:{short:st,elapsed:st==='2H'?'67':null}},league:{id:1,code,name:code,country:'X'},teams:{home:{id:h,name:'Ev '+h},away:{id:a,name:'Dep '+a}},goals:{home:1,away:0}});
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:412,height:915}});
  const seen=[];const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,120)));
  await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
    if(!/workers\.dev|supabase\.co/.test(u))return r.fulfill({status:404,body:''});
    const url=new URL(u);
    if(url.pathname==='/fixtures'){const part=url.searchParams.get('part'),size=url.searchParams.get('size');seen.push(part+':'+(size||'-'));
      if(part==='all')return r.fulfill({status:503,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{"error":"x","useParts":true}'});
      if(part==='3')return r.fulfill({status:500,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{"error":"x"}'});
      const body=part==='s'?{response:[]}:{parts:8,partSize:20,response:[mk('e:p'+part+':1','l'+part,'FT','h'+part,'a'+part),mk('e:dup:1','dup','2H','hd','ad')]};
      return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)});}
    return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'});});
  await pg.goto('file://'+file);await pg.waitForTimeout(300);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();try{localStorage.clear()}catch(_){}});
  await pg.waitForTimeout(6000);
  const info=await pg.evaluate(()=>({ids:(state.data||[]).map(m=>m.fixture&&m.fixture.id),overflow:document.documentElement.scrollWidth>window.innerWidth+1}));
  const parts=[...new Set(seen)].sort();
  const ids=info.ids;
  console.log(JSON.stringify({parts,allSized:seen.filter(x=>!/^(s|all):/.test(x)).every(x=>x.endsWith(':20')),partCount:new Set(seen.map(x=>x.split(':')[0])).size,
    matches:ids.length,dupOnce:ids.filter(x=>x==='e:dup:1').length,failedPartMissing:!ids.includes('e:p3:1'),othersShown:['e:p0:1','e:p7:1'].every(x=>ids.includes(x)),overflow:info.overflow,errors}));
  await b.close();
})();
