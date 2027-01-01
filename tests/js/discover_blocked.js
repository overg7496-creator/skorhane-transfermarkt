// Görev 1: Keşfet — Instagram erişimi uygulama düzeyinde engelliyse doğru açıklama gösterilir (yanıt sahte; masaüstü Chromium).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:412,height:800}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,140)));
  await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
    if(/\/ig-feed/.test(u))return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify({posts:[],failed:[{account:'zpor',name:'ZPOR',error:'API access blocked.',code:200}],stale:[],blocked:{reason:'API access blocked.',code:200},status:'ig_app_blocked'})});
    return r.fulfill({status:404,body:''});});
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();window.SKDISCOVER.open();});
  await pg.waitForTimeout(1500);
  const t=await pg.evaluate(()=>{const n=document.querySelector('.kd-blocked');return n?n.innerText:''});
  console.log(JSON.stringify({errors,blocked:/Meta tarafından engelli/.test(t)&&/bütün hesapları aynı anda/.test(t),text:t.slice(0,200)}));await b.close();
})();
