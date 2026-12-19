// Muhtemel 11 (19 Ara canlı gezgin): ligi bilinmeyen maçta /probable-xi?code= isteği 400 alıyor, 3 kez yeniden deneniyordu.
const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
function fn(sig){const i=src.indexOf(sig);if(i<0)throw new Error('yok: '+sig);let d=0;for(let k=src.indexOf('{',i);k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d)return src.slice(i,k+1);}}}
const code=fn('async function loadProbableXI(view){');
const calls=[];let renders=0,league='';
const api=async u=>{calls.push(u);return {available:true,home:{startXI:[]},away:{startXI:[]}};};
const env={api,matchLeagueCode:()=>league,matchSeasonYear:()=>2026,renderMatch:()=>{renders++}};
const make=new Function(...Object.keys(env),'let cur=null;'+code+'\nreturn {loadProbableXI,setCur:v=>{cur=v}};');
const m=make(...Object.values(env));
const mk=()=>({kind:'match',data:{fixture:{date:'2026-12-19T21:00:00+00:00'},teams:{home:{id:'h',name:'Old Road FC'},away:{id:'a',name:'Green City'}}}});
(async()=>{
  const v1=mk();m.setCur(v1);for(let i=0;i<3;i++)await m.loadProbableXI(v1);
  const noCode={calls:calls.length,loaded:!!v1.probableLoaded,available:!!(v1.probable&&v1.probable.available)};
  calls.length=0;league='tur.1';const v2=mk();m.setCur(v2);await m.loadProbableXI(v2);
  const withCode={calls:calls.length,codeInUrl:/code=tur\.1/.test(calls[0]||'')};
  console.log(JSON.stringify({noCode,withCode}));
})();
