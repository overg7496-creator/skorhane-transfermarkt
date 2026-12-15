const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const pg=await (await b.newContext()).newPage();
await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(1500);
const urls=['/pitch-team-stats?code=tur.1&season=2026&team=Be%C5%9Fikta%C5%9F&offset=0&limit=10','/roster?code=tur.1&id=1895&af=&tsdb=&name=Be%C5%9Fikta%C5%9F&season=2026','/roster?code=ger.1&id=132&af=&tsdb=&name=Bayern%20Munich&season=2026','/roster?code=swe.1&id=2720&af=&tsdb=&name=Malm%C3%B6%20FF&season=2026'];
for(const u of urls){const r=await pg.evaluate(async u=>{const t=Date.now();try{const res=await fetch('https://skor3.overg7496.workers.dev'+u);const txt=await res.text();return {u,status:res.status,ms:Date.now()-t,len:txt.length,head:txt.slice(0,120)}}catch(e){return {u,err:String(e),ms:Date.now()-t}}},u);console.log(JSON.stringify(r));}
// paralel
const par=await pg.evaluate(async urls=>Promise.all(urls.map(async u=>{const t=Date.now();try{const res=await fetch('https://skor3.overg7496.workers.dev'+u+'&x='+Math.random());await res.text();return {u:u.slice(0,30),status:res.status,ms:Date.now()-t}}catch(e){return {u:u.slice(0,30),err:String(e),ms:Date.now()-t}}})),urls);
console.log(JSON.stringify({par}));await b.close()})();
