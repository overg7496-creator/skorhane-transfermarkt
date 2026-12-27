// Madde 9 (20 Ara): başlamamış maçta "- -" yerine Türkiye saatiyle başlama bilgisi. Saat dilimi bilerek Türkiye dışı
// (America/New_York) seçilir: etiket yine Türkiye saatini göstermeli. Ağ kapalı; masaüstü Chromium (gerçek Android testi değildir).
const {chromium}=require('playwright');
const shot=process.argv[3]||'';
(async()=>{
  const b=await chromium.launch();const res={};
  for(const width of [360,430]){
    const ctx=await b.newContext({viewport:{width,height:800},timezoneId:'America/New_York'});
    const pg=await ctx.newPage();await pg.route(/^https?:\/\//,r=>r.abort());
    await pg.clock.setFixedTime(new Date('2026-12-20T09:05:00Z'));/* Türkiye 12:05: kalan süre yazısı çalışma saatine bağlı olmasın */const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
    const out=await pg.evaluate(async()=>{
      const a=document.getElementById('skAuth');if(a)a.remove();
      const r={};const wait=ms=>new Promise(x=>setTimeout(x,ms));
      // "Şimdi" Türkiye saatiyle bugün 12:00 kabul edilir; maç saatleri UTC verilir (TR = UTC+3).
      const trKey=new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Istanbul',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
      const at=(dayOff,hh,mm)=>{const d=new Date(trKey+'T00:00:00Z');d.setUTCDate(d.getUTCDate()+dayOff);d.setUTCHours(hh-3,mm,0,0);return d.toISOString();};
      const mk=(id,date,st,h,aw)=>({fixture:{id,date,status:{short:st,elapsed:null}},league:{id:'tur.1',code:'tur.1',name:'Süper Lig',country:'Turkey'},teams:{home:{name:h,logo:''},away:{name:aw,logo:''}},goals:{home:null,away:null}});
      const ms=[mk('n1',at(0,20,0),'NS','Galatasaray','Fenerbahçe'),mk('n2',at(1,21,45),'NS','Beşiktaş','Trabzonspor'),mk('n3',at(5,19,0),'NS','Göztepe','Samsunspor'),mk('n4',at(0,17,0),'PST','Kasımpaşa','Alanyaspor'),mk('n5',at(9,0,0),'TBD','Eyüpspor','Rizespor'),
        {...mk('f1',at(0,10,0),'FT','Konyaspor','Kayserispor'),goals:{home:2,away:1}}];
      r.labels=ms.map(m=>skKickoff(m).full);
      r.dayKey=trKey;
      // Ana liste
      state.data=ms;state.tab='all';state.q='';render();await wait(80);
      const rows=[...document.querySelectorAll('#list .m, .m[data-m]')].filter(x=>/^n|^f/.test(x.dataset.m||x.querySelector('[data-id]')?.dataset.id||''));
      r.listScores=[...document.querySelectorAll('.m .sc')].map(x=>x.innerText.replace(/\s+/g,' ').trim()).slice(0,6);
      r.listAria=[...document.querySelectorAll('.m .sc.sc-ns')].map(x=>x.getAttribute('aria-label')).slice(0,5);
      r.listDash=[...document.querySelectorAll('.m .sc.sc-ns')].some(x=>/-/.test(x.innerText));
      // Maç başlığı
      const hdr={};
      for(const m of ms){
        state.data=ms;
        openMatch(m.fixture.id,m,'ozet');cur.fromCacheOnly=false;renderMatch();await wait(40);
        const sb=document.querySelector('#shBody .sb');
        const vis=[...sb.querySelectorAll('.sb-s')].filter(x=>!x.hidden);
        hdr[m.fixture.id]=vis.map(x=>x.innerText.replace(/\s+/g,' ').trim()).join(' | ');
        if(m.fixture.id==='n2')r.below=(sb.querySelector('.sb-info')||{}).innerText||'';
        if(m.fixture.id==='n2')r.ovf=document.documentElement.scrollWidth>document.documentElement.clientWidth+1;
        hideSheet();
      }
      r.header=hdr;
      // Lig fikstürü satırı ve takım satırı
      const box=document.createElement('div');box.innerHTML='<div class="ds">'+lgList([ms[1],ms[3],ms[4]],{})+'</div>';document.body.appendChild(box);
      r.leagueRow=[...box.querySelectorAll('.ds-day,.ds-m')].map(x=>x.innerText.replace(/\s+/g,' ').trim());box.remove();
      // Arama ekranı maç satırı: başka günün maçında gün de yazılır
      showSheet();cur={kind:'search',type:'match',q:'bes',items:[ms[1],ms[0]],fastItems:null,partial:false};if(typeof renderSearch==='function')renderSearch();await wait(40);
      r.searchTimes=[...document.querySelectorAll('#shBody .ps2-match-time')].map(x=>x.innerText.replace(/\s+/g,' ').trim());
      r.searchOverflow=[...document.querySelectorAll('#shBody .ps2-match')].some(x=>x.scrollWidth>x.clientWidth+1);hideSheet();
      return r;});
    if(shot&&width===360){await pg.evaluate(()=>{const m=state.data[1];openMatch(m.fixture.id,m,'ozet');cur.fromCacheOnly=false;renderMatch();});await pg.waitForTimeout(100);await pg.screenshot({path:shot+'/m9-header-360.png'});
      await pg.evaluate(()=>{hideSheet();render();});await pg.waitForTimeout(100);await pg.screenshot({path:shot+'/m9-list-360.png'});}
    out.errors=errors;res['w'+width]=out;await ctx.close();
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
