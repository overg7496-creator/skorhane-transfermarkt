
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('function wikiHonoursParse(html)'),j=src.indexOf('async function wikiHonours(title)');
const f=new Function(src.slice(i,j)+';return wikiHonoursParse;')();
const html='<div class="mw-heading3"><h3>Manager</h3></div><p><b><a>Barcelona</a></b><br></p><ul><li>La Liga: 2008–09, 2009–10</li><li>Copa del Rey: 2008–09, 2011–12; runner-up: 2010–11</li></ul><p><b>Bayern Munich</b></p><ul><li>Bundesliga: 2013–14</li></ul><p><b>Player</b></p><p><b>Beşiktaş</b></p><ul><li>Süper Lig: 1991–92</li></ul><div class="mw-heading4"><h4>Porto</h4></div><ul><li>UEFA Cup: 2002–03</li></ul>';
console.log(JSON.stringify(f(html).map(g=>[g.role,g.group,g.items.map(x=>x.title+(x.place?'('+x.place+')':'')+'|'+x.years.join(','))])));
