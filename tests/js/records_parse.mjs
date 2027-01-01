// Madde 34: rekor listesi (Wikipedia ham metni; tekrarlanan oyuncu satırları tekilleşir, kaynak kapalıyken ısrar edilmez). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skrec-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { wikiRecordList };\n');
// 25 Ara: gerçek sayfanın biçimi (yeniden adlandırılmış liste; kulüp satırları birleşik hücreli, kaynak notları uzun)
const WT=`{{Short description|x}}\n==Ranking==\n''As of 21:59, 13 December 2026 (UTC)''\n{| class="wikitable sortable nowrap plainrowheaders sticky-header" style="text-align: center"\n|-\n! scope="col" | Rank\n! scope="col" | Player\n! scope="col" | Pos.\n! scope="col" | Total\n! scope="col" | Span{{efn|name=span|First and {{small|last}} match}}\n! scope="col" class="unsortable" | Teams{{efn|x}}\n! scope="col" class="unsortable" | Apps\n! scope="col" class="unsortable" | {{abbr|Ref.|References}}\n`+Array.from({length:12},(_,i)=>`|-\n| rowspan="3" | ${i+1}\n! rowspan="3" scope="row" style="text-align: left" | {{flagicon|BRA}} ${i===0?"'''[[Fábio (footballer, born 1980)|Fábio]]'''":i===1?'{{sortname|Peter|Shilton}}':'[[Oyuncu '+i+']]'+(i===4?'+':'')}\n| rowspan="3" | GK\n| rowspan="3" | ${i===2?'{{nts|1,354}}':(1461-i*40).toLocaleString('en-US')}\n| rowspan="3" | ${i===0?'1997–':'1966–1997'}\n| style="text-align: left" | [[Kulüp A]]\n| 30\n| rowspan="3" | <ref name="a${i}">{{cite web |title=x |url=https://a.b}}</ref><ref name="b" />\n|-\n| [[Kulüp B]]\n| 150\n|-\n| [[Kulüp C]]\n| 955\n`).join('')+`|}\n==See also==\n`;
let mode='raw',asked=[];
globalThis.fetch=async u=>{const url=new URL(String(u));asked.push(url.searchParams.get('action')+':'+(url.searchParams.get('prop')||''));
  if(mode==='down')return new Response('',{status:429});
  if(/revisions/.test(url.searchParams.get('prop')||''))return new Response(JSON.stringify({query:{redirects:[{from:'x',to:"List of men's footballers with 1,000 or more official appearances"}],pages:[{title:"List of men's footballers with 1,000 or more official appearances",revisions:[{timestamp:'2026-12-14T08:00:00Z',slots:{main:{content:WT}}}]}]}}));
  return new Response(JSON.stringify({query:{pages:[]}}));};
const w=await import(f);
const r=await w.wikiRecordList('apps'),n1=asked.slice();mode='down';asked=[];let d=null;try{d=await w.wikiRecordList('apps')}catch(e){d={available:false,thrown:String(e&&e.message||e)}}
console.log(JSON.stringify({bad:(await w.wikiRecordList('x')).available,raw:[r.available,r.title,r.url,r.asOf,r.rows.length],raw0:r.rows[0],raw1:r.rows[1],raw24:[r.rows[2].total,r.rows[4].player],n1,down:[d.available,d.thrown||'',asked.length]}));
