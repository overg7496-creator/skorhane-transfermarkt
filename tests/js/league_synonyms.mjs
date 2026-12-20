
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=(re)=>{const m=re.exec(src);if(!m)throw new Error('yok '+re);return m[0]};
const fn=name=>{const i=src.indexOf('function '+name+'(');let d=0,k=src.indexOf('{',src.indexOf(')',i));for(;k<src.length;k++){if(src[k]=='{')d++;else if(src[k]=='}'){d--;if(!d)break}}return src.slice(i,k+1)};
const code=[grab(/const LEAGUE_WORD_CANON = [^\n]+/),grab(/const leagueWordCanon = [^\n]+/),
 'const nkw=s=>String(s||"").normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").toLowerCase().replace(/ı/g,"i").replace(/[^a-z0-9]+/g," ").trim();',
 'const LEAGUES=[["eng.1",39,"Premier Lig","İngiltere"],["rsa.1",null,"Premier Soccer League","G. Afrika"],["tur.1",203,"Süper Lig","Türkiye"],["uefa.champions",2,"UEFA Şampiyonlar Ligi",""]];',
 fn('catalogLeagueSearch'),'return catalogLeagueSearch;'].join('\n');
const f=new Function(code)();
console.log(JSON.stringify({pl:f('premier league').map(x=>x.code),cl:f('champions league').map(x=>x.code),sl:f('super lig').map(x=>x.code)}));
