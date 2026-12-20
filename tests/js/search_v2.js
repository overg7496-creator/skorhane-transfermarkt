// Görev 12: arama sayfası — kutu yazarken korunur, temizle düğmesi, türe göre başlık, sonuç kartı ad/takım/mevki ayrı,
// boş ve hata durumları. Arama yanıtları sahte (simülasyon); masaüstü Chromium 360 px.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:800}});const errors=[];
  pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,140)));
  let fail=false;
  await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
    if(!/workers\.dev/.test(u))return r.fulfill({status:404,body:''});
    const url=new URL(u);if(url.pathname!=='/search')return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'});
    if(fail)return r.fulfill({status:503,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{"error":"x"}'});
    const q=url.searchParams.get('q'),t=url.searchParams.get('type');
    const items=q==='zzzz'?[]:t==='team'?[{name:'Galatasaray',country:'Turkey',league:'Süper Lig',code:'tur.1',id:'432'}]:[{name:'Arda Güler',team:'Real Madrid',pos:'Attacking Midfield',nationality:'Türkiye',tm:'861410'}];
    return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify({items})});});
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
  await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();openSearch();});
  await pg.waitForTimeout(300);
  await pg.evaluate(()=>{const i=document.getElementById('psq');i.__m='o';i.focus();});
  for(const ch of 'arda')await pg.keyboard.type(ch,{delay:60});
  await pg.waitForTimeout(900);
  const r1=await pg.evaluate(()=>{const i=document.getElementById('psq');const row=document.querySelector('#psr .ps2-row');return {kept:i.__m==='o'&&document.activeElement===i,head:(document.getElementById('psh')||{}).innerText||'',clearShown:!document.getElementById('psclr').hidden,row:row?row.innerText.replace(/\s+/g,' | '):'',overflow:document.documentElement.scrollWidth>window.innerWidth+1}});
  await pg.click('#psclr');await pg.waitForTimeout(200);
  const r2=await pg.evaluate(()=>({value:document.getElementById('psq').value,focus:document.activeElement===document.getElementById('psq'),empty:/adı yaz/.test(document.getElementById('psr').innerText)||!!document.querySelector('#pst .skv-card')}));
  await pg.keyboard.type('zzzz');await pg.waitForTimeout(900);
  const r3=await pg.evaluate(()=>document.getElementById('psr').innerText.replace(/\s+/g,' '));
  fail=true;await pg.evaluate(()=>{const i=document.getElementById('psq');i.value='';i.dispatchEvent(new Event('input',{bubbles:true}));});
  await pg.keyboard.type('kane');await pg.waitForTimeout(2500);
  const r4=await pg.evaluate(()=>({text:document.getElementById('psr').innerText.replace(/\s+/g,' '),retry:!!document.querySelector('[data-ps-retry]')}));
  await pg.evaluate(()=>document.querySelector('[data-st="team"]').click());await pg.waitForTimeout(200);
  const r5=await pg.evaluate(()=>(document.getElementById('psh')||{}).innerText||'');
  console.log(JSON.stringify({errors,r1,r2,r3,r4,r5}));await b.close();
})();
