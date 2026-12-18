(async()=>{for(const [n,t] of [['Okan Buruk','Galatasaray'],['Pep Guardiola','Manchester City'],['Jose Mourinho','Benfica']]){
const r=await fetch('https://skor3.overg7496.workers.dev/player?'+new URLSearchParams({name:n,role:'coach',part:'all',team:t}));const j=await r.json();
const keys=Object.keys(j);const st=j.status||j.st||j.sourceStatus||j.sources;
console.log(JSON.stringify({n,http:r.status,coach:(j.coach||[]).length,keys:keys.slice(0,60),st}).slice(0,1500));}})();
