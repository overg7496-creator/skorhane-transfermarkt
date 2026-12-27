// Madde 23: takım başarıları Wikipedia tablosundan; kulüp kimliği Wikidata (futbol kulübü + ülke). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skh-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { wikiClubHonours, wikiClubHonoursTables, wikiClubHonoursNested };\n');
const club=(id,tr,en,country)=>({id,labels:{tr:{value:tr},en:{value:en}},claims:{P31:[{mainsnak:{datavalue:{value:{id:'Q476028'}}}}],P17:[{mainsnak:{datavalue:{value:{id:country}}}}]},sitelinks:{enwiki:{title:en}}});
const ENT={Q1:club('Q1','Galatasaray SK','Galatasaray S.K. (football)','Q43'),Q2:club('Q2','Galatasaray','Galatasaray FC (Malta)','Q233'),Q43:{id:'Q43',labels:{tr:{value:'Türkiye'},en:{value:'Turkey'}}},Q233:{id:'Q233',labels:{tr:{value:'Malta'},en:{value:'Malta'}}}};
const TABLE=`<h2>Honours</h2><table class="wikitable"><tr><th>Type</th><th>Competition</th><th>Titles</th><th>Seasons</th></tr><tr><td rowspan="2">Domestic</td><td>Süper Lig</td><td>25</td><td>1961–62, 1962–63, 2023–24, 2024–25</td></tr><tr><td>Turkish Cup</td><td>19</td><td>1962–63, 2018–19</td></tr><tr><td>Continental</td><td>UEFA Cup</td><td>1</td><td>1999–2000</td></tr></table>`;
const seen=[];globalThis.fetch=async(u)=>{u=String(u);const url=new URL(u);seen.push(url.hostname+(url.searchParams.get('page')?':'+url.searchParams.get('page'):''));
  if(url.hostname==='www.wikidata.org'){const a=url.searchParams.get('action');
    if(a==='query')return new Response(JSON.stringify({query:{search:[{title:'Q1'},{title:'Q2'}]}}));
    if(a==='wbsearchentities')return new Response(JSON.stringify({search:[]}));
    if(a==='wbgetentities'){const ids=url.searchParams.get('ids').split('|');return new Response(JSON.stringify({entities:Object.fromEntries(ids.map(i=>[i,ENT[i]||{id:i}]))}));}}
  if(url.hostname==='en.wikipedia.org'){if(url.searchParams.get('prop')==='sections')return new Response(JSON.stringify({parse:{sections:[{line:'History',index:'1'},{line:'Honours',index:'9'}]}}));return new Response(JSON.stringify({parse:{text:{'*':TABLE}}}));}
  return new Response('{}',{status:404});};
const w=await import(f);const out={};
const r=await w.wikiClubHonours('Galatasaray','tur.1');
out.tr={ok:r.available,qid:r.qid,format:r.format,groups:r.groups};
out.noCountryAmbiguous=(await w.wikiClubHonours('Galatasaray','uefa.champions')).available;
out.date=r.date;seen.length=0;const byArticle=await w.wikiClubHonours('LA Galaxy','usa.1','LA Galaxy (soccer)');out.article={ok:byArticle.available,title:byArticle.title,url:byArticle.url,groups:byArticle.groups.length,hosts:[...new Set(seen)]};
out.list=w.wikiClubHonoursTables('<ul><li>Cup: 2001</li></ul>').length;
out.nested=w.wikiClubHonoursNested('<h2>Honours</h2><h3>Leagues</h3><ul><li><b>1. Lig</b><ul><li><b>Winners (2):</b> 1987–88, 2002–03</li><li><b>Runners-up (1):</b> 1999–2000</li></ul></li></ul><h3>Cups</h3><ul><li><b>Turkish Super Cup</b><ul><li><b>Winners (1):</b> 2017</li></ul></li></ul>');
out.dl=w.wikiClubHonoursNested('<h3>Domestic competitions</h3><ul><li><b>Süper Lig</b> (since 1959)<dl><dd><b>Winners (19):</b> 1959, 1960–61&#91;3&#93;</dd><dd><b>Runners-up (27):</b> 1962</dd></dl></li></ul>');
out.sibling=w.wikiClubHonoursNested('<h3>Domestic</h3><ul><li><b>Turkish Cup</b></li></ul><dl><dd><b>Winners (7):</b> 1967–68, 1973–74</dd><dd><b>Runners-up (11):</b> 1962–63</dd></dl>');
console.log(JSON.stringify(out));
