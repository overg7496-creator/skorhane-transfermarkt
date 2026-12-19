// Arama ekranı (19 Ara): tek temizle düğmesi (tarayıcının yerleşik ✕'i gizli), temizle düğmesi ≥44 px dokunma alanı,
// (yerleşik ✕ gizleme CSS'i Python tarafında denetlenir; ekran görüntüsüyle doğrulandı), "Tümü" başlığı sayfa başlığını ("Arama") tekrarlamaz.
const {chromium}=require('playwright');
(async()=>{
  const out={};
  for(const [name,bt] of [['chromium',chromium]]){
    let b;try{b=await bt.launch();}catch(e){out[name]={skipped:String(e.message).slice(0,80)};continue;}
    const pg=await b.newPage({viewport:{width:390,height:844}});await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
    await pg.evaluate(()=>{try{const a=document.getElementById('skAuth');if(a)a.remove()}catch(_){};openSearch();});
    await pg.waitForTimeout(200);
    await pg.fill('#psq','gul');await pg.waitForTimeout(150);
    out[name]=await pg.evaluate(()=>{
      const i=document.getElementById('psq'),c=document.getElementById('psclr'),r=c.getBoundingClientRect();
      return {title:document.getElementById('shTitle').textContent,head:document.querySelector('#psh b').textContent,
        clearVisible:!c.hidden,clearW:Math.round(r.width),clearH:Math.round(r.height)};
    });
    out[name].errors=errors.length;await b.close();
  }
  console.log(JSON.stringify(out));
})();
