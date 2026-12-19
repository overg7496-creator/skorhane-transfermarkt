// Madde 24-25: Wikidata sezon şampiyonları (ağ sahte). Sıralamalı kazanan, çok kazananlı belirsiz sezon, aynı yıla iki baskı.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skl-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { wikidataLeagueWinners };\n');
const b=(s,sl,w,wl,extra={})=>({s:{value:'http://www.wikidata.org/entity/'+s},sLabel:{value:sl},w:{value:'http://www.wikidata.org/entity/'+w},wLabel:{value:wl},...extra});
const rows=[b('S1','2023–24 Süper Lig','C1','Galatasaray',{start:{value:'2023-08-11T00:00:00Z'}}),b('S2','1959 Millî Lig','C2','Fenerbahçe'),
  b('S3','2010 Kupa','C3','A Takımı',{rank:{value:'1'}}),b('S3','2010 Kupa','C4','B Takımı',{rank:{value:'2'}}),
  b('S4','2011 Kupa','C3','A Takımı'),b('S4','2011 Kupa','C4','B Takımı'),
  b('S5','2012 Birinci Yarı','C3','A Takımı'),b('S6','2012 İkinci Yarı','C4','B Takımı'),b('S7','2013 X','Q99','Q99')];
let sparql='';
globalThis.fetch=async(u)=>{u=String(u);const url=new URL(u);
  if(url.hostname==='www.wikidata.org')return new Response(JSON.stringify({entities:{Q123:{id:'Q123'}}}));
  if(url.hostname==='query.wikidata.org'){sparql=url.searchParams.get('query');return new Response(JSON.stringify({results:{bindings:rows}}));}
  return new Response('{}',{status:404});};
const w=await import(f);
const r=await w.wikidataLeagueWinners('tur.1');
console.log(JSON.stringify({ok:r.available,qid:r.qid,seasons:r.seasons.map(x=>[x.year,x.champion]),usesQid:/wd:Q123/.test(sparql),noMap:(await w.wikidataLeagueWinners('xxx.9')).available}));
