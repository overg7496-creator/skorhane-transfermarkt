// Madde 6 (21 Ara): TFF 1. Lig ana sayfada her zaman Süper Lig'in hemen altında; favori lig en üstte. Eski biçimli kayıt da (id boş, ad "1. Lig",
// ülke yok — canlıdan alınan ham biçim) doğru ad/ülke ve sıra ile gösterilir. Suudi "1. Lig" ile karışmaz. Ağ yok (simülasyon).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const res={};
  for(const width of [360,390,412,430]){
    const pg=await (await b.newContext({viewport:{width,height:900}})).newPage();const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
    await pg.route(/^https?:\/\//,r=>r.abort());await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);try{await pg.click('#skGuest',{timeout:3000});}catch(_){}
    res[width]=await pg.evaluate(()=>{
      const mk=(id,league,h,a,st='FT',g=[1,1],el=null)=>({fixture:{id,date:'2026-12-21T17:00:00Z',status:{short:st,elapsed:el}},league,teams:{home:{name:h},away:{name:a}},goals:{home:g[0],away:g[1]}});
      const data=[
        mk('1',{id:'',name:'1. Lig',code:'tur.2',season:2026,round:''},'Mardin 1969','Pendikspor'),
        mk('2',{id:307,code:'ksa.1',name:'Suudi Pro Lig',country:'Suudi Arabistan'},'Al Riyadh','Al Hilal'),
        mk('3',{id:'',code:'ksa.2',name:'1. Lig',country:'Suudi Arabistan'},'Al Jeel','Al Bukayriyah'),
        mk('4',{id:39,code:'eng.1',name:'Premier Lig',country:'İngiltere'},'Chelsea','Aston Villa','2H',[0,2],56),
        mk('5',{id:203,code:'tur.1',name:'Süper Lig',country:'Türkiye'},'Trabzonspor','Kocaelispor'),
        mk('6',{id:140,code:'esp.1',name:'La Liga',country:'İspanya'},'Athletic','Betis'),
        mk('7',{id:2,code:'uefa.champions',name:'UEFA Şampiyonlar Ligi',country:'Avrupa'},'Real','Inter'),
        mk('8',{id:204,name:'TFF 1. Lig',code:'tur.2',country:'Türkiye'},'Manisa FK','Sarıyer','2H',[6,2],88)];
      const heads=()=>[...document.querySelectorAll('#list .lgh')].map(x=>x.textContent.replace(/\s*☆|\s*★/g,'').replace(/\s+/g,' ').trim());
      const row=()=>{const g=[...document.querySelectorAll('#list .lg')].find(x=>/TFF 1\. Lig/.test(x.textContent));return g?{n:g.querySelectorAll('.m').length,text:g.textContent.replace(/\s+/g,' ')}:null};
      state.favLeagues.clear();state.data=data;state.tab='all';state.q='';state.date=new Date('2026-12-21T12:00');render();
      const r={normal:heads(),tff:row()};
      state.data=data.filter(m=>m.league.code!=='tur.1');render();r.noSuper=heads();
      state.data=data.concat([mk('9',{code:'gre.1',name:'Süper Lig'},'Asteras Tripoli','PAOK','NS',[null,null])]);render();r.greek=[...document.querySelectorAll('#list .lg')].map(g=>[g.querySelector('.lgh').textContent.replace(/\s*☆|\s*★/g,'').replace(/\s+/g,' ').trim(),g.querySelectorAll('.m').length]).filter(x=>/Süper Lig/.test(x[0]));
      state.favLeagues.add('İspanya|La Liga');state.data=data;render();r.fav=heads();state.favLeagues.clear();
      state.favLeagues.add('|1. Lig');render();r.oldFav=heads();state.favLeagues.clear();state.tab='live';render();r.live=heads();state.tab='all';
      r.overflow=document.documentElement.scrollWidth-innerWidth;return r;});
    res[width].errors=errors;await pg.close();
  }
  console.log(JSON.stringify(res));await b.close();
})();
