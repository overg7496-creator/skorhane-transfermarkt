// Arama vitrini ön yüklemesi (22 Ara, ekran gezgini buldu): iki kol, sayfa açıkken 1,5 sn bekleyip son işi birlikte almaya çalışınca
// ikincisi "job is not a function" hatası veriyordu. Tek ve çift iş sayısında, bekleme varken her iş tam bir kez çalışmalı.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch(),pg=await b.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
  const out=await pg.evaluate(async()=>{
    const real=window.setTimeout;window.setTimeout=(f,ms,...a)=>real(f,ms>=1000?1:ms,...a);
    const runs=[];
    for(const skip of [0,1]){
      SEARCH_SHOWCASE_PLAYER_CACHE.clear();SEARCH_SHOWCASE_ENTITY_CACHE.clear();localStorage.removeItem('skorhane.searchShowcase.tried');
      if(skip)SEARCH_SHOWCASE_PLAYER_CACHE.set(searchShowcaseNameKey(SEARCH_EXAMPLES.player[0]),{name:'x'});
      let calls=0;window.api=async()=>{calls++;return {items:[]}};
      sheetOpen=true;cur={kind:'match',data:null,tab:'ozet'};
      let error='';try{await prefetchSearchShowcase()}catch(e){error=String(e&&e.message||e)}
      sheetOpen=false;cur=null;
      runs.push({calls,error});
    }
    return {runs,total:SEARCH_EXAMPLES.player.length+SEARCH_EXAMPLES.coach.length+SEARCH_EXAMPLES.team.length};
  });
  console.log(JSON.stringify(out));await b.close();
})();
