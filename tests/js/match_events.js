// Maç olayları: (1) olay dönüştürücü tekrar çalışınca skor değişmez (1-0 golü 2-0 olmaz), (2) her gol kendi anındaki skoru
// gösterir, (3) uzun ad skoru aşağı itmez (360 px), (4) asist satırı her golde var. Masaüstü Chromium, çevrimdışı.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const out={widths:{}};
  for(const width of [360,412]){
    const pg=await b.newPage({viewport:{width,height:800}});const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
    await pg.route(/^https?:\/\//,r=>r.abort());await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
    const r=await pg.evaluate(()=>{
      const m={fixture:{id:1,status:{short:'FT'}},league:{name:'Süper Lig'},teams:{home:{id:'t_h',name:'Galatasaray'},away:{id:'t_a',name:'Fenerbahçe'}},goals:{home:3,away:1},pitchTeamMap:{t_h:'home',t_a:'away'}};
      // PitchAPI ham olayları: skor GOLDEN ÖNCEKİ skordur.
      const raw=[
        {id:'e1',type:'goal',minute:12,team:{id:'t_h',name:'Galatasaray'},player:{id:'1',name:'Alexandre Christopher Wilhelm Bartholomew'},assist:{id:'9',name:'Lucas Torreira'},score_home:0,score_away:0},
        {id:'e2',type:'goal',minute:30,team:{id:'t_h',name:'Galatasaray'},player:{id:'2',name:'Victor Osimhen'},score_home:1,score_away:0},
        {id:'e3',type:'goal',minute:55,team:{id:'t_a',name:'Fenerbahçe'},player:{id:'3',name:'Kerem Aktürkoğlu'},detail:'penalty',is_penalty:true,score_home:2,score_away:0},
        {id:'e4',type:'goal',minute:88,team:{id:'t_h',name:'Galatasaray'},player:{id:'4',name:'Mauro Icardi'},assist:{id:'5',name:'Barış Alper Yılmaz'},score_home:2,score_away:1}];
      const once=raw.map(x=>pitchClientEventToApp(x,m));
      const twice=once.map(x=>pitchClientEventToApp(x,m));
      const thrice=twice.map(x=>pitchClientEventToApp(x,m));
      const sc=list=>list.map(e=>e.score&&e.score.home+'-'+e.score.away);
      m.events=twice;
      const host=document.createElement('div');host.id='evtest';host.style.width=window.innerWidth+'px';host.innerHTML=evHTML(m,{});[...document.body.children].forEach(c=>{c.style.setProperty('display','none','important')});document.body.appendChild(host);
      const rows=[...host.querySelectorAll('.match-event-row.goal')];
      const layout=rows.map(row=>{const n=row.querySelector('.match-event-name'),s=row.querySelector('.match-goal-score'),sub=row.querySelector('.match-event-sub');const rn=n.getBoundingClientRect(),rs=s?s.getBoundingClientRect():null;
        return {score:s?s.textContent:'',sub:sub?sub.textContent.trim():'',scoreInMiddle:rs?Math.abs((rs.left+rs.right)/2-window.innerWidth/2)<=2&&(rs.right<=rn.left+1||rs.left>=rn.right-1):false,nameLines:Math.round(rn.height/ (parseFloat(getComputedStyle(n).lineHeight)||15))}});
      // Gerçek veri senaryosu (Gaziantep FK–Beşiktaş): ESPN adsız gol olayları + PitchAPI adlı skor zinciri; liste skoru eski (1-2).
      const g={fixture:{id:2,status:{short:'FT'}},teams:{home:{id:'20070',name:'Gaziantep FK'},away:{id:'1895',name:'Beşiktaş'}},goals:{home:1,away:2},pitchTeamMap:{'20070':'home','1895':'away'}};
      const pitchRaw=[{minute:74,team:{id:'1895'},player:{id:'a',name:'Oh Hyeon-Gyu'},score_home:0,score_away:0,type:'goal'},{minute:78,team:{id:'1895'},player:{id:'a',name:'Oh Hyeon-Gyu'},score_home:0,score_away:1,type:'goal'},
        {minute:87,team:{id:'20070'},player:{id:'b',name:'Sontje Hansen'},score_home:0,score_away:2,type:'goal'},{minute:90,minute_added:3,team:{id:'1895'},player:{id:'c',name:'Dušan Vlahović'},score_home:1,score_away:2,type:'goal'}].map(x=>pitchClientEventToApp(x,g));
      const espnAnon=[{time:{elapsed:69,extra:null},team:{id:'20070'},type:'Goal',detail:'Normal Goal',credit_team:{id:'20070'},player:{name:''},assist:{name:''}},{time:{elapsed:87,extra:null},team:{id:'1895'},type:'Goal',detail:'Normal Goal',credit_team:{id:'1895'},player:{name:''},assist:{name:''}},{time:{elapsed:93,extra:null},team:{id:'1895'},type:'Goal',detail:'Normal Goal',credit_team:{id:'1895'},player:{name:''},assist:{name:''}}];
      g.events=mergeMatchEventHistory(espnAnon,pitchRaw);
      const h2=document.createElement('div');h2.innerHTML=evHTML(g,{});
      const gaz=[...h2.querySelectorAll('.match-event-row.goal')].map(r=>(r.querySelector('.match-goal-score')||{}).textContent||'');
      // Zincirin kaçırdığı gerçek bir gol varsa (son skor zincirden büyük) adsız olay korunur.
      const g2={...g,goals:{home:2,away:3}};const h3=document.createElement('div');h3.innerHTML=evHTML(g2,{});
      const keptAnon=h3.querySelectorAll('.match-event-row.goal').length;
      return {once:sc(once),twice:sc(twice),thrice:sc(thrice),layout,overflow:document.documentElement.scrollWidth>window.innerWidth+1,gaz,keptAnon};
    });
    r.errors=errors;out.widths[width]=r;await pg.close();
  }
  console.log(JSON.stringify(out));await b.close();
})();
