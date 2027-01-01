// Ekran denetimi (19 Ara, 27 Ara): olay oyuncularının eksik fotoğrafı için oyuncu başına istek atılmaz; hepsi TEK istekte sorulur. İstek düşerse
// 15 saniye sonraki çizimde yeniden denenir; yanıtta fotoğrafı olmayan oyuncu bir daha sorulmaz.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(async()=>{
    const calls=[];let fail=true;
    api=async path=>{calls.push(path);if(path.startsWith('/player-photos')){if(fail)throw new Error('HTTP 503');return {photos:{'enis destan|konyaspor':{photo:'https://img.example/enis.png'}}}}return {}};
    renderMatch=()=>{};
    const m={fixture:{id:'t1',date:'2026-12-19T10:30:00Z',status:{short:'FT'}},league:{code:'tur.1',season:2026},teams:{home:{name:'Konyaspor'},away:{name:'Eyüpspor'}},
      events:[{type:'Goal',player:{name:'Enis Destan',team:{name:'Konyaspor'}}},{type:'subst',player:{name:'Halil İbrahim Balta',team:{name:'Eyüpspor'}}}],lineups:[]};
    const my={kind:'match',data:m,base:m};cur=my;const n=()=>{const c=calls.splice(0);return [c.length,c.filter(x=>x.startsWith('/player-photos')).length,c[0]?decodeURIComponent(c[0].split('list=')[1]||''):'']};
    await loadMatchEventPhotos(my);const first=n();
    await loadMatchEventPhotos(my);const soon=n();          // hemen ardından gelen çizim yeni istek atmaz
    fail=false;my.eventPhotoNext=Date.now()-1;
    await loadMatchEventPhotos(my);const second=n(),photos=m.events.map(e=>e.player.image_url||'');
    await loadMatchEventPhotos(my);const third=n();          // bulunamayan oyuncu yeniden sorulmaz
    return {first,soon,second,third,photos};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
