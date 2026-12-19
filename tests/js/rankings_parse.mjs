// Madde 26-27: Wikipedia sıralama tabloları (çok satırlı başlık). Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skr-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { uefaCoefficients, fifaRankingTop };\n');
const assoc=`<p>as of 5 November 2026</p><table><tr><th colspan="3">Ranking</th><th rowspan="2">Member association</th><th colspan="3">Coefficient</th><th rowspan="2">Teams</th></tr><tr><th>2027</th><th>2026</th><th>Mvmt</th><th>2025–26</th><th>2026–27</th><th>Total</th></tr>`+Array.from({length:25},(_,i)=>`<tr><td>${i+1}</td><td>${i+1}</td><td>—</td><td>${i===0?'England (L, C, LC)':i===7?'Turkey':'Country'+i}</td><td>20.1</td><td>10.5</td><td>${(100-i).toFixed(3)}</td><td>7</td></tr>`).join('')+`</table>`;
const clubs=`<table><tr><th colspan="3">Ranking</th><th rowspan="2">Club</th><th rowspan="2">Association</th><th colspan="2">Coefficient</th></tr><tr><th>2027</th><th>2026</th><th>Mvmt</th><th>2026–27</th><th>Total</th></tr>`+Array.from({length:12},(_,i)=>`<tr><td>${i+1}</td><td>${i+1}</td><td>+1</td><td>${i===0?'Bayern Munich':'Club'+i}</td><td>${i===0?'Germany':'X'}</td><td>12</td><td>${(133.5-i).toFixed(2)}</td></tr>`).join('')+`</table>`;
const fifa=`<table><tr><th>Rank</th><th>Change</th><th>Team</th><th>Points</th></tr>`+Array.from({length:20},(_,i)=>`<tr><td>${i+1}</td><td>${i===2?'Steady':'+1'}</td><td>${i===0?'Spain':'Team'+i}</td><td>${(1995.98-i).toFixed(2)}</td></tr>`).join('')+`</table><p>Top 20 rankings as of 20 July 2026</p>`;
globalThis.fetch=async(u)=>{const url=new URL(String(u));const page=url.searchParams.get('page');
  if(url.searchParams.get('prop')==='sections')return new Response(JSON.stringify({parse:{sections:[{line:"Men's association coefficient",index:'2'},{line:"Men's club coefficient",index:'5'}]}}));
  const sec=url.searchParams.get('section');const html=/FIFA/.test(page)?fifa:sec==='2'?assoc:clubs;return new Response(JSON.stringify({parse:{text:{'*':html}}}));};
const w=await import(f);
const u=await w.uefaCoefficients();const fr=await w.fifaRankingTop();
console.log(JSON.stringify({ua:u.available,asOf:u.asOf,a0:u.associations[0],a7:u.associations[7].name,na:u.associations.length,c0:u.clubs[0],nc:u.clubs.length,f:fr.available,fAsOf:fr.asOf,f0:fr.rows[0],f2:fr.rows[2].change,nf:fr.rows.length}));
