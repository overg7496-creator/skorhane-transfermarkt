// Madde 14: mevkiye özel oyuncu özellikleri (gerçek peer-profil biçimi; Osimhen tur.1 2026 değerleri). Ağ yok, masaüstü Chromium.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(()=>{
    const m=(key,percentile)=>({key,percentile,peersWithData:67});
    const pp={available:true,code:'tur.1',group:'FWD',peers:67,season:2026,minutes:555,position:'Centre-Forward',metrics:[m('goals',99),m('assists',95),m('key_passes',46),m('xg',99),m('xa',71),m('shots',99),m('shots_on_target',99),m('dribbles',14),m('tackles',1),m('interceptions',4),m('clearances',40),m('recoveries',8),m('duels',5),m('aerials',98),m('saves',50),m('touches',20),m('passes',2),m('pass_accuracy',71)]};
    const el=document.getElementById('shBody'),draw=(peer,pos)=>{showSheet();cur={kind:'player',it:{name:'Victor Osimhen',pos},tab:'analiz',info:{bio:{'Mevki':pos}},stats:null,infoLoaded:true,wikiBioLoaded:true,pitchRecentMatches:[],pitchRecentEnrichmentAttempted:true,scr:{peer:{per90:1,...peer,metrics:peer.metrics.map(x=>({per90:1,...x}))}}};renderPlayer();return [...el.querySelectorAll('.player-traits .px-how p')].map(x=>x.innerText.trim()||x.textContent.trim())};
    const text=draw(pp,'Santrfor'),rows=text.filter(t=>/^[^:]+ \d+:/.test(t)).map(t=>{const m=/^(.+?) (\d+): (.*)$/.exec(t);return [m[1],m[2],m[3]]}),radar=el.querySelectorAll('.player-traits .px-radar circle').length,missing=text.find(t=>/^Ölçülemeyen/.test(t))||'';
    const roles=['Kaleci','Stoper','Sol Bek','Defansif Orta Saha','Merkez Orta Saha','Sol Kanat','Ofansif Orta Saha','Santrfor','Centre-Back','Right Winger'].map(p=>playerRoleFromPosition(p));
    const low=draw({...pp,minutes:300},'Santrfor'),few=/Karşılaştırma için süre az/.test(el.textContent)&&/300 dakika/.test(el.textContent);
    const gk=draw({...pp,group:'GK',position:'Goalkeeper'},'Kaleci').filter(t=>/^[^:]+ \d+:/.test(t)).map(t=>t.replace(/ \d+:.*$/,''));
    return {rows,radar,missing,roles,lowEmpty:low.length===0,few,gk};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
