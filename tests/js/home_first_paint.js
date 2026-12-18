// Madde 5: ilk açılış ve gün değiştirme. Hızlı gelen alt lig/kupa parçası, Süper Lig'i taşıyan 0. parçadan önce çizilmez;
// eski günün geç yanıtı yeni güne yazılmaz. Simülasyon (ağ yok), masaüstü Chromium.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:900}})).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(800);
  const out=await pg.evaluate(async()=>{
    const mk=(id,code,name,country,day,h,a)=>({fixture:{id,date:day+'T17:00:00Z',status:{short:'NS'}},league:{id:code,code,name,country},teams:{home:{name:h},away:{name:a}},goals:{home:null,away:null}});
    const delays={0:900,1:100,s:150};
    const rowsFor=(day,part)=>part===0?[mk('a'+day,'tur.1','Süper Lig','Türkiye',day,'Galatasaray','Fenerbahçe'),mk('b'+day,'eng.1','Premier Lig','İngiltere',day,'Arsenal','Chelsea')]
      :part==='s'?[mk('c'+day,'s:Thai FA Cup','Thai FA Cup','Thailand',day,'Buriram','Port')]:[mk('d'+day,'bul.cup','Bulgarian Cup','Bulgaria',day,'Levski','CSKA')];
    PARTS=2;
    window.fetchFixturePart=(day,part)=>new Promise(res=>setTimeout(()=>res({response:rowsFor(day,part)}),day==='2026-12-20'&&part===0?2500:delays[part]));
    try{localStorage.clear()}catch(_){}
    const snaps=[];const order=()=>[...document.querySelectorAll('#list .lgh')].map(x=>x.getAttribute('data-lg'));
    const t0=Date.now();const iv=setInterval(()=>{const o=order().join(',');if(!snaps.length||snaps[snaps.length-1].o!==o)snaps.push({t:Date.now()-t0,o})},25);
    state.date=new Date('2026-12-19T12:00');state.tab='all';state.requesting=false;load();
    await new Promise(r=>setTimeout(r,1500));
    // Gün değiştir: 20 Ara'nın 0. parçası yavaş; hemen ardından 21 Ara'ya geç. 20 Ara'nın geç yanıtı 21 Ara'ya yazılmamalı.
    const snaps2start=snaps.length;
    state.date=new Date('2026-12-20T12:00');state.requesting=false;load();
    await new Promise(r=>setTimeout(r,300));
    state.date=new Date('2026-12-21T12:00');state.requesting=false;load();
    await new Promise(r=>setTimeout(r,3200));
    clearInterval(iv);
    const ids=state.data.map(m=>m.fixture.id);
    return {first:snaps.slice(0,snaps2start).filter(x=>x.o).map(x=>x.o),final21:order(),ids21:ids};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
