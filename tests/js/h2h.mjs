// İkili averaj testi: Worker'daki applyHeadToHead gerçek kodu çıkarılıp çalıştırılır.
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');const i=src.indexOf('function applyHeadToHead');let d=0,k=src.indexOf('{',i);for(;k<src.length;k++){if(src[k]=='{')d++;else if(src[k]=='}'){d--;if(!d)break}}
const applyHeadToHead=eval('('+src.slice(i,k+1)+')');
const row=(id,points,diff,gf)=>({team:{id,name:id},points,diff,goalsFor:gf});
const m=(h,a,hg,ag)=>({home_team:{id:h},away_team:{id:a},score_home:hg,score_away:ag});
const out={};
// A ve B 30 puan. B'nin averajı daha iyi ama A ikili maçlarda üstün (2 maç oynandı) → A önde
let rows=[row('B',30,15,30),row('A',30,5,20),row('C',20,0,10)];
out.complete=applyHeadToHead(rows,[m('A','B',1,0),m('B','A',1,1)]).map(r=>r.team.id+(r.tiebreak?'*':'')).join('');
// Yalnız bir maç oynandı → genel averaj korunur
rows=[row('B',30,15,30),row('A',30,5,20),row('C',20,0,10)];
out.incomplete=applyHeadToHead(rows,[m('A','B',1,0)]).map(r=>r.team.id).join('');
// Üçlü eşitlik, tüm çiftler iki kez oynadı
rows=[row('X',40,10,30),row('Y',40,8,28),row('Z',40,2,20)];
out.three=applyHeadToHead(rows,[m('X','Y',0,1),m('Y','X',2,0),m('X','Z',0,1),m('Z','X',1,0),m('Y','Z',1,1),m('Z','Y',0,0)]).map(r=>r.team.id).join('');
console.log(JSON.stringify(out));
