// GERÇEK VERİ: oyuncu profili açılış süreleri (ilk/ikinci açılış) ve mevkiye özel özellikler. Masaüstü Chromium 412 px (ABD'deki
// GitHub makinesi); gerçek Android değil. Süreler: başlık (ad + profil metni), Özet özellik kartı, mevkiye özel kart.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:412,height:900}});const pg=await ctx.newPage();
  const reqs=[];pg.on('requestfinished',r=>{const u=r.url();if(!/workers\.dev/.test(u))return;reqs.push({u:u.replace(/^https:\/\/[^/]+/,'').split('?')[0],full:u.replace(/^https:\/\/[^/]+/,'').slice(0,120),ms:Math.round(r.timing().responseEnd)})});
  await pg.goto('file://'+file);await pg.waitForTimeout(3000);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const until=async(fn,arg,limit=20000)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn,arg))return Date.now()-s;await pg.waitForTimeout(80);}return null;};
  const P=[['Victor Osimhen','401923','Galatasaray'],['Harry Kane','132098','Bayern Munich'],['Arda Güler','861410','Real Madrid'],['Kerem Aktürkoğlu','382528','Fenerbahçe'],['Uğurcan Çakır','292199','Galatasaray'],['Davinson Sánchez','341429','Galatasaray'],['Milan Škriniar','204069','Fenerbahçe'],['Orkun Kökçü','454567','Beşiktaş'],['Barış Alper Yılmaz','541537','Galatasaray'],['Lamine Yamal','937958','Barcelona']];
  const out=[];
  for(const pass of ['first','second']){
    for(const [name,tm,team] of P){
      reqs.length=0;
      await pg.evaluate(p=>{showSheet();openPlayer(p)},{name,tm,team});
      const tName=await until(n=>{const b=document.getElementById('shBody');const t=b&&b.innerText||'';return t.includes(n.split(' ').pop())&&t.length>250},name);
      const tTraits=await until(()=>!!document.querySelector('#shBody .player-overview-traits-card'));
      const tPos=await until(()=>!!document.querySelector('#shBody .pos-attrs'),null,12000);
      const r={pass,name,tName,tTraits,tPos,nReq:reqs.length,slow:reqs.filter(x=>x.ms>1200).map(x=>x.u+' '+x.ms)};
      if(pass==='first')r.attrs=await pg.evaluate(()=>{const c=document.querySelector('#shBody .pos-attrs');if(!c)return null;return {head:c.querySelector('.player-overview-section-head b').textContent,sub:c.querySelector('.player-overview-section-head small').textContent.slice(0,90),rows:[...c.querySelectorAll('.pos-attr')].map(x=>x.querySelector('span').textContent+'='+x.querySelector('b').textContent),missing:(c.querySelector('.pos-attr-missing')||{}).textContent||''}});
      out.push(r);await pg.evaluate(()=>hideSheet());await pg.waitForTimeout(250);
    }
  }
  console.log(JSON.stringify(out));await b.close();
})();
