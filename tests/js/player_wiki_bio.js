// Madde 17: oyuncu profilinde Wikidata/Wikipedia biyografisi (doğum tarihi biçimleri, yalnız eksik alanı doldurma). Ağ yok.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
  const out=await pg.evaluate(async()=>{
    const r={};
    r.dates=['25 Şubat 2005','25 Şub 2005','2005-02-25','25.02.2005','Feb 25, 2005','bilinmiyor'].map(playerBirthISO);
    const calls=[];
    window.api=async(p)=>{calls.push(p);if(p.startsWith('/player-wiki-bio?'))return {matched:true,qid:'Q10',birthPlace:'Ankara',heightCm:176,about:'Arda Güler Türk futbolcudur.',aboutLang:'tr',wikiUrl:'https://tr.m.wikipedia.org/wiki/Arda_G%C3%BCler'};return {};};
    const it={name:'Arda Güler',team:'Real Madrid',pos:'Attacking Midfield'};
    cur={kind:'player',it,tab:'profil',info:{player:{name:'Arda Güler'},bio:{'Doğum Tarihi':'25 Şubat 2005','Yaş':21,'Boy':'1,75 m'},about:''},stats:null};
    showSheet();renderPlayer();await new Promise(r=>setTimeout(r,300));
    r.call=calls.find(c=>c.startsWith('/player-wiki-bio?'))||'';
    r.kv=[...document.querySelectorAll('#shBody .kv > div')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
    r.about=[...document.querySelectorAll('#shBody .pnote')].map(x=>x.innerText.replace(/\s+/g,' ').trim()).join('|');
    return r;
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
