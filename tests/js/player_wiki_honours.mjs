
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('async function playerWikipediaHonours('),j=src.indexOf('async function playerAchievementsWithFallback(');
const groups=[{role:'player',group:'Galatasaray',individual:false,items:[{title:'Süper Lig',years:['2022–23','2023–24']},{title:'Turkish Cup',place:'runner-up',years:['2024']}]},{role:'player',group:'Individual',individual:true,items:[{title:'Süper Lig top scorer',years:['2023–24']}]},{role:'manager',group:'X',individual:false,items:[{title:'Y',years:['2030']}]}];
const pitchNorm=v=>String(v||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
// Madde 3 (21 Ara): eşleşme artık kulüp adıyla değil doğum tarihiyle doğrulanır.
const hp=src.match(/^const honPlace = .*$/m)[0];
const f=new Function('wikiTitle','wikiHonours','wikiBirthIso','wikidataFootballerByBirth','pitchNorm','nkp',hp+src.slice(i,j)+';return playerWikipediaHonours;')(async()=> 'Mauro Icardi',async()=>({available:true,groups,url:'u'}),async()=>'1993-02-19',async()=>null,pitchNorm,pitchNorm);
const ok=await f({},'Mauro Icardi','Galatasaray','1993-02-19');const bad=await f({},'Mauro Icardi','Galatasaray','1990-01-01');const noTeam=await f({},'Mauro Icardi','','');
console.log(JSON.stringify({ok:ok&&ok.trophies.map(t=>[t.title,t.team,t.count,t.type]),bad,noTeam:!!(noTeam&&noTeam.available)}));
