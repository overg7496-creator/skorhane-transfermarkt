// Madde 2 (21 Ara): ana sayfa üst çubuğu. Ağ yok. 360/390/412/430 px, açık/koyu tema.
// Ölçülen: sıra (sağdan sola arama, AI, ⚽/🏀), dokunma alanı ≥44×44, taşma/üst üste binme yok, seçim cihazda saklanıyor,
// yazılı branş düğmeleri yok, günün maç süzgeci futbolda ve basketbolda Türkçe karakterlere duyarlı.
const {chromium}=require('playwright');
const file=process.argv[2],shotDir=process.argv[3]||'';
const FX=[
  {fixture:{id:1,date:'2026-12-21T17:00:00+00:00',status:{short:'NS'}},league:{id:203,name:'Süper Lig',country:'Turkey',logo:''},teams:{home:{id:611,name:'Fenerbahçe'},away:{id:645,name:'Galatasaray'}},goals:{home:null,away:null}},
  {fixture:{id:2,date:'2026-12-21T15:00:00+00:00',status:{short:'NS'}},league:{id:203,name:'Süper Lig',country:'Turkey',logo:''},teams:{home:{id:549,name:'Beşiktaş'},away:{id:3563,name:'İstanbul Başakşehir'}},goals:{home:null,away:null}},
  {fixture:{id:3,date:'2026-12-21T20:00:00+00:00',status:{short:'NS'}},league:{id:140,name:'La Liga',country:'Spain',logo:''},teams:{home:{id:541,name:'Real Madrid'},away:{id:529,name:'Barcelona'}},goals:{home:null,away:null}},
  {fixture:{id:4,date:'2026-12-21T12:30:00+00:00',status:{short:'NS'}},league:{id:39,name:'Premier League',country:'England',logo:''},teams:{home:{id:33,name:'Manchester United'},away:{id:40,name:'Liverpool'}},goals:{home:null,away:null}},
];
const BBI=[
  {id:'a',time:'2026-12-21T17:00:00Z',status:'NS',league:{name:'EuroLeague',country:'Europe'},home:{name:'Fenerbahçe Beko'},away:{name:'Real Madrid'}},
  {id:'b',time:'2026-12-21T16:00:00Z',status:'NS',league:{name:'Basketbol Süper Ligi',country:'Turkey'},home:{name:'Anadolu Efes'},away:{name:'Beşiktaş'}},
  {id:'c',time:'2026-12-22T01:00:00Z',status:'NS',league:{name:'NBA',country:'USA'},home:{name:'Los Angeles Lakers'},away:{name:'Boston Celtics'}},
];
(async()=>{
  const b=await chromium.launch();const res=[];
  for(const [theme,font] of [['dark',''],['light',''],['dark','DejaVu Sans']])for(const w of [360,390,412,430]){
    const pg=await b.newPage({viewport:{width:w,height:800}});await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
    await pg.goto('file://'+file);await pg.waitForTimeout(600);
    if(font)await pg.addStyleTag({content:'*{font-family:"'+font+'",sans-serif!important}'});
    const r=await pg.evaluate(async({FX,BBI,theme})=>{
      const a=document.getElementById('skAuth');if(a)a.remove();const sp=document.getElementById('splash');if(sp)sp.remove();
      document.body.classList.toggle('light',theme==='light');
      localStorage.removeItem('skorhane.sport');
      window.api=async p=>{if(String(p).startsWith('/basketball?'))return {items:BBI};return {response:FX};};
      state.sport='football';state.data=FX;state.tab='all';state.q='';state.imp=false;render();renderSportSwitch();
      await new Promise(r=>setTimeout(r,120));
      const top=document.querySelector('header .top');const box=el=>{const q=el.getBoundingClientRect();return {l:q.left,r:q.right,t:q.top,b:q.bottom,w:q.width,h:q.height}};
      const ids=['menuBtn',null,'sportSwitch','skAiHomeOpen','searchBtn'];
      const els=[document.getElementById('menuBtn'),top.querySelector('.logo'),...top.querySelectorAll('.top-ball'),document.getElementById('skAiHomeOpen'),document.getElementById('searchBtn')];
      const bx=els.map(box);const out={};
      out.order=bx.every((x,i)=>i===0||x.l>=bx[i-1].r-0.5);                         // soldan sağa: menü, logo, ⚽, 🏀, AI, arama (üst üste binme yok)
      out.inView=bx.every(x=>x.l>=0&&x.r<=innerWidth+0.5);
      out.rightmostSearch=Math.abs(bx[5].r-Math.max(...bx.map(x=>x.r)))<0.5;
      out.touch=[0,2,3,4,5].map(i=>[Math.round(bx[i].w),Math.round(bx[i].h)]);
      out.touchOk=out.touch.every(([w,h])=>w>=44&&h>=44);
      out.textBtns=[...document.querySelectorAll('button')].filter(x=>/⚽\s*Futbol|🏀\s*Basketbol/.test(x.textContent)).length;
      out.qVisible=getComputedStyle(document.getElementById('q')).display!=='none'&&document.getElementById('q').offsetHeight>0;
      out.overflow=document.documentElement.scrollWidth>innerWidth+1;
      out.footballOn=document.querySelector('.top-ball[data-sport="football"]').classList.contains('on');
      const rows=()=>[...document.querySelectorAll('#list .m')].length;
      const q=document.getElementById('q');const typ=async v=>{q.value=v;q.dispatchEvent(new Event('input'));await new Promise(r=>setTimeout(r,60));return rows();};
      out.fAll=rows();out.fIst=await typ('istanbul');out.fISTcap=await typ('İSTANBUL');out.fBesiktas=await typ('besiktas');out.fTurkiye=await typ('Türkiye');out.fSpain=await typ('ispanya');out.fNone=await typ('zzzz');await typ('');
      document.querySelector('.top-ball[data-sport="basketball"]').click();await new Promise(r=>setTimeout(r,250));
      out.saved=localStorage.getItem('skorhane.sport');out.bbOn=document.querySelector('.top-ball[data-sport="basketball"]').classList.contains('on');
      const brow=()=>document.querySelectorAll('.bb-row').length;
      out.bAll=brow();out.bFener=(await typ('FENERBAHCE'),brow());out.bEfes=(await typ('efes'),brow());out.bTurkiye=(await typ('türkiye'),brow());out.bNone=(await typ('qqqq'),brow());out.bNoneMsg=(document.querySelector('#list .empty')||{}).innerText||'';
      await typ('');out.overflowBB=document.documentElement.scrollWidth>innerWidth+1;
      return out;
    },{FX,BBI,theme});
    if(shotDir){await pg.evaluate(()=>{const q=document.getElementById('q');q.value='';q.dispatchEvent(new Event('input'));document.querySelector('.top-ball[data-sport="football"]').click();window.scrollTo(0,0)});await pg.waitForTimeout(200);await pg.screenshot({path:`${shotDir}/m2-${w}-${theme}${font?'-dejavu':''}.png`,clip:{x:0,y:0,width:w,height:300}});}
    // cihazda saklama: yeniden yükleyince seçim korunur
    await pg.evaluate(()=>localStorage.setItem('skorhane.sport','basketball'));await pg.reload();await pg.waitForTimeout(500);
    r.afterReload=await pg.evaluate(()=>({sport:state.sport,on:document.querySelector('.top-ball[data-sport="basketball"]').classList.contains('on')}));
    r.w=w;r.theme=theme;r.font=font||'varsayılan';r.errors=errors;res.push(r);await pg.close();
  }
  console.log(JSON.stringify(res));await b.close();
})();
