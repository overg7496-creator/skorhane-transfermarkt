// Madde 28-29: millî takım profili (A takımı seçimi, bilgi kutusu) ve ödül kazananları (sıralama 1). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skn-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { nationalTeamProfile, awardWinners, wikiInfoboxRows, wikiAwardTable };\n');
const nt=(id,en,tr,extra={})=>({id,labels:{en:{value:en},tr:{value:tr}},claims:{P31:[{mainsnak:{datavalue:{value:{id:'Q6979593'}}}}],P17:[{mainsnak:{datavalue:{value:{id:'Q43'}}}}],...extra},sitelinks:{enwiki:{title:en}}});
const ENT={Q1:nt('Q1','Turkey national football team','Türkiye millî futbol takımı',{P286:[{mainsnak:{datavalue:{value:{id:'Q9'}}}}]}),Q2:nt('Q2',"Turkey women's national football team",'Türkiye kadın millî futbol takımı'),Q3:nt('Q3','Turkey national under-21 football team','Türkiye U21 millî futbol takımı'),Q43:{id:'Q43',labels:{tr:{value:'Türkiye'},en:{value:'Turkey'}}},Q9:{id:'Q9',labels:{tr:{value:'Vincenzo Montella'}}}};
const BOX=`<table class="infobox vcard"><tr><th>Association</th><td>Turkish Football Federation</td></tr><tr><th>Most caps</th><td>Rüştü Reçber (120)</td></tr><tr><th colspan="2">FIFA ranking</th></tr><tr><th>Current</th><td>25 <span>(20 July 2026)</span><sup>[3]</sup></td></tr><tr><th>Highest</th><td>5 (June 2004)</td></tr><tr><th colspan="2">World Cup</th></tr><tr><th>Appearances</th><td>3</td></tr><tr><th>Best result</th><td>Third place (2002)</td></tr></table>`;
const award=[{p:{value:'http://x/Q10'},pLabel:{value:'Lionel Messi'},t:{value:'2023-01-01T00:00:00Z'}},{p:{value:'http://x/Q11'},pLabel:{value:'Erling Haaland'},t:{value:'2023-01-01T00:00:00Z'},rank:{value:'2'}},{p:{value:'http://x/Q12'},pLabel:{value:'Rodri'},t:{value:'2024-01-01T00:00:00Z'},teamLabel:{value:'Manchester City'}}];
globalThis.fetch=async(u)=>{u=String(u);const url=new URL(u);
  if(url.hostname==='www.wikidata.org'){const a=url.searchParams.get('action');
    if(a==='query')return new Response(JSON.stringify({query:{search:[{title:'Q1'},{title:'Q2'},{title:'Q3'}]}}));if(a==='wbsearchentities')return new Response(JSON.stringify({search:[{id:'Q2'}]}));
    if(a==='wbgetentities'){if(url.searchParams.get('sites'))return new Response(JSON.stringify({entities:{Q166177:{id:'Q166177'}}}));const ids=url.searchParams.get('ids').split('|');return new Response(JSON.stringify({entities:Object.fromEntries(ids.map(i=>[i,ENT[i]||{id:i}]))}));}}
  if(url.hostname==='query.wikidata.org')return new Response(JSON.stringify({results:{bindings:award}}));
  if(url.hostname==='en.wikipedia.org'&&/action=parse/.test(u))return new Response(JSON.stringify({parse:{text:{'*':BOX}}}));
  if(/rest_v1\/page\/summary/.test(u))return new Response(JSON.stringify({extract:'Turkey national football team represents Turkey.',content_urls:{mobile:{page:'x'}}}));
  return new Response('{}',{status:404});};
const w=await import(f);
const p=await w.nationalTeamProfile('Türkiye');
const a=await w.awardWinners('ballon');
const AT=`<table><tr><th>Year</th><th>Rank</th><th>Player</th><th>Team</th><th>Points</th></tr>`+[[2023,'1st','ARG Lionel Messi (8)','Inter Miami'],[2023,'2nd','NOR Erling Haaland','Manchester City'],[2020,'','Not awarded due to the COVID-19 pandemic',''],[2019,'1st','ARG Lionel Messi (6)','Barcelona'],[2018,'1st','CRO Luka Modrić','Real Madrid'],[2017,'1st','POR Cristiano Ronaldo','Real Madrid'],[2016,'1st','POR Cristiano Ronaldo','Real Madrid'],[1956,'1st','ENG Stanley Matthews†','Blackpool']].map(r=>`<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td><td>${r[3]}</td><td>1</td></tr>`).join('')+`</table>`;
const at=w.wikiAwardTable(AT).map(x=>[x.year,x.name,x.team]);
console.log(JSON.stringify({at,ok:p.available,qid:p.qid,coach:p.coach,box:p.infobox,aw:a.winners.map(x=>[x.year,x.name,x.team]),bad:(await w.awardWinners('zzz')).available}));
