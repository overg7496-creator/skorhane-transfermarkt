const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:860}})).newPage();const errs=[];pg.on('pageerror',e=>errs.push(String(e.message).slice(0,150)));
await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(2500);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
for(const [n,t] of [['Okan Buruk','Galatasaray'],['Jose Mourinho','Benfica']]){
await pg.evaluate(p=>{showSheet();openPlayer(p)},{name:n,role:'coach',team:t});
const s=Date.now();let info=null;
for(let i=0;i<120;i++){await pg.waitForTimeout(250);info=await pg.evaluate(()=>({info:!!(cur&&cur.info),stats:!!(cur&&cur.stats),coachInfo:((cur&&cur.info&&cur.info.coach)||[]).length,coachStats:((cur&&cur.stats&&cur.stats.coach)||[]).length,loading:!!(cur&&cur.statsLoading)}));if(info.info&&(info.coachInfo||info.coachStats))break;}
const t1=Date.now()-s;
await pg.evaluate(()=>{const el=document.querySelector('[data-pt="kariyer"]');if(el)el.click()});await pg.waitForTimeout(1500);
const txt=await pg.evaluate(()=>((document.getElementById('shBody')||{}).innerText||'').replace(/\s+/g,' ').slice(0,400));
console.log(JSON.stringify({n,t1,info,txt}));}
console.log(JSON.stringify({errs}));await b.close()})();
