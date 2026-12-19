// Madde 34: rekor listesi ayrıştırma (Wikipedia tablo, tekrarlanan oyuncu satırları tekilleşir). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skrec-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { wikiRecordList };\n');
const T=`<p>As of 31 October 2026.</p><table class="wikitable"><tr><th>Rank</th><th>Player</th><th>League</th><th>Total</th><th>Career span</th></tr>`+Array.from({length:12},(_,i)=>`<tr><td>${i+1}</td><td>${i===0?'Cristiano Ronaldo*':'P'+i}</td><td>500</td><td>${985-i}</td><td>${i===0?'2002–present':'1990–2000'}</td></tr>`).join('')+`</table>`;
const APPS=`<table><tr><th>Rank</th><th>Player</th><th>Pos.</th><th>Total</th><th>Span</th><th>Teams</th><th>Apps</th></tr>`+Array.from({length:11},(_,i)=>`<tr><td rowspan="2">${i+1}</td><td rowspan="2">${i===0?'Fábio':'Q'+i}</td><td rowspan="2">GK</td><td rowspan="2">1,445</td><td rowspan="2">1997–</td><td>A</td><td>30</td></tr><tr><td>B</td><td>150</td></tr>`).join('')+`</table>`;
globalThis.fetch=async(u)=>{const url=new URL(String(u));const page=url.searchParams.get('page'),sec=url.searchParams.get('section');
  if(/appearances/.test(page))return new Response(JSON.stringify({parse:{text:{'*':sec==='1'?APPS:'<p>intro</p>'}}}));
  return new Response(JSON.stringify({parse:{text:{'*':sec==='0'?'<p>As of 31 October 2026.</p>':sec==='1'?T:''}}}));};
const w=await import(f);
const g=await w.wikiRecordList('goals'),a=await w.wikiRecordList('apps');
console.log(JSON.stringify({g:g.available,asOf:g.asOf,g0:g.rows[0],n:g.rows.length,a0:a.rows[0],an:a.rows.length,bad:(await w.wikiRecordList('x')).available}));
