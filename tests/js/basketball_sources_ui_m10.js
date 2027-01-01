// Madde 10 (20 Ara): basketbol listesinde ek kaynak etiketleri, SportScore kota notu ve kaynak alt bilgisi. Ağ kapalı; /basketball
// yanıtı sahte (Worker'ın birleştirdiği biçim). Masaüstü Chromium 360/390/412/430 px, açık/koyu (gerçek Android testi değildir).
const {chromium}=require('playwright');
const BODY={date:'2026-12-18',source:'ESPN + API-Basketball + SportScore',notice:'SportScore günlük basketbol istek sınırı doldu; skorlar ESPN ve API-Basketball üzerinden güncelleniyor.',items:[
  {id:'los-angeles-lakers-boston-celtics:1',slug:'los-angeles-lakers-boston-celtics',time:'2026-12-18T03:30:00Z',status:'LIVE',statusText:'4. Çeyrek · 5:21',src:'ESPN',league:{name:'NBA',country:'USA',logo:'',popular:true},home:{name:'Los Angeles Lakers',slug:'lal',logo:'',score:98},away:{name:'Boston Celtics',slug:'bos',logo:'',score:95}},
  {id:'espn:nba:403',slug:'',time:'2026-12-18T02:00:00Z',status:'HT',statusText:'Devre arası',src:'ESPN',league:{name:'NBA',country:'USA',logo:'',popular:true},home:{name:'Utah Jazz',slug:'',logo:'',score:50},away:{name:'Denver Nuggets',slug:'',logo:'',score:61}},
  {id:'anadolu-efes-istanbul-olimpia-milano:3',slug:'anadolu-efes-istanbul-olimpia-milano',time:'2026-12-18T17:30:00Z',status:'LIVE',statusText:"2. Çeyrek · 4'",src:'API-Basketball',league:{name:'EuroLeague',country:'',logo:'',popular:true},home:{name:'Anadolu Efes Istanbul',slug:'efes',logo:'',score:41},away:{name:'Olimpia Milano',slug:'milano',logo:'',score:38}},
  {id:'medical-park-trabzonspor-galatasaray-mct-technic:4',slug:'medical-park-trabzonspor-galatasaray-mct-technic',time:'2026-12-18T16:00:00Z',status:'FT',statusText:'',src:'SportScore',league:{name:'Basketbol Super Ligi',country:'Turkey',logo:'',popular:false},home:{name:'Medical Park Trabzonspor',slug:'ts',logo:'',score:81},away:{name:'Galatasaray MCT Technic',slug:'gs',logo:'',score:88}},
  {id:'abk:9004',slug:'',time:'2026-12-18T18:00:00Z',status:'NS',statusText:'',src:'API-Basketball',league:{name:'LNB',country:'France',logo:'',popular:false},home:{name:'Paris Basketball',slug:'',logo:'',score:null},away:{name:'ASVEL',slug:'',logo:'',score:null}}
]};
(async()=>{
  const b=await chromium.launch();const res={};
  const shots=process.argv[3]||'';
  const widths=shots?[360,390,412,430]:[360,430],themes=shots?['dark','light']:['dark'];
  for(const theme of themes)for(const width of widths){
    const pg=await b.newPage({viewport:{width,height:860}});await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(300);
    const out=await pg.evaluate(async([BODY,theme])=>{
      const a=document.getElementById('skAuth');if(a)a.remove();try{dismissSplash()}catch(_){};document.querySelectorAll('#splash,.splash').forEach(x=>x.remove());document.body.classList.toggle('light',theme==='light');
      window.__apiCalls=[];window.api=async u=>{window.__apiCalls.push(u);if(/^\/basketball/.test(u))return JSON.parse(JSON.stringify(BODY));if(/^\/bb-match/.test(u))return {available:false,message:'Maç ayrıntısı yok.'};return {};};
      state.tab='all';state.q='';setSport('basketball');
      for(let i=0;i<30&&document.querySelectorAll('.bb-row').length<BODY.items.length;i++)await new Promise(r=>setTimeout(r,100));
      const list=document.querySelector('#list')||document.body;
      const rows=[...document.querySelectorAll('.bb-row')].map(r=>({st:r.querySelector('.bb-st').innerText.replace(/\s+/g,' '),tag:(r.querySelector('.bb-src')||{}).innerText||'',
        nameW:Math.min(...[...r.querySelectorAll('.bb-tn')].map(x=>{const q=x.parentElement.getBoundingClientRect(),n=x.nextElementSibling;return (n?Math.max(n.getBoundingClientRect().left,x.getBoundingClientRect().right):q.right)-x.getBoundingClientRect().left})),truncated:[...r.querySelectorAll('.bb-tn')].filter(x=>x.scrollWidth>x.clientWidth+1).map(x=>x.innerText)}));
      const note=(document.querySelector('.bb-quota-note')||{}).innerText||'';
      const credits=[...document.querySelectorAll('.pnote')].map(x=>x.innerText).find(t=>/Basketbol verileri/.test(t))||'';
      const overflow=document.documentElement.scrollWidth>document.documentElement.clientWidth+1||[...document.querySelectorAll('.bb-row, .bb-row *')].some(el=>el.getBoundingClientRect().right>window.innerWidth+1);
      return {rows,note,credits,overflow};
    },[BODY,theme]);
    if(shots){await pg.evaluate(()=>window.scrollTo(0,0));await pg.screenshot({path:shots+'/m10-list-'+theme+'-'+width+'.png'});}
    // Yalnız ek kaynakta olan maç (slug yok): ayrıntı uydurulmaz, dürüst not + kaynak
    out.espnOnly=await pg.evaluate(async()=>{const r=[...document.querySelectorAll('.bb-row')].find(x=>/Utah Jazz/.test(x.innerText));if(!r)return {missing:(document.getElementById('list')||document.body).innerHTML.slice(0,300),sport:state.sport};r.click();await new Promise(r=>setTimeout(r,200));
      const body=document.getElementById('shBody');return {title:document.getElementById('shTitle').innerText,text:body.innerText.replace(/\s+/g,' ').slice(0,400),calls:window.__apiCalls.filter(u=>/bb-match/.test(u)).length};});
    if(shots)await pg.screenshot({path:shots+'/m10-espn-only-'+theme+'-'+width+'.png'});
    out.errors=errors;res[theme+width]=out;await pg.close();
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
