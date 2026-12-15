const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:860}})).newPage();
const reqs=[];pg.on('requestfailed',r=>reqs.push({url:r.url().replace(/^https:\/\/[^/]+/,'').slice(0,160),err:r.failure()&&r.failure().errorText}));
pg.on('response',r=>{if(/\/roster/.test(r.url()))reqs.push({url:r.url().replace(/^https:\/\/[^/]+/,'').slice(0,160),status:r.status(),hdr:r.headers()['access-control-allow-origin']||''})});
await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(2500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
for(const name of ['Trabzonspor','Galatasaray','Fenerbahçe','Beşiktaş','Arsenal','Malmö FF','Bayern Munich','Hammarby IF']){
 await pg.evaluate(k=>{showSheet();openTeam(k)},JSON.stringify(['','',name,name,'','']));
 const s=Date.now();while(Date.now()-s<40000){if(await pg.evaluate(()=>!!(cur&&((cur.roster&&cur.roster.length)||cur.rerr))))break;await pg.evaluate(()=>{if(cur&&cur.data&&cur.tab!=='kadro')teamTab('kadro')});await pg.waitForTimeout(400)}
 const r=await pg.evaluate(n=>{const names=(cur.roster||[]).map(p=>p.name);const norm=x=>scoutNormText(x);const seen={},dups=[];names.forEach(x=>{const k=norm(x);if(seen[k])dups.push(x);seen[k]=1});return {name:n,n:names.length,dups,rerr:String(cur.rerr||'').slice(0,90),sources:[...new Set((cur.roster||[]).map(p=>p.source||(p.tsdb?'tsdb':p.espnPlayerId?'espn':'?')))]}},name);
 console.log(JSON.stringify(r));}
console.log(JSON.stringify({reqs}));await b.close()})();
