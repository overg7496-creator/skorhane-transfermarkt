// Görev 11: Oyuncu Keşif Merkezi'nde lig ve oyuncu arama kutusu yazarken yeniden oluşturulmamalı (telefonda klavye kapanıyordu).
// Ağ yok (çevrimdışı katalog); masaüstü Chromium 412 px — gerçek Android klavyesi değildir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:915}})).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/workers\.dev|supabase\.co/,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(800);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();openScouting();});
  await pg.waitForTimeout(600);
  await pg.evaluate(()=>{scoutPanel('lg');});
  const out={errors};
  // Lig arama
  await pg.evaluate(()=>{const i=document.querySelector('[data-scout-league-query]');i.__mark='orig';i.focus();});
  let sameAll=true,focusAll=true;
  for(const ch of 'super lig'){await pg.keyboard.type(ch);await pg.waitForTimeout(160);
    const st=await pg.evaluate(()=>{const i=document.querySelector('[data-scout-league-query]');return {same:!!i&&i.__mark==='orig',focus:document.activeElement===i}});
    sameAll=sameAll&&st.same;focusAll=focusAll&&st.focus;}
  out.leagueInputKept=sameAll;out.leagueFocusKept=focusAll;
  out.leagueValue=await pg.evaluate(()=>document.querySelector('[data-scout-league-query]').value);
  out.leagueList=await pg.evaluate(()=>[...document.querySelectorAll('.sc-lglist .sc-lg b')].map(x=>x.textContent).slice(0,5));
  // Oyuncu arama
  await pg.evaluate(()=>scoutPanel(''));
  await pg.evaluate(()=>{const i=document.querySelector('[data-scout-query]');i.__mark='orig';i.focus();});
  let s2=true,f2=true;
  for(const ch of 'osimhen'){await pg.keyboard.type(ch);await pg.waitForTimeout(160);
    const st=await pg.evaluate(()=>{const i=document.querySelector('[data-scout-query]');return {same:!!i&&i.__mark==='orig',focus:document.activeElement===i}});
    s2=s2&&st.same;f2=f2&&st.focus;}
  out.playerInputKept=s2;out.playerFocusKept=f2;
  out.playerValue=await pg.evaluate(()=>document.querySelector('[data-scout-query]').value);
  // "Daha fazla" düğmesi tek dinleyici: iki render sonrası bir tık durumu bir kez değiştirir
  out.showMoreSingle=await pg.evaluate(()=>{cur.rows=Array.from({length:30},(_,i)=>({id:'p'+i,name:'P'+i,code:'tur.1',team:'T',value:30-i}));cur.total=80;cur.query='';cur.loading=false;cur.error='';renderScouting();renderScouting();const btn=document.querySelector('#shBody [data-scout-show-more]');if(!btn)return 'no-button';let n=0;const old=loadScouting;loadScouting=()=>{n++};btn.click();loadScouting=old;return n===1;});
  console.log(JSON.stringify(out));await b.close();
})();
