// Takım Medya sekmesi boşta önceden istenir: aynı görünümde bir kez; sayfadan çıkıldıysa istek yapılmaz.
const fs=require('fs');const src=fs.readFileSync(process.argv[2],'utf8');
function fn(name){const i=src.indexOf(name);if(i<0)throw new Error('yok: '+name);let d=0,j=src.indexOf('{',i);for(let k=j;k<src.length;k++){if(src[k]==='{')d++;else if(src[k]==='}'){d--;if(!d)return src.slice(src.lastIndexOf('\n',i)+1,k+1);}}}
const calls=[];let timers=[];
const ctx={window:{requestIdleCallback:(f)=>f()},setTimeout:(f)=>timers.push(f),api:async(u)=>{calls.push(u);return {available:true,items:[]}},renderTeam(){},cur:null};
const code=fn('function scheduleTeamMediaPrefetch(view)')+'\n'+fn('async function loadTeamMedia(view,force=false)')+'\nreturn {scheduleTeamMediaPrefetch,loadTeamMedia,set cur(v){cur=v},get cur(){return cur}};';
const m=new Function('window','setTimeout','api','renderTeam','let cur=null;'+code)(ctx.window,ctx.setTimeout,ctx.api,ctx.renderTeam);
(async()=>{
  const a={kind:'team',name:'Galatasaray',raw:'Galatasaray',code:'tur.1',tab:'ozet'};
  m.cur=a;m.scheduleTeamMediaPrefetch(a);m.scheduleTeamMediaPrefetch(a);
  const scheduledOnce=timers.length;timers.splice(0).forEach(f=>f());await new Promise(r=>setImmediate(r));
  const afterFirst=calls.length;const hasMedia=!!a.media;
  const b={kind:'team',name:'Fenerbahçe',raw:'Fenerbahçe',code:'tur.1',tab:'ozet'};
  m.cur=b;m.scheduleTeamMediaPrefetch(b);m.cur={kind:'match'};timers.splice(0).forEach(f=>f());await new Promise(r=>setImmediate(r));
  console.log(JSON.stringify({scheduledOnce,afterFirst,hasMedia,leftPage:calls.length-afterFirst,url:calls[0]}));
})();
