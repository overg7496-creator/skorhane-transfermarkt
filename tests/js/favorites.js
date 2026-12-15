// P2: favoriler — ekle / kaldır / yeniden aç (sayfa yenileme) / tekrar oluşmaması; lig favorisi; eski kayıtlarla uyum.
// Masaüstü Chromium (çevrimdışı). Bulut eşitlemesi giriş gerektirdiği için burada yalnız birleştirme işlevi sınanır.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext();const pg=await ctx.newPage();const errors=[];
  pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out={};
  out.add=await pg.evaluate(()=>{localStorage.removeItem(PLAYER_FAV_STORAGE_KEY);
    togglePlayerFavorite({name:'Victor Osimhen',tm:'401923',team:'Galatasaray'});
    // aynı oyuncu başka ekrandan: adla (Transfermarkt kimliksiz) ve ESPN kimliğiyle
    const viaName=isPlayerFavorite({name:'Victor Osimhen'}),viaTm=isPlayerFavorite({name:'V. Osimhen',tm:'401923'});
    return {count:readPlayerFavorites().length,viaName,viaTm}});
  await pg.reload();await pg.waitForTimeout(400);
  out.reopen=await pg.evaluate(()=>({count:readPlayerFavorites().length,fav:isPlayerFavorite({name:'Victor Osimhen',tm:'401923'})}));
  out.remove=await pg.evaluate(()=>{togglePlayerFavorite({name:'Victor Osimhen'});return readPlayerFavorites().length});
  out.legacyDedupe=await pg.evaluate(()=>{localStorage.setItem(PLAYER_FAV_STORAGE_KEY,JSON.stringify([{id:'Victor Osimhen',name:'Victor Osimhen'},{id:'401923',name:'Victor Osimhen',tm:'401923'},{id:'Mauro Icardi',name:'Mauro Icardi'}]));return readPlayerFavorites().map(r=>r.name)});
  out.sameNameDifferentTm=await pg.evaluate(()=>{localStorage.setItem(PLAYER_FAV_STORAGE_KEY,JSON.stringify([{id:'tm:1',name:'Ali Yılmaz',tm:'1'},{id:'tm:2',name:'Ali Yılmaz',tm:'2'}]));return readPlayerFavorites().length});
  out.league=await pg.evaluate(()=>{state.favLeagues.clear();state.favLeagues.add('Türkiye|Süper Lig');saveFavLeagues();const twice=isFavLeagueKey('Turkiye|Super Lig');removeFavLeagueKey('Türkiye|Süper Lig');saveFavLeagues();return {twice,after:JSON.parse(localStorage.getItem(FAV_LEAGUE_KEY)).length}});
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
