const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
function grab(name){const i=src.indexOf(name);let j=src.indexOf('{',i),d=0,k=j;for(;k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d)break}}return src.slice(i,k+1)}
const out={};
// 1) loadPitchLiveAnalytics: per-section paralel, aynı bölüm tekilleşir, sonuç eşlenir
let calls=[];const resolvers=[];
global.cur=null;global.renderMatch=()=>{out.renders=(out.renders||0)+1};
global.liveS=s=>['1H','2H','HT','ET','LIVE'].includes(s);
global.api=p=>{calls.push(p);return new Promise(r=>resolvers.push(()=>r({analytics:{heatmaps:{a:1},momentum:{m:[1,2]},errors:{}}})))};
eval('global.loadPitchLiveAnalytics='+grab('async function loadPitchLiveAnalytics').replace(/^async function loadPitchLiveAnalytics/,'async function'));
(async()=>{
const my={kind:'match',id:'p:m_ABC123',data:{fixture:{status:{short:'2H'}},pitch:{id:'m_ABC123',shots:{s:1}}}};global.cur=my;
const a=loadPitchLiveAnalytics(my,false,'heat'),b=loadPitchLiveAnalytics(my,false,'momentum'),c=loadPitchLiveAnalytics(my,false,'heat');
out.parallelCalls=calls.length;out.sameSectionDeduped=(a===c);
resolvers.forEach(f=>f());await Promise.all([a,b]);
out.heatSet=!!my.data.pitch.heatmaps;out.momentumSet=!!my.data.pitch.momentum;out.shotsKept=!!my.data.pitch.shots;out.promisesCleared=Object.keys(my.pitchAnalyticsPromises).length===0;
out.perSectionTimes=Object.keys(my.pitchAnalyticsAtBy).sort().join(',');
// FT: canlı değilse istek atılmaz
calls=[];my.data.fixture.status.short='FT';await loadPitchLiveAnalytics(my,true,'heat');out.ftCalls=calls.length;
// 2) merge guard: canlı paket null analytics ile gelince eskiler korunur
for(const n of ['function mergePitchMatchIntoCurrent','function mergeMatchSnapshot'])out.mergeGuardPresent=(out.mergeGuardPresent??true)&&grab(n).includes('mergePitchBlocks(');
eval('global.mergePitchBlocks='+grab('function mergePitchBlocks').replace(/^function mergePitchBlocks/,'function'));global.mergePitchPlayerRows=global.mergePitchPlayerRows||((a,b)=>b&&b.length?b:a);
const kept=mergePitchBlocks({heatmaps:{x:1},momentum:{y:1},network:null},{heatmaps:null,momentum:undefined,shots:{z:1}});out.mergeKeepsHeat=!!kept.heatmaps&&!!kept.momentum&&!!kept.shots;
console.log(JSON.stringify(out));})();
