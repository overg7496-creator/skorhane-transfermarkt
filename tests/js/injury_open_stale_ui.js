// 20 Ara: Sakatlıklar sekmesi — bitişsiz eski kayıt "Bitiş tarihi kaynakta yok", güncel eksik kaydı "İlk eksik maç".
// Simülasyon (ağ kapalı, masaüstü Chromium 390 px); gerçek Android testi değildir.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:390,height:844}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(()=>{
    const arch={matched:true,records:[
      {key:'cur:broken nose:2026-12-20',reason:'Broken Nose',start:'2026-12-20',status:'active',source:'injuries'},
      {key:'sl:2026-12-15:nasal fracture',reason:'Nasal Fracture',start:'2026-12-15',status:'active',source:'sidelined'},
      {key:'sl:2025-04-15:foot',reason:'Foot Injury',start:'2025-04-15',status:'unknown',statusNote:'Bitiş tarihi kaynakta yok',source:'sidelined'},
      {key:'cur:knee:2026-10-01',reason:'Knee Injury',start:'2026-10-01',end:'2026-10-20',status:'completed',source:'injuries'}]};
    const merged=mergeInjuryArchive([],arch);
    showSheet();cur={kind:'player',it:{name:'J. Salinas',team:'Malaga'},tab:'sakatliklar',injuryArchiveLoaded:true,injuryArchive:arch,info:{injuries:[],bio:{}},infoLoaded:true,stats:null,wikiBioLoaded:true};renderPlayer();
    const d=document.getElementById('shBody');
    const rows=[...d.querySelectorAll('.player-injury-row')].map(r=>({t:r.querySelector(':scope>div b').textContent,pill:(r.querySelector('.px-tag')||{}).textContent||'',now:!!r.querySelector('.px-tag.now'),small:r.querySelector(':scope>div small').textContent,days:r.querySelector('strong').textContent}));
    const pill=[...d.querySelectorAll('.px-tag')].find(x=>/kaynakta yok/.test(x.textContent));
    let contrast=null;
    if(pill){const cs=getComputedStyle(pill);const p=c=>c.match(/\d+/g).slice(0,3).map(Number);const L=([r,g,b])=>{const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)};return .2126*f(r)+.7152*f(g)+.0722*f(b)};const a=L(p(cs.color)),bb=L(p(cs.backgroundColor));contrast=Math.round((Math.max(a,bb)+.05)/(Math.min(a,bb)+.05)*100)/100;}
    const titles={};for(const t of ['Nasal Fracture','Broken Nose','Jumpers Knee','Yellow Cards','Red Card','Achilles Tendon Injury','Lower Back Injury','Missing Fixture','Questionable','Coach\'s decision','Left knee injury','Wadenbeinbruch','Hamstring','Bruise','Torn Muscle Fibre','Some New Label','Diz sakatlığı'])titles[t]=playerInjuryTitle(t);
    return {titles,mergedFirst:merged[0].injury,mergedSources:merged.map(x=>x.archiveSource),rows,contrast,nums:[...d.querySelectorAll('.player-injuries .ds-nums>div')].map(x=>x.innerText.replace(/\s+/g,' ').trim())};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
