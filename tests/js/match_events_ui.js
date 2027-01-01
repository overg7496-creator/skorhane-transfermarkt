// Madde 4: yeni maç olayları ekranı. Gerçek maçlar + tüm olay türleri; 360/390/412/430 px, açık/koyu. Masaüstü Chromium (gerçek Android değildir).
const {chromium}=require('playwright');const fs=require('fs'),path=require('path');
const fx=n=>JSON.parse(fs.readFileSync(path.join(__dirname,'..','fixtures',n),'utf8'));
const all=fx('match_events_real.json'),real=all.slice(0,14),kinds=fx('match_events_all_kinds.json');
(async()=>{const b=await chromium.launch();const out={checked:0,bad:[],errors:[]};
for(const width of [360,390,412,430])for(const theme of ['dark','light']){
  const pg=await b.newPage({viewport:{width,height:800}});pg.on('pageerror',e=>out.errors.push(e.message.slice(0,140)));
  await pg.route(/^https?:\/\//,r=>r.abort());await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(350);
  await pg.evaluate(t=>{document.body.classList.toggle('light',t==='light');const g=document.querySelector('#skGuest');if(g)g.click();window.renderMatchLoaded=true},theme);
  const show=m=>pg.evaluate(m=>{state.data=[m];openMatch(String(m.fixture.id));cur.data=m;cur.detailLoading=false;cur.tab='ozet';cur.seenEvents=null;renderMatch()},m);
  for(const m of [...real,kinds[0]]){
    await show(m);
    const r=await pg.evaluate(()=>{const sec=document.querySelector('#shBody .mev'),W=innerWidth,rows=[...sec.querySelectorAll('.match-event-row')],q=(e,s)=>e.querySelector(s).getBoundingClientRect();
      return {n:rows.length,over:[...sec.querySelectorAll('*')].some(e=>{const r=e.getBoundingClientRect();return r.width&&(r.right>W+.5||r.left<-.5)}),scroll:document.documentElement.scrollWidth>W,
        mid:rows.every(e=>Math.abs((q(e,'.match-event-minute').left+q(e,'.match-event-minute').right)/2-W/2)<=1.5),
        sides:rows.every(e=>{const c=q(e,'.match-event-copy'),m=q(e,'.match-event-minute');return e.classList.contains('home')?c.right<=m.left:c.left>=m.right}),
        lines:rows.every(e=>[...e.querySelectorAll('.match-event-name,.match-event-sub')].every(x=>x.scrollHeight<=x.clientHeight+3)&&q(e,'.match-event-name').height<=3*parseFloat(getComputedStyle(e.querySelector('.match-event-name')).lineHeight)+2)&&rows.filter(e=>q(e,'.match-event-name').height>2*parseFloat(getComputedStyle(e.querySelector('.match-event-name')).lineHeight)+2).length<=rows.length*.25,icons:rows.every(e=>e.querySelector('.mev-ico svg'))}});
    out.checked++;if(r.over||r.scroll||!r.mid||!r.sides||!r.lines||!r.icons||!r.n)out.bad.push([width,theme,m.teams.home.name,r]);
  }
  if(width===360&&theme==='dark'){
    out.kinds=await pg.evaluate(()=>[...document.querySelectorAll('#shBody .match-event-row')].map(r=>(r.className.match(/k-([\w-]+)/)||[])[1]));
    out.scores=await pg.evaluate(()=>[...document.querySelectorAll('#shBody .match-goal-score')].map(x=>x.textContent));
    out.dividers=await pg.evaluate(()=>[...document.querySelectorAll('#shBody .match-half-divider')].map(x=>x.textContent.trim()));
    out.extra=await pg.evaluate(()=>{const e=document.querySelector('#shBody .match-event-minute.has-extra');return getComputedStyle(e.querySelector('i')).color!==getComputedStyle(e.querySelector('b')).color});
    // Boş durumlar
    const empty=async m=>{await pg.evaluate(m=>{const d=document.createElement('div');d.id='emp';document.body.appendChild(d);d.innerHTML=evHTML(m,{})},m);const t=await pg.evaluate(()=>{const d=document.querySelector('#emp'),t=(d.querySelector('.mev-empty b')||{}).textContent;d.remove();return t});return t};
    const base=kinds[0],E=(st,g)=>({...base,events:[],goals:g,fixture:{...base.fixture,status:{short:st}}});
    out.empty=[await empty(E('NS',{home:null,away:null})),await empty(E('1H',{home:0,away:0})),await empty(E('FT',{home:0,away:0}))];
    out.goalless=await pg.evaluate(m=>{const d=document.createElement('div');d.innerHTML=evHTML(m,{});return [...d.querySelectorAll('.match-half-divider')].map(x=>x.textContent.trim())},{...base,goals:{home:0,away:0},events:[{type:'Card',detail:'Yellow Card',team:{id:'1'},player:{name:'A'},time:{elapsed:30}}]});
    // Canlı: ilk çizimde animasyon yok; yeni gol bir kez "is-new" alır, aynı veri tekrar gelince eski satırlar almaz.
    out.live=await pg.evaluate(m=>{const v={kind:'match'},f=n=>{const d=document.createElement('div');d.innerHTML=evHTML({...m,fixture:{...m.fixture,status:{short:'1H'}},goals:{home:1,away:n>1?1:0},events:m.events.slice(0,n)},v);return [...d.querySelectorAll('.match-event-row')].map(r=>r.classList.contains('is-new'))};const a=f(1),b2=f(2);v.freshEvents.forEach((t,k)=>v.freshEvents.set(k,t-7000));return [a,b2,f(2)]},base);
    // 64 gerçek maç: bir oyuncu bir kez çıkar, bir kez girer; aynı dakikada aynı soyada iki kart yok (iki kaynağın yazım farkı).
    out.repeats=await pg.evaluate(all=>all.flatMap(m=>{const E=mergeMatchEventHistory([],m.events),bad=[],seen=new Set();
      for(const e of E){const t=matchEventCanonicalType(e),k=x=>playerNameKey((x||{}).name||'');
        for(const key of t==='subst'?[e.team.id+'|çıkan|'+k(e.player),e.team.id+'|giren|'+k(e.sub_in_player)]:t==='card'&&k(e.player)?[e.team.id+'|kart|'+matchEventCardKind(e)+'|'+k(e.player).split(' ').pop()+'|'+matchEventClock(e).base+'+'+matchEventClock(e).extra]:[]){if(!key.endsWith('|')&&seen.has(key))bad.push(m.teams.home.name+' '+key);seen.add(key)}}
      return bad}),all);
    out.dropped=await pg.evaluate(all=>all.reduce((n,m)=>n+m.events.filter(e=>/subst|Card/.test(e.type)).length-mergeMatchEventHistory([],m.events).filter(e=>/subst|Card/.test(e.type)).length,0),all);
    out.keep=await pg.evaluate(()=>{const S=(min,o,i,id)=>({type:'subst',detail:'Substitution',team:{id:'1'},player:{name:o,id},sub_in_player:{name:i},time:{elapsed:min}}),C=(min,n,id,d='Yellow Card')=>({type:'Card',detail:d,team:{id:'1'},player:{name:n,id},time:{elapsed:min}});
      return [[S(60,'A B','C D'),S(60,'E F','G H','p1')],[C(20,'Ali Yılmaz','p1'),C(20,'Veli Yılmaz','p2')],[C(20,'Ali Yılmaz','p1'),C(70,'Ali Yılmaz','')],[C(20,'Ali Yılmaz','p1'),C(20,'Ali Yılmaz','','Red Card')]].map(x=>mergeMatchEventHistory([],x).length)});
    out.pens=await pg.evaluate(()=>{const M=round=>({fixture:{id:'pp',status:{short:'PEN'}},league:{code:'esp.copa_del_rey',name:'Kral Kupası',round},teams:{home:{id:'1',name:'FC Andorra'},away:{id:'2',name:'Tenerife'}},goals:{home:1,away:1},events:[],lineups:[]});
      return [matchShootoutScore(M('Tenerife win 3-1 on penalties')),matchShootoutScore(M('Andorra win 5-4 on penalties')),matchShootoutScore(M('Round of 32')),matchRoundLabel('Tenerife win 3-1 on penalties'),matchRoundLabel('Lyon advance 4-3 on aggregate'),matchRoundLabel('Round of 16'),matchRoundLabel('17')]});
    out.fit=await pg.evaluate(()=>['Trent Alexander-Arnold','Muammer Denizhan Taşkan','Rodri','Enes Erol','Okwuchukwu Francis Ezeh'].map(n=>matchEventFitName(n,87,'650 13px').text));
    // Oyuncuya dokununca profil açılır (satırın gol analizi değil).
    await show(real[2]);await pg.evaluate(()=>{window.__o=[];const f=window.openPlayer;document.querySelector('#shBody .match-event-row.goal .mev-face').click()});await pg.waitForTimeout(150);
    out.tap=await pg.evaluate(()=>cur&&cur.kind+'|'+(cur.name||cur.player&&cur.player.name||''));
  }
  await pg.close();
}
console.log(JSON.stringify(out));await b.close();})();
