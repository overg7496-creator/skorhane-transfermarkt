// Erişilebilirlik (19 Ara): ana sayfa sekmeleri/tarihleri rol, odak ve klavye ile çalışmalı; liste yıldızları düğme olmalı.
const {chromium}=require('playwright');const fs=require('fs'),zlib=require('zlib'),path=require('path');
(async()=>{
  const rows=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname,'..','fixtures','fixtures_day_2026-12-19.json.gz'))).toString());
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:390,height:844}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.clock.setFixedTime(new Date('2026-12-19T20:00:00+03:00'));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);
  await pg.evaluate(input=>{try{const a=document.getElementById('skAuth');if(a)a.remove()}catch(_){}state.date=new Date('2026-12-19T12:00:00+03:00');state.data=dedupe(input);state.loading=false;state.tab='all';render();},rows);
  await pg.waitForFunction(()=>document.querySelector('#tabs>.t[role="tab"]')&&document.querySelector('#list .fav[data-id][role]'),null,{timeout:15000}).catch(()=>{}); // yük altında sabit süre yetmiyordu
  await pg.waitForTimeout(150);
  const before=await pg.evaluate(()=>({
    tablist:document.querySelector('#tabs').getAttribute('role'),
    tabs:[...document.querySelectorAll('#tabs>.t')].map(t=>[t.dataset.k,t.getAttribute('role'),t.getAttribute('aria-selected'),t.getAttribute('tabindex')]),
    favLabel:document.querySelector('#tabs [data-k="fav"]').getAttribute('aria-label'),
    dates:document.querySelector('#dates').getAttribute('role')+'|'+document.querySelectorAll('#dates>[role=tab][tabindex="0"]').length,
    star:(()=>{const s=document.querySelector('#list .fav[data-id]');return s?[s.getAttribute('role'),s.getAttribute('tabindex'),s.getAttribute('aria-pressed')]:null})(),
    lgstar:(()=>{const s=document.querySelector('#list .lgstar');return s?[s.getAttribute('role'),s.getAttribute('tabindex')]:null})()
  }));
  await pg.focus('#tabs [data-k="all"]');await pg.keyboard.press('ArrowRight');
  const focused=await pg.evaluate(()=>document.activeElement&&document.activeElement.dataset.k);
  await pg.keyboard.press('Enter');await pg.waitForTimeout(200);
  const after=await pg.evaluate(()=>({tab:state.tab,selected:[...document.querySelectorAll('#tabs>[aria-selected="true"]')].map(t=>t.dataset.k)}));
  console.log(JSON.stringify({before,focused,after,errors}));await b.close();
})();
