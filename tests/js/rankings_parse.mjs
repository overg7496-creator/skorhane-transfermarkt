// Madde 27: FIFA ilk 20 yedek tablosu (Wikipedia, çok satırlı başlık). Ağ sahte. UEFA tablosunun denemesi hub_pages.mjs'te.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skr-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { fifaRankingTop };\n');
const fifa=`<table><tr><th>Rank</th><th>Change</th><th>Team</th><th>Points</th></tr>`+Array.from({length:20},(_,i)=>`<tr><td>${i+1}</td><td>${i===2?'Steady':'+1'}</td><td>${i===0?'Spain':'Team'+i}</td><td>${(1995.98-i).toFixed(2)}</td></tr>`).join('')+`</table><p>Top 20 rankings as of 20 July 2026</p>`;
globalThis.fetch=async(u)=>{const url=new URL(String(u));const page=url.searchParams.get('page');
  return new Response(JSON.stringify({parse:{text:{'*':/FIFA/.test(page)?fifa:''}}}));};
const w=await import(f);
const fr=await w.fifaRankingTop();
console.log(JSON.stringify({f:fr.available,fAsOf:fr.asOf,f0:fr.rows[0],f2:fr.rows[2].change,nf:fr.rows.length}));
