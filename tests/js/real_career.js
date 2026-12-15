// GERÇEK VERİ: Kariyer sekmesi — PitchAPI güncel sezon verisi aynı Transfermarkt satırında (canlı Worker + Supabase, yalnız okuma).
// Masaüstü Chromium 412 px; gerçek Android testi değildir.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const ctx=await b.newContext({viewport:{width:412,height:915}});
  const pg=await ctx.newPage();const pageErrors=[];pg.on('pageerror',e=>pageErrors.push(String(e.message||e).slice(0,200)));
  await pg.goto('file://'+file);await pg.waitForTimeout(2500);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const waitFor=async(fn,limit,arg)=>{const s=Date.now();while(Date.now()-s<limit){if(await pg.evaluate(fn,arg))return Date.now()-s;await pg.waitForTimeout(250);}return null;};
  const players=[['Victor Osimhen','401923','Galatasaray'],['Harry Kane','132098','Bayern Munich'],['Kylian Mbappé','342229','Real Madrid'],['Franco Mastantuono','1057316',''],['Emrecan Bulut','1050797',''],['Jérémy Jacquet','1004301',''],['Dembo Sylla','1049151',''],['Yusuf Sertkaya','1017774',''],['Santiago Castañeda','1005509','']];
  for(const [name,tm,team] of players){
    const r={name,tm};
    try{
      await pg.evaluate(p=>{showSheet();openPlayer(p)},{name,tm,team});
      await waitFor(()=>!!(cur&&cur.info),25000);await pg.waitForTimeout(1500);
      await pg.evaluate(()=>{const el=document.querySelector('[data-pt="kariyer"]');if(el)el.click()});
      await waitFor(()=>!!(cur&&cur.seasonPitch&&!cur.seasonPitch.loading),20000);await pg.waitForTimeout(1500);
      Object.assign(r,await pg.evaluate(()=>{
        const seasons=(cur.info&&cur.info.seasons)||(cur.stats&&cur.stats.seasons)||[];
        const yr=Math.max(0,...seasons.map(s=>careerSeasonYear(s['Sezon'])));
        const tmCur=seasons.filter(s=>careerSeasonYear(s['Sezon'])===yr).map(s=>({s:s['Sezon'],t:s['Takım'],m:s['Maç'],g:s['Gol'],a:s['Asist'],min:s['Toplam Dakika'],comps:(s.comps||[]).map(c=>c.id+':'+c.m).join(',')}));
        const cards=[...document.querySelectorAll('#shBody .player-career-season-card')].slice(0,3).map(c=>c.innerText.replace(/\s+/g,' ').slice(0,330));
        return {pitchRows:(cur.seasonPitch.rows||[]).map(x=>x.league+' '+x.team+' '+x.apps+'m/'+x.goals+'g '+x.tmCompId),report:(cur.careerSyncReport||[]).map(x=>x.league+':'+x.status),tmCurrent:tmCur,
          separateCard:!!document.querySelector('#shBody .season-pitch-card'),firstCards:cards};
      }));
    }catch(e){r.error=String(e.message||e).slice(0,200)}
    console.log(JSON.stringify(r));
  }
  console.log(JSON.stringify({pageErrors}));
  await b.close();
})();
