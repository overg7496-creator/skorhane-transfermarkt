// Maç önü kartları (27 Ara): iki takımın kaydı arka planda bir kez istenir; sekme aynı anda açılırsa ikinci istek yok. Kaynak yanıt vermezse aralıklı ve sınırlı denenir,
// aradaki ekran çizimleri yeni istek başlatmaz (eskiden saniyede yüzlerce istek).
const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
function fn(sig){const i=src.indexOf(sig);if(i<0)throw new Error('yok: '+sig);let d=0;for(let k=src.indexOf('{',i);k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d)return src.slice(i,k+1);}}}
const ASK=JSON.parse('['+src.match(/TK_ASK=\[([^\]]+)\]/)[1].split(',').map(Number).join(',')+']');
async function run(answer,cached){
  const calls=[],waits=[],stored=[];let renders=0,queue=[];
  const env={TK_ASK:ASK,teamKey:(m,s)=>JSON.stringify([m.teams[s].id,'tur.1',m.teams[s].name,m.teams[s].name]),tkPath:t=>'/team-screen?id='+t.id,skCacheRead:p=>cached?{d:cached(p),t:1}:null,skCacheWrite:(p,d)=>stored.push(p),
    apiShared:p=>{calls.push(p);return new Promise((ok,no)=>setTimeout(()=>{const a=answer(p,calls.length);a?ok(a):no(new Error('kaynak'))},5))},setTimeout2:(f,ms)=>{waits.push(ms);queue.push(f);return waits.length}};
  const make=new Function(...Object.keys(env),'renderMatch','let cur=null;'+fn('function mxPreLoad(my,n=0){').replace(/setTimeout\(/g,'setTimeout2(')+'\nreturn {mxPreLoad,setCur:v=>{cur=v}};');
  const view={kind:'match',data:{teams:{home:{id:'t_a',name:'Gençlerbirliği'},away:{id:'t_b',name:'Çorum FK'}}}};let first=null;
  const m=make(...Object.values(env),()=>{renders++;if(first===null)first=[!!(view.mxPre&&view.mxPre.home),calls.length];m.mxPreLoad(view)});m.setCur(view); // her çizim yükleyiciyi yeniden çağırır
  m.mxPreLoad(view);m.mxPreLoad(view);m.mxPreLoad(view);
  for(let i=0;i<12&&!view.mxPreDone;i++){await new Promise(r=>setTimeout(r,25));for(let k=0;k<5;k++)m.mxPreLoad(view);const q=queue;queue=[];q.forEach(f=>f())}
  return {calls:calls.length,waits,done:!!view.mxPreDone,home:!!(view.mxPre&&view.mxPre.home),stored:stored.length,first};
}
(async()=>{
  const ok=p=>({found:true,team:{id:p.slice(-3)}});
  console.log(JSON.stringify({ask:ASK,ok:await run(ok),down:await run(()=>null),wait:await run((p,n)=>n<=2?{found:false,wait:true}:ok(p)),none:await run(()=>({found:false})),cached:await run(()=>null,ok)}));
})();
