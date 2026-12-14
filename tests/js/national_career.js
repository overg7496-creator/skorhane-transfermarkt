// Sorun 6 testi: /player-profile yanıtındaki milli takım kaydı (gerçek R2 arşiv biçimi, Osimhen) Kariyer > Milli Takım'da görünür.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage();
const profile={profileReady:true,tmId:'401923',bio:{'Şu Anki Takım':'Galatasaray'},currentTeamName:'Galatasaray',pitchCode:'tur.1',recentMatches:[],
 seasons:[{'Sezon':'2026/27','Takım':'Galatasaray','Maç':11,'Gol':10,'Asist':3},{'Sezon':'2025/26','Takım':'Galatasaray','Maç':33,'Gol':22,'Asist':8}],
 national:[{'Takım':'Nigeria',team:'Nigeria',level:'A',matches:52,goals:35,'Maç':52,'Gol':35,debut:'2017-06-01',lastMatch:'2026-01-14',status:'recent',shirtNumber:'9'},{'Takım':'Nigeria U17',team:'Nigeria U17',level:'U17',matches:13,goals:14,debut:'2015-02-15',lastMatch:'2015-11-08',status:'former'},{'Takım':'Nigeria U23',team:'Nigeria U23',level:'U23',matches:4,goals:3,status:'former'}],
 nationalSource:'Transfermarkt milli takım kaydı (arşiv)'};
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();const p=new URL(u).pathname;
  return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(p==='/player-profile'?profile:{matches:[]})})});
await pg.goto('file://'+file);await pg.waitForTimeout(400);
await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();localStorage.clear()});
await pg.evaluate(()=>openPlayer({name:'Victor Osimhen',tm:'401923',team:'Galatasaray'}));await pg.waitForTimeout(900);
const out={};
await pg.evaluate(()=>{cur.tab='kariyer';cur.careerMode='milli';renderPlayer()});await pg.waitForTimeout(200);
out.milli=await pg.evaluate(()=>[...document.querySelectorAll('.career-nat-card')].map(c=>c.textContent.replace(/\s+/g,' ').trim().slice(0,120)));
out.note=await pg.evaluate(()=>(document.querySelector('#shBody .pnote')||{}).textContent||'');
await pg.evaluate(()=>{cur.careerMode='toplam';renderPlayer()});await pg.waitForTimeout(100);
out.toplam_nat=await pg.evaluate(()=>{const e=[...document.querySelectorAll('.career-hero-split div')].find(d=>/Milli Takım/.test(d.textContent));return e?e.textContent.replace(/\s+/g,' '):''});
await pg.evaluate(()=>{cur.careerMode='kulup';renderPlayer()});
out.kulup_has_nigeria=await pg.evaluate(()=>/Nigeria|Nijerya/.test((document.querySelector('.player-career-reference-list')||{}).textContent||''));
console.log(JSON.stringify(out));await b.close();})();
