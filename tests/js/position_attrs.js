// Madde 14: mevkiye özel oyuncu özellikleri (gerçek peer-profil biçimi; Osimhen tur.1 2026 değerleri). Ağ yok, masaüstü Chromium.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(()=>{
    const m=(key,percentile)=>({key,percentile,peersWithData:67});
    const pp={available:true,code:'tur.1',group:'FWD',peers:67,season:2026,minutes:555,position:'Centre-Forward',metrics:[m('goals',99),m('assists',95),m('key_passes',46),m('xg',99),m('xa',71),m('shots',99),m('shots_on_target',99),m('dribbles',14),m('tackles',1),m('interceptions',4),m('clearances',40),m('recoveries',8),m('duels',5),m('aerials',98),m('saves',50),m('touches',20),m('passes',2),m('pass_accuracy',71)]};
    const host=document.createElement('div');host.innerHTML=positionAttributesHTML(pp,'Santrfor');
    const rows=[...host.querySelectorAll('.pos-attr')].map(x=>[x.querySelector('span').textContent,x.querySelector('b').textContent,x.querySelector('small').textContent]);
    const roles=['Kaleci','Stoper','Sol Bek','Defansif Orta Saha','Merkez Orta Saha','Sol Kanat','Ofansif Orta Saha','Santrfor','Centre-Back','Right Winger'].map(p=>playerRoleFromPosition(p));
    const low=positionAttributesHTML({...pp,minutes:300},'Santrfor');
    const gkHost=document.createElement('div');gkHost.innerHTML=positionAttributesHTML({...pp,group:'GK',position:'Goalkeeper'},'Kaleci');
    return {rows,missing:(host.querySelector('.pos-attr-missing')||{}).textContent||'',roles,lowEmpty:low==='',gk:[...gkHost.querySelectorAll('.pos-attr span')].map(x=>x.textContent)};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
