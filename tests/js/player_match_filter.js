// Madde 6 (20 Ara): oyuncu profili "Maçlar" sekmesindeki müsabaka süzgeci düğmeleri tıklanamıyordu. Kök neden: işleyici yalnız
// "change" dinleyicisindeydi (<button> change olayı üretmez). Bu test gerçek fare tıklamasıyla (page.click) her düğmeyi dener.
// Ağ kapalı, masaüstü Chromium 360 ve 430 px (gerçek Android testi değildir).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const res={};
  for(const width of [360,430]){
    const pg=await b.newPage({viewport:{width,height:800}});await pg.emulateMedia({reducedMotion:'reduce'});/* sekme geçişinin kısa ömürlü içerik kopyası sayıma girmesin */await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();
      const y=new Date().getFullYear(),m=new Date().getMonth(),base=new Date(Date.UTC(m>=6?y:y-1,9,1)).getTime();
      const mk=(i,code,name,rating)=>({id:'m'+i,date:new Date(base+i*6*86400e3).toISOString(),league:{code,name},leagueCode:code,home:'Galatasaray',away:'Rakip '+i,homeGoals:2,awayGoals:1,minutes:90,started:true,starter:true,rating});
      const matches=[];let i=0;for(let k=0;k<6;k++)matches.push(mk(i++,'tur.1','Türkiye Süper Lig',7.1));for(let k=0;k<3;k++)matches.push(mk(i++,'uefa.champions','UEFA Champions League',6.8));matches.push(mk(i++,'tur.cup','Türkiye Kupası',null));
      matches.push({...mk(i++,'','UEFA Nations League A',7.4),leagueCode:'',league:'UEFA Nations League A'});
      matches.sort((a,b)=>b.date.localeCompare(a.date));
      window.api=async()=>({});showSheet();
      cur={kind:'player',it:{name:'Barış Alper Yılmaz',tm:'1'},info:{bio:{}},infoLoaded:true,statsLoaded:true,stats:{recentMatches:matches},tab:'maclar',
        pitchRecentMatches:matches,pitchRecentEnrichmentAttempted:true,pitchRecentEnrichmentAttempts:3,pitchRecentCompetition:'all',pitchRecentError:''};
      renderPlayer();});
    await pg.waitForTimeout(150);
    const r={};
    const state=()=>pg.evaluate(()=>({on:[...document.querySelectorAll('#shBody .pmc.on')].map(x=>x.innerText.replace(/\s+/g,' ').trim()),aria:[...document.querySelectorAll('#shBody .pmc[aria-selected="true"]')].length,
      titles:[...document.querySelectorAll('#shBody .player-match-summary .ds-hd small')].map(x=>x.innerText.trim()),cards:document.querySelectorAll('#shBody .player-match-row').length,
      overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth+1}));
    r.chips=await pg.evaluate(()=>[...document.querySelectorAll('#shBody .pmc')].map(x=>x.innerText.replace(/\s+/g,' ').trim()));
    r.initial=await state();r.steps=[];
    const n=r.chips.length;
    for(let k=1;k<n;k++){await pg.click('#shBody .pmc >> nth='+k);await pg.waitForTimeout(80);r.steps.push(await state());}
    await pg.click('#shBody .pmc >> nth=0');await pg.waitForTimeout(80);r.back=await state();
    // Klavye: Enter ile de seçilir (button doğal davranışı)
    await pg.focus('#shBody .pmc >> nth=2');await pg.keyboard.press('Enter');await pg.waitForTimeout(80);r.keyboard=await state();
    r.errors=errors;res['w'+width]=r;await pg.close();
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
