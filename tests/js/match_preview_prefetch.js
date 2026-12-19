// Maç önü İstatistik (19 Ara): önceden istek sürerken sekme açılırsa aynı istek beklenir (ikinci istek yok, hata yok).
const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
function fn(sig){const i=src.indexOf(sig);if(i<0)throw new Error('yok: '+sig);let d=0;for(let k=src.indexOf('{',i);k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d)return src.slice(i,k+1);}}}
const code=[fn('function loadMatchPreviewStats(view){'),fn('async function loadMatchPreviewStatsOnce(view){')].join('\n');
const calls=[];let renders=0;
const api=async u=>{calls.push(u);await new Promise(r=>setTimeout(r,80));return {found:true,teamStats:{matches:16,wins:7,draws:5,losses:4,goalsFor:20,goalsAgainst:15,points:26,cleanSheets:5},players:{}};};
const env={api,readMatchExtra:()=>null,writeMatchExtra:()=>{},matchLeagueCode:()=>'tur.1',matchSeasonYear:()=>2026,renderMatch:()=>{renders++}};
const make=new Function(...Object.keys(env),'let cur=null;'+code+'\nreturn {loadMatchPreviewStats,setCur:v=>{cur=v}};');
const m=make(...Object.values(env));
(async()=>{
  const view={kind:'match',data:{teams:{home:{name:'Gençlerbirliği'},away:{name:'Çorum FK'}}}};m.setCur(view);
  const p1=m.loadMatchPreviewStats(view);      // boşta önceden istek
  const p2=m.loadMatchPreviewStats(view);      // kullanıcı İstatistik sekmesini açtı
  const same=p1===p2;await p2;
  console.log(JSON.stringify({same,calls:calls.length,loaded:!!view.matchPreviewLoaded,hasPreview:!!(view.matchPreview&&view.matchPreview.home&&view.matchPreview.home.matches===16),error:view.matchPreviewError||'',promiseCleared:view.matchPreviewPromise==null}));
})();
