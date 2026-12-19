// Ekran denetimi (19 Ara): takım fotoğraf haritası alınamazsa olay oyuncuları için tek tek /pitch-player-photo istekleri
// atılmamalı; harita sonraki çizimde yeniden denenmeli ve gelince fotoğraflar haritadan doldurulmalı.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(async()=>{
    const calls=[];let fail=true;
    api=async path=>{calls.push(path.split('?')[0]);if(path.startsWith('/pitch-team-player-photos')){if(fail)throw new Error('HTTP 503');return {photos:{'enis destan':'https://img.example/enis.png','halil ibrahim balta':'https://img.example/halil.png'}}}return {photo:'https://img.example/x.png'}};
    renderMatch=()=>{};
    const m={fixture:{id:'t1',date:'2026-12-19T10:30:00Z',status:{short:'FT'}},league:{code:'tur.1',season:2026},teams:{home:{name:'Konyaspor'},away:{name:'Eyüpspor'}},
      events:[{type:'Goal',player:{name:'Enis Destan',team:{name:'Konyaspor'}}},{type:'subst',player:{name:'Halil İbrahim Balta',team:{name:'Eyüpspor'}}}],lineups:[]};
    const my={kind:'match',data:m,base:m};cur=my;
    await loadMatchEventPhotos(my);
    const first={perPlayer:calls.filter(x=>x==='/pitch-player-photo').length,teamMaps:calls.filter(x=>x==='/pitch-team-player-photos').length,mapsReset:my.eventTeamPhotoMaps===null};
    calls.length=0;fail=false;
    await loadMatchEventPhotos(my);
    const second={perPlayer:calls.filter(x=>x==='/pitch-player-photo').length,teamMaps:calls.filter(x=>x==='/pitch-team-player-photos').length,photos:m.events.map(e=>e.player.image_url||'')};
    return {first,second};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
