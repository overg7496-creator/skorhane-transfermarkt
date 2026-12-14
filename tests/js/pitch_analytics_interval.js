const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
const i=src.indexOf("  const section=view.tab==='ozet'");const body=src.slice(src.lastIndexOf('setInterval(()=>{',i)+17,src.indexOf('},12000);',i));
const res=[];global.document={hidden:false};global.liveS=s=>['1H','2H','HT'].includes(s);global.stat=d=>d.fixture.status.short;
global.loadPitchLiveAnalytics=(v,f,s)=>res.push(s+':'+f);
const tick=new Function('cur',body);
const v={kind:'match',tab:'ozet',data:{fixture:{status:{short:'1H'}}}};
tick(v);v.pitchAnalyticsAtBy={momentum:Date.now()};tick(v);v.pitchAnalyticsAtBy={momentum:Date.now()-46000};tick(v);
v.tab='kadro';v.kview='heat';tick(v);v.data.fixture.status.short='FT';tick(v);v.tab='olaylar';v.data.fixture.status.short='2H';tick(v);
console.log(JSON.stringify(res));
