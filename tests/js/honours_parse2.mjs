
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('function wikiHonoursParse(html)'),j=src.indexOf('async function wikiHonours(title)');
const f=new Function(src.slice(i,j)+';return wikiHonoursParse;')();
const html="<h3>Assistant manager</h3><h4>Porto</h4><ul><li>Primeira Divis\u00e3o: 1994\u201395</li></ul><h3>Manager</h3><p><b>AC Milan</b></p><ul><li>Intercontinental Cup runner-up: 2003</li><li>Coach of the team that scored 5 goals in the first half of a match in the S\u00fcper Lig in Be\u015fikta\u015f history.</li></ul>";
console.log(JSON.stringify(f(html).map(g=>[g.role,g.group,g.items.map(x=>x.title+(x.place?'('+x.place+')':'')+'|'+x.years.join(','))])));
