// Kullanıcı profili (üç çizgili menü → Profil): yeni tasarım, misafir fotoğrafı kalıcı (yerel), taşma yok, eski işlevler duruyor.
// Masaüstü Chromium; 360 ve 412 px mobil boyut taklidi. Ağ taklit edilir.
const {chromium}=require('playwright');
const file=process.argv[2];
(async()=>{
  const b=await chromium.launch();const out={};
  for(const w of [360,412]){
    const ctx=await b.newContext({viewport:{width:w,height:800}});const pg=await ctx.newPage();const errors=[];
    pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,140)));
    await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:')||u.startsWith('blob:'))return r.continue();return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'})});
    await pg.goto('file://'+file);await pg.waitForTimeout(400);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();});
    await pg.evaluate(()=>{openDrawer();drawerView='profile';renderDrawer();});
    await pg.waitForTimeout(400);
    const r1=await pg.evaluate(()=>{const root=document.querySelector('.sk-prof2');const t=root?root.innerText:'';return {hero:!!document.querySelector('.sk-hero'),chips:document.querySelectorAll('.sk-chip').length,login:/Giriş yap/.test(t),favs:/FAVORİ OYUNCULARIM|Favori oyuncularım/i.test(t),photoBtn:!!document.getElementById('skGuestPhoto')}});
    // misafir fotoğrafı: 300x200 PNG üret ve yükle
    const png=await pg.evaluate(()=>{const c=document.createElement('canvas');c.width=300;c.height=200;const g=c.getContext('2d');g.fillStyle='#e33';g.fillRect(0,0,300,200);return c.toDataURL('image/png').split(',')[1];});
    await pg.setInputFiles('#skGuestPhoto',{name:'a.png',mimeType:'image/png',buffer:Buffer.from(png,'base64')});
    await pg.waitForTimeout(700);
    const r2=await pg.evaluate(()=>{const img=document.querySelector('.sk-hero .sk-ava img');let saved='';try{saved=(JSON.parse(localStorage.getItem('skorhane.profile.local.v1')||'{}').avatar||'')}catch(_){}return {img:!!img,savedLen:saved.length,isJpeg:saved.startsWith('data:image/jpeg')}});
    await pg.reload();await pg.waitForTimeout(400);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();openDrawer();drawerView='profile';renderDrawer();});await pg.waitForTimeout(300);
    const r3=await pg.evaluate(()=>!!document.querySelector('.sk-hero .sk-ava img'));
    const overflow=await pg.evaluate(()=>{const d=document.querySelector('.sk-prof2');if(!d)return null;return [...d.querySelectorAll('*')].some(el=>{const r=el.getBoundingClientRect();return r.right>window.innerWidth+1})});
    out[w]={...r1,...r2,persistedAfterReload:r3,overflow,errors};
    await ctx.close();
  }
  console.log(JSON.stringify(out));await b.close();
})();
