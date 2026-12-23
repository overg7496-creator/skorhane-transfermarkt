// Sorun 5 testi: lig sayfası iskeleti hemen çizilir, puan durumu /league yanıtını beklemeden paralel istenir.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage();const t0={};const log=[];
await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
  const p=new URL(u).pathname;log.push([p,Date.now()]);let body={},delay=0;
  if(p==='/league'){delay=3000;body={code:'tur.1',name:'Süper Lig',tables:[],fixtures:[],goals:[],assists:[]};}
  else if(p==='/league-stats'){delay=1500;body={code:'tur.1',year:2026,state:'ready',done:0,T:[],P:[],M:{},K:[],R:[],S:null};}
  else if(p==='/pitch-team-standings'){delay=250;body={tables:[{name:'',rows:Array.from({length:18},(_,i)=>({rank:i+1,team:{id:'t'+i,name:'Takım '+i},points:40-i,played:15,win:10,draw:3,lose:2,diff:5}))}]};}
  if(delay)await new Promise(res=>setTimeout(res,delay));
  return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)})});
await pg.goto('file://'+file);await pg.waitForTimeout(400);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();localStorage.clear()});
const start=Date.now();
await pg.evaluate(()=>openLeague('Süper Lig','tur.1'));
const out={};
await pg.waitForTimeout(80);out.after80ms=await pg.evaluate(()=>/Lig verileri yükleniyor/.test(document.getElementById('shBody').textContent)?'TAM SAYFA BEKLİYOR':'iskelet çizildi');
const tStand=await pg.waitForFunction(()=>document.querySelectorAll('#shBody .league-overview-standings tr, #shBody .league-overview-standings .st-row, #shBody .league-overview-standings [data-team]').length>3,null,{timeout:8000}).then(()=>Date.now()-start).catch(()=>-1);
out.standings_visible_ms=tStand;
out.request_order=log.filter(x=>/league|standings/.test(x[0])).map(x=>x[0]+'@'+(x[1]-start)+'ms');
// Madde 9: istatistik isteği ekranla birlikte başlar, donmuş /tm-league-data yanıtı artık istenmez
const at=p=>{const x=log.find(y=>y[0]===p&&y[1]>=start-5);return x?x[1]-start:-1};out.stats_request_ms=at('/league-stats');out.old_request_ms=at('/tm-league-data');
console.log(JSON.stringify(out));await b.close();})();
