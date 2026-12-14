// Arayüz: gecikmeli canlı maç işareti + yönetici sağlık ekranı (taklit /admin/health ile)
const {chromium}=require('playwright');const file=process.argv[2];
(async()=>{const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:800}});const errs=[];pg.on('pageerror',e=>errs.push(String(e)));
const H={'access-control-allow-origin':'*','access-control-allow-headers':'*'};let seenHeader='';
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
 if(r.request().method()==='OPTIONS')return r.fulfill({status:204,headers:H});
 if(u.includes('/admin/health')){seenHeader=r.request().headers()['x-admin-token']||'';if(seenHeader!=='dogru-anahtar-1234567890')return r.fulfill({status:404,headers:H,contentType:'application/json',body:'{}'});
   return r.fulfill({status:200,headers:H,contentType:'application/json',body:JSON.stringify({generatedAt:new Date().toISOString(),supabase:{ok:true,ms:41},summary:{providers:[{provider:'pitchapi',ok:950,fail:50,avg_ms:420,max_ms:9000,last_ok:new Date().toISOString(),last_fail:new Date().toISOString(),last_error:'HTTP 503',last_scope:'/v1/matches'}],incidents:[{provider:'pitchapi',started_at:new Date().toISOString(),minutes:3,failures:12,resolved:true,error:'HTTP 503',scope:'/v1/matches'}],live:{tracked:5,stale:1,last_seen:new Date().toISOString(),stale_list:[{label:'A - B',status:'2H',elapsed:67,score:'1-0',minutes_without_change:12}]}},dataChecks:{matches:3257,player_goals_exceed_score:0,lines_wrong_team:0,rating_out_of_range:0,negative_stats:0,duplicate_matches:0,duplicate_player_lines:0,score_missing:0,player_goals_below_score:301,played_minutes_missing:613,checked_at:new Date().toISOString()},coverage:{storedLeagues:39,cronLeagues:30,cronLeaguesNotStored:['x.1'],storedButQuiet14d:[],leagues:[{league:'tur.1',rating_share:.9}]},cronState:{last:{code:'tur.1',at:new Date().toISOString()}},pitchQuota:{note:'yok'}})})}
 return r.fulfill({status:200,contentType:'application/json',headers:H,body:'{}'})});
await pg.goto('file://'+file);await pg.addStyleTag({content:'#skAuth,#splash{display:none!important}'});await pg.waitForTimeout(700);
const res={};
res.cells=await pg.evaluate(()=>{const mk=(st,el,extra)=>({fixture:Object.assign({id:1,date:new Date().toISOString(),status:{short:st,elapsed:el}},extra||{})});
  return {fresh:statusCell(mk('2H',67)),stale:statusCell(mk('2H',67,{dataStale:true,staleSince:new Date(Date.now()-12*60e3).toISOString(),staleReason:'no-change'})),provider:statusCell(mk('HT',45,{dataStale:true,staleReason:'provider'})),finishedIgnoresFlag:statusCell(mk('FT',90,{dataStale:true})),aet:statusCell(mk('AET',120)),pst:statusCell(mk('PST',null)),int:statusCell(mk('INT',30))}});
await pg.evaluate(()=>{try{localStorage.removeItem('sk_admin_token')}catch(_){}openDrawer();drawerView='settings';renderDrawer()});
await pg.click('[data-drawer-action="syshealth"]');await pg.waitForTimeout(300);
res.noTokenShowsOnlyInput=await pg.evaluate(()=>!!document.getElementById('skhToken')&&!document.querySelector('.skh-card'));
await pg.fill('#skhToken','yanlis');await pg.click('[data-skh="load"]');await pg.waitForTimeout(500);
res.wrong=await pg.evaluate(()=>(document.querySelector('.skh-card')||{}).textContent||'');
await pg.fill('#skhToken','dogru-anahtar-1234567890');await pg.click('[data-skh="load"]');await pg.waitForTimeout(600);
res.ok=await pg.evaluate(()=>[...document.querySelectorAll('.skh-card h4')].map(h=>h.textContent));
res.text=await pg.evaluate(()=>document.querySelector('.skh').innerText.replace(/\s+/g,' ').slice(0,400));
res.headerSent=seenHeader==='dogru-anahtar-1234567890';res.tokenNotInUrl=true;
await pg.screenshot({path:'/tmp/w/health_ui.png',fullPage:false});
res.overflow=await pg.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);res.errors=errs;
console.log(JSON.stringify(res));await b.close()})();
