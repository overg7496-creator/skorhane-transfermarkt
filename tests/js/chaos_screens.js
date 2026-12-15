// Hata ve ekran boyutu dayanıklılık testi: her ana ekran, her sağlayıcı hata türünde ve 3 ekran genişliğinde açılır.
// Kontroller: yakalanmamış JS hatası yok, 8 sn sonra "sonsuz yükleniyor" kalmıyor (ya veri ya açık mesaj), 360/412 px'de yatay taşma yok.
// Not: masaüstü Chromium ile mobil boyut taklidi; gerçek Android WebView değildir.
const {chromium}=require('playwright');
const file=process.argv[2];
const MODES=['ok','empty','400','429','500','badjson','slow'];
const VIEWPORTS=[[360,740],[412,915],[1280,800]];
const H={id:'20070',name:'Gaziantep FK'},A={id:'1895',name:'Besiktas'};
const match=(id,st)=>({fixture:{id,date:new Date().toISOString(),status:{short:st,elapsed:st==='2H'?'67':null}},league:{id:203,code:'tur.1',name:'Süper Lig',country:'Türkiye'},teams:{home:H,away:A},goals:{home:1,away:2}});
const okBody=path=>{
  if(path==='/fixtures')return {response:[match('e:tur.1:1','2H'),match('e:tur.1:2','FT'),match('e:tur.1:3','NS')],parts:2};
  if(path==='/match')return {match:{...match('e:tur.1:1','2H'),events:[{time:{elapsed:20},team:{id:'1895'},type:'Goal',detail:'Normal Goal',player:{name:'Oh Hyeon-Gyu'}}],lineups:[],statistics:[]}};
  if(path==='/pitch-team-standings')return {tables:[{name:'',rows:Array.from({length:18},(_,i)=>({rank:i+1,team:{id:'t'+i,name:'Takım '+i},points:40-i,played:15,win:10,draw:3,lose:2,diff:5}))}]};
  if(path==='/player-profile')return {profileReady:true,tmId:'1',bio:{'Şu Anki Takım':'Galatasaray'},seasons:[{'Sezon':'2026/27','Takım':'Galatasaray','Maç':10,'Gol':5,'Asist':2}],recentMatches:[]};
  if(path==='/pitch-league-catalog')return {leagues:[{code:'tur.1',name:'Süper Lig',country:'Türkiye',available:true}]};
  return {};
};
(async()=>{
  const b=await chromium.launch();const results=[];
  for(const mode of MODES)for(const [w,h] of VIEWPORTS){
    const pg=await b.newPage({viewport:{width:w,height:h}});const errors=[];
    pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
    await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();
      if(!/workers\.dev|supabase\.co/.test(u))return r.fulfill({status:404,body:''});
      const path=new URL(u).pathname;
      if(mode==='slow')await new Promise(res=>setTimeout(res,2500));
      if(['400','429','500'].includes(mode))return r.fulfill({status:Number(mode),contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify({error:'Sağlayıcı hatası '+mode})});
      if(mode==='badjson')return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{"response":[{"fix'});
      const body=mode==='empty'?{}:okBody(path);
      return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)})});
    await pg.goto('file://'+file);await pg.waitForTimeout(300);
    await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove();try{localStorage.clear()}catch(_){}});
    const screens={
      home:async()=>{await pg.waitForTimeout(3500)},
      league:async()=>{await pg.evaluate(()=>openLeague('Süper Lig','tur.1'));await pg.waitForTimeout(4500)},
      player:async()=>{await pg.evaluate(()=>openPlayer({name:'Test Oyuncu',tm:'1',team:'Galatasaray'}));await pg.waitForTimeout(4500)},
      match:async()=>{await pg.evaluate(()=>openMatch('e:tur.1:1',{fixture:{id:'e:tur.1:1',date:new Date().toISOString(),status:{short:'2H',elapsed:'67'}},league:{code:'tur.1',name:'Süper Lig'},teams:{home:{id:'20070',name:'Gaziantep FK'},away:{id:'1895',name:'Besiktas'}},goals:{home:1,away:2}}));await pg.waitForTimeout(4500)},
      scout:async()=>{await pg.evaluate(()=>openScouting());await pg.waitForTimeout(4500)},
    };
    for(const [name,run] of Object.entries(screens)){
      let ok=true,note='';
      try{await run()}catch(e){ok=false;note='çalıştırılamadı: '+String(e.message).slice(0,80)}
      const state=await pg.evaluate(name=>{
        const root=name==='home'?document.body:(document.getElementById('shBody')||document.body);
        const text=(root.textContent||'').replace(/\s+/g,' ');
        const overflow=document.documentElement.scrollWidth-window.innerWidth;
        const spinnerOnly=/yükleniyor|Yükleniyor/.test(text)&&text.length<400;
        return {overflow,spinnerOnly,len:text.length};
      },name);
      if(state.overflow>2&&w<=412){ok=false;note+=' yatay taşma '+state.overflow+'px'}
      if(state.spinnerOnly){ok=false;note+=' yalnız yükleniyor'}
      results.push({mode,width:w,screen:name,ok,note:note.trim(),errors:errors.splice(0)});
      try{await pg.evaluate(()=>{if(typeof closeSheet==='function')closeSheet();else if(typeof hideSheet==='function')hideSheet()})}catch(_){}
    }
    await pg.close();
  }
  await b.close();
  const failed=results.filter(r=>!r.ok||r.errors.length);
  console.log(JSON.stringify({total:results.length,failed:failed.length,failures:failed.slice(0,40)}));
})();
