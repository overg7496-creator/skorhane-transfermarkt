
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('function wikiHonoursParse(html)'),j=src.indexOf('async function wikiHonours(title)');
const f=new Function(src.slice(i,j)+';return wikiHonoursParse;')();
const html='<div class="mw-heading3"><h3 id="Player">Player</h3></div><p><b>Galatasaray</b></p><ul><li>Süper Lig: <a>1992–93</a>, 1993–94<sup>[1]</sup></li></ul><div class="mw-heading3"><h3>Manager</h3></div><p><b>Galatasaray</b></p><ul><li>Süper Lig: 2022–23, 2023–24</li><li>Turkish Super Cup: 2023</li></ul><p><b>Individual</b></p><ul><li>Süper Lig Manager of the Season: 2022–23</li></ul>';
console.log(JSON.stringify(f(html).map(g=>[g.role,g.group,g.individual,g.items.map(x=>x.title+'|'+x.years.join(','))])));
