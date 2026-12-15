// Cron sıra imleci: yalnız işlenen lig için ilerlemeli; tüm ligler sırayla ziyaret edilmeli.
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf('function pitchCronFillQueue(');let d=0,k=src.indexOf('{',src.indexOf(')',i));for(;;k++){if(src[k]=='{')d++;else if(src[k]=='}'){d--;if(!d)break}}
const fill=new Function(src.slice(i,k+1)+';return pitchCronFillQueue;')();
const codes=Array.from({length:77},(_,j)=>'L'+j);
// Senaryo: her tikte kuyruğun ilk ligi maç işler ve döngü durur (en kötü durum). Eskiden imleç 4 ilerleyip 3 lig atlanıyordu.
let ptr=0;const seen=new Set();let ticks=0;
while(seen.size<codes.length&&ticks<1000){const q=[];const pos=fill(q,codes,ptr);const c=q[0];seen.add(c);ptr=pos.get(c);ticks++;}
// Senaryo 2: hiçbir lig maç işlemez (hepsi denenir) → tik başına 4 lig.
let p2=0,t2=0;const seen2=new Set();while(seen2.size<codes.length&&t2<1000){const q=[];const pos=fill(q,codes,p2);for(const c of q){seen2.add(c);p2=pos.get(c);}t2++;}
// Senaryo 3: birikmiş iş ligi kuyrukta zaten varsa tekrar eklenmez.
const q3=['L5'];const pos3=fill(q3,codes,4);
console.log(JSON.stringify({allVisitedWorstCase:seen.size===77,ticksWorstCase:ticks,allVisitedNoIngest:seen2.size===77,ticksNoIngest:t2,backlogNotDuplicated:q3.filter(x=>x==='L5').length===1,q3,wrap:fill([],codes,76).get('L76')}));
