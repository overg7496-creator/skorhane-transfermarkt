// Madde 3 (21 Ara): arama ekranı. Ağ yok (görseller bilerek yüklenemez → baş harfli yer tutucu görünmeli, kırık görsel olmamalı).
// 360/390/412/430 px, koyu/açık tema. Masaüstü Chromium; gerçek Android cihaz testi değildir.
const {chromium}=require('playwright');
const file=process.argv[2],shotDir=process.argv[3]||'';
const DATA={
  player:[{name:'Arda Güler',team:'Real Madrid',pos:'M',tm:'861410',photo:'https://img.example.invalid/861410.jpg',photos:['https://img.example.invalid/861410.jpg']},{name:'Mauro Icardi',team:'_Free Agent Soccer',pos:'F',tm:'68863'}],
  team:[{name:'Fenerbahce',id:'436',code:'tur.1',team:'Turkish association football club',logo:'https://img.example.invalid/436.png'}],
  league:[{name:'Premier Lig',code:'eng.1',af:'39',team:'İngiltere',logo:'https://img.example.invalid/39.png'}],
  coach:[{name:'Carlo Ancelotti',team:'Italian football manager (born 1959)',logo:'https://img.example.invalid/c.jpg'}],
  referee:[{name:'Halil Umut Meler',country:'Türkiye',born:'1986',photo:'https://img.example.invalid/r.jpg'}],
  basketball:[{name:'Alperen Şengün',country:'Türkiye',team:'Houston Rockets',born:'2002',photo:''}],
};
(async()=>{
  const b=await chromium.launch();const res=[];
  for(const theme of ['dark','light'])for(const w of [360,390,412,430]){
    const pg=await b.newPage({viewport:{width:w,height:780}});await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,160)));
    await pg.goto('file://'+file);await pg.waitForTimeout(500);
    const r=await pg.evaluate(async({DATA,theme})=>{
      const sleep=ms=>new Promise(r=>setTimeout(r,ms));
      ['skAuth','splash'].forEach(id=>{const e=document.getElementById(id);if(e)e.remove()});
      document.body.classList.toggle('light',theme==='light');
      let mode='ok';
      window.api=async p=>{p=String(p);if(p.startsWith('/tm-search')||p.includes('fast=1&')&&false)return {items:[]};
        const m=p.match(/type=(\w+)/),t=m?m[1]:'player';
        if(mode==='slow'){await sleep(1500);}
        if(mode==='err')throw new Error('HTTP 503');
        if(mode==='empty')return {items:[],sections:{}};
        if(t==='all')return {sections:{player:DATA.player,team:DATA.team,league:DATA.league,coach:DATA.coach,referee:DATA.referee}};
        return {items:DATA[t]||[]};};
      openSearch();await sleep(150);
      const out={};
      const grid=document.querySelector('#pst .search-type-grid');const tabs=[...grid.querySelectorAll('.search-type-btn')];
      out.tabsOneRow=new Set(tabs.map(x=>Math.round(x.getBoundingClientRect().top))).size===1;
      out.tabsScroll=grid.scrollWidth>grid.clientWidth&&getComputedStyle(grid).overflowX!=='visible';
      out.tabMinH=Math.min(...tabs.map(x=>x.getBoundingClientRect().height));
      out.allShelves=document.querySelectorAll('#pst .skv-row').length;
      out.showcaseCards=document.querySelectorAll('#pst .skv-card .skp').length;
      out.popular=document.querySelectorAll('#pst .search-quick-chip').length;
      const typeQ=async(t,q,wait)=>{document.querySelector('[data-st="'+t+'"]').click();await sleep(60);const i=document.getElementById('psq');i.value=q;i.dispatchEvent(new Event('input'));await sleep(wait||450);};
      const cards={};
      for(const t of ['player','team','league','coach','referee','basketball']){
        await typeQ(t,'x'+t);
        cards[t]=[...document.querySelectorAll('#psr .skc')].map(c=>({name:c.querySelector('.skc-meta b').innerText,badge:(c.querySelector('.skc-badge')||{}).innerText||'',l1:(c.querySelector('.skc-l1')||{}).innerText||'',l2:(c.querySelector('.skc-l2')||{}).innerText||'',ini:(c.querySelector('.skp-ini')||{}).innerText||'',
          picW:Math.round(c.querySelector('.skp').getBoundingClientRect().width),round:getComputedStyle(c.querySelector('.skp')).borderRadius,inView:c.getBoundingClientRect().right<=innerWidth+.5}));
      }
      out.cards=cards;
      out.brokenVisible=[...document.querySelectorAll('#shBody img')].filter(x=>x.offsetParent&&x.complete&&x.naturalWidth===0&&getComputedStyle(x).opacity!=='0').length;
      out.overflow=document.documentElement.scrollWidth>innerWidth+1||document.getElementById('shBody').scrollWidth>document.getElementById('shBody').clientWidth+1;
      await typeQ('all','galata');
      out.allSections=[...document.querySelectorAll('#psr .ps2-sec-head b')].map(x=>x.innerText);
      mode='slow';await typeQ('player','yavas',300);out.skeleton=document.querySelectorAll('#psr .skc-skel .skc-ghost').length;await sleep(1500);
      mode='empty';await typeQ('player','yokboyle',500);out.empty=(document.querySelector('#psr .skc-state-empty b')||{}).innerText||'';
      mode='err';await typeQ('team','hata',500);out.err=(document.querySelector('#psr .skc-state-err b')||{}).innerText||'';out.retry=!!document.querySelector('#psr [data-ps-retry]');
      mode='ok';
      return out;
    },{DATA,theme});
    // Klavye açık: görünür yükseklik ~400 px. Arama çubuğu ekranda kalmalı, yatay taşma olmamalı.
    await pg.setViewportSize({width:w,height:400});await pg.focus('#psq');await pg.waitForTimeout(150);
    r.keyboard=await pg.evaluate(()=>{const bar=document.querySelector('.ps2-bar').getBoundingClientRect();return {barTop:Math.round(bar.top),barVisible:bar.top>=0&&bar.bottom<=innerHeight,overflow:document.documentElement.scrollWidth>innerWidth+1};});
    await pg.evaluate(()=>{const s=document.getElementById('sheet')||document.getElementById('shBody');(document.getElementById('shBody').closest('.sheet,#sheet')||document.getElementById('shBody')).scrollTop=400;});await pg.waitForTimeout(100);
    r.keyboard.barAfterScroll=await pg.evaluate(()=>{const bar=document.querySelector('.ps2-bar').getBoundingClientRect();return bar.top>=-1&&bar.bottom<=innerHeight;});
    if(shotDir){await pg.setViewportSize({width:w,height:780});await pg.evaluate(async()=>{document.activeElement&&document.activeElement.blur();const sh=document.getElementById('sheet');if(sh)sh.scrollTop=0;const i=document.getElementById('psq');document.querySelector('[data-st="player"]').click();i.value='arda';i.dispatchEvent(new Event('input'));await new Promise(r=>setTimeout(r,500));});await pg.screenshot({path:`${shotDir}/m3-${w}-${theme}-results.png`});
      await pg.evaluate(async()=>{const i=document.getElementById('psq');i.value='';i.dispatchEvent(new Event('input'));document.querySelector('[data-st="all"]').click();await new Promise(r=>setTimeout(r,300));});await pg.screenshot({path:`${shotDir}/m3-${w}-${theme}-showcase.png`});}
    r.w=w;r.theme=theme;r.errors=errors;res.push(r);await pg.close();
  }
  console.log(JSON.stringify(res));await b.close();
})();
