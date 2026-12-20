
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=name=>{const i=src.indexOf('function '+name+'(');let depth=0,j=src.indexOf('{',i);for(let k=j;k<src.length;k++){if(src[k]==='{')depth++;else if(src[k]==='}'){depth--;if(!depth)return src.slice(i,k+1)}}};
let code='const TEAM_VARIANTS_MEMO=new Map();\n';for(const n of ['pitchTeamTextNorm','pitchTeamNameVariantsRaw','pitchTeamNameVariants','pitchTeamNameMatches'])code+=grab(n)+'\n';
const f=new Function(code+'return pitchTeamNameMatches;')();
const cases=[['TSG Hoffenheim','Hoffenheim'],['TSG 1899 Hoffenheim','Hoffenheim'],['VfB Stuttgart','Stuttgart'],['Galatasaray','Galatasaray U19'],['Hoffenheim','Hoffenheim II'],['RSC Anderlecht','Anderlecht'],['AC Milan','Inter Milan'],['FK Austria Wien','SK Austria Klagenfurt'],['Hoffenheim Women','Hoffenheim'],['Wolfsburg W','VfL Wolfsburg']];
console.log(JSON.stringify(cases.map(([a,b])=>f(a,b))));
