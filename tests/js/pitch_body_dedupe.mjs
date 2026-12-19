// /pitch-match-data: PitchAPI verisi tek kez döner (match.pitch kopyası yok), ön yüzün okuduğu alanlar korunur.
import fs from 'fs'; import os from 'os'; import path from 'path';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('function pitchMatchBodyDedupe(body)');let d=0,j=src.indexOf('{',i),end=-1;
for(let k=j;k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d){end=k+1;break;}}}
const f=new Function(src.slice(i,end)+'\nreturn pitchMatchBodyDedupe;')();
const pitch={id:'m_abc123',players:Array.from({length:40},(_,n)=>({id:n,name:'P'+n,rating:7}))};
const body={match:{fixture:{status:{short:'FT'}},teams:{home:{name:'Atalanta'},away:{name:'Genoa'}},lineups:[1],pitch},pitch,source:'PitchAPI'};
const out=f(body);
const noTop={match:{pitch,teams:{}}};
console.log(JSON.stringify({
  hasTop:!!out.pitch,matchHasPitch:'pitch' in out.match,keepsTeams:out.match.teams.home.name,keepsLineups:out.match.lineups.length,status:out.match.fixture.status.short,
  smaller:JSON.stringify(out).length<JSON.stringify(body).length*0.7,
  inputUntouched:'pitch' in body.match,
  keepsWhenNoTop:'pitch' in f(noTop).match,nullSafe:f(null)===null
}));
