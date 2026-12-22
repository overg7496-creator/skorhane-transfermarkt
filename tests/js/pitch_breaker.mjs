// PitchAPI devre kesici: 429 sonrası Retry-After boyunca istek gönderilmez; 400 devreyi açmaz; 5 ardışık 5xx 30 sn kapatır.
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8');
const grab=name=>{const i=src.indexOf(name);let d=0,k=src.indexOf('{',src.indexOf(')',i));for(;;k++){if(src[k]=='{')d++;else if(src[k]=='}'){d--;if(!d)break}}return src.slice(i,k+1)};
const brk=src.slice(src.indexOf('const PITCH_BREAKER'),src.indexOf('\n',src.indexOf('const PITCH_BREAKER')));
let calls=0,plan=[];
globalThis.fetch=async()=>{calls++;const p=plan.shift()||{s:200};if(p.s==='net')throw new Error('net');return new Response(JSON.stringify(p.b||{data:{ok:1}}),{status:p.s,headers:p.h||{}})};
const lim=/\nconst ownLimitError\b[^\n]*/.exec(src)[0];
const api=new Function(brk+lim+'\nconst PITCH_API_BASE="https://x";function pitchApiKey(){return "k"}function skTimeout(){}\n'+grab('function pitchBreakerError')+'\n'+grab('function pitchBreakerRecord')+'\n'+grab('async function pitchApiJSONRaw')+';return {pitchApiJSONRaw,PITCH_BREAKER};')();
const env={};const out={};
const tryCall=async()=>{try{await api.pitchApiJSONRaw(env,'/v1/x');return 'ok'}catch(e){return (e.code||'')+':'+e.status}};
plan=[{s:400,b:{error:{code:'BAD'}}}];out.r400=await tryCall();out.afterBad=await tryCall();out.calls400=calls;
calls=0;plan=[{s:429,h:{'Retry-After':'20'}}];out.r429=await tryCall();out.blocked=await tryCall();out.blocked2=await tryCall();out.calls429=calls;
out.cooldownSec=Math.round((api.PITCH_BREAKER.until-Date.now())/1000);
api.PITCH_BREAKER.until=0;calls=0;plan=[{s:500},{s:502},{s:'net'},{s:503},{s:500}];
const seq=[];for(let i=0;i<5;i++)seq.push(await tryCall());seq.push(await tryCall());out.fiveXX=seq;out.calls5xx=calls;
console.log(JSON.stringify(out));
