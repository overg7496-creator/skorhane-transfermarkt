// Madde 4 (21 Ara): UEFA, FIFA ve Medya yan menüde; Futbol Merkezi'nde bu kartlar yok; geri tuşu. Ağ yok, 360 px.
const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const pg=await b.newPage({viewport:{width:360,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
const out=await pg.evaluate(async()=>{const wait=ms=>new Promise(r=>setTimeout(r,ms));['skAuth','splash'].forEach(id=>{const e=document.getElementById(id);if(e)e.remove()});
  window.api=async p=>({available:false,message:'test'});
  const r={};const openMenu=async()=>{document.getElementById('menuBtn').click();await wait(150);};
  await openMenu();
  const rows=[...document.querySelectorAll('#drawerContent .drawer-item[data-drawer-action]')];
  r.rows=rows.map(x=>x.dataset.drawerAction);
  const fmt=x=>({ico:!!x.querySelector(':scope > .ico'),title:(x.querySelector(':scope > span:not(.ico)')||{}).firstChild?.textContent||'',sub:(x.querySelector('small')||{}).innerText||'',h:Math.round(x.getBoundingClientRect().height)});
  r.fmt=Object.fromEntries(['hub','uefa','fifa','media','settings'].map(a=>[a,fmt(document.querySelector('#drawerContent [data-drawer-action="'+a+'"]'))]));
  r.nav={};
  for(const a of ['uefa','fifa','media']){
    await openMenu();document.querySelector('#drawerContent [data-drawer-action="'+a+'"]').click();await wait(150);
    r.nav[a]={kind:cur.kind,page:cur.page,title:document.getElementById('shTitle').innerText,sheetOpen:!document.getElementById('sheet').hidden,drawerClosed:!document.body.classList.contains('drawer-open')};
    document.getElementById('shBack').click();await wait(150);
    r.nav[a].afterBack=cur?cur.kind+':'+(cur.page||''):'none';r.nav[a].sheetOpenAfterBack=!document.getElementById('sheet').hidden;
  }
  // Futbol Merkezi'nde kalan kartlar
  await openMenu();document.querySelector('#drawerContent [data-drawer-action="hub"]').click();await wait(150);
  r.hubCards=[...document.querySelectorAll('#shBody .ds-hd h3')].map(x=>x.innerText);
  // Merkez içinden açılan sayfada geri → merkez
  openHub('nt');await wait(50);document.getElementById('shBack').click();await wait(100);r.hubBack=cur.kind+':'+cur.page;
  r.overflow=document.documentElement.scrollWidth>innerWidth+1;
  return r;});
out.errors=errors;console.log(JSON.stringify(out));await b.close();})();
