// Kadro/diziliş testi: her dizilişte 22 oyuncu sahaya yerleşir mi, fotoğraflar çakışıyor mu, isim/puan/gol işaretleri
// doğru oyuncuda mı, ekran taşıyor mu. Gerçek index.html içindeki pitchHTML çalıştırılır.
const {chromium}=require('playwright');const file=process.argv[2],W=+(process.argv[3]||360),shots=process.argv[4]||'';
const FORMS={'4-4-2':[['RB','RCB','LCB','LB'],['RM','RCM','LCM','LM'],['RCF','LCF']],'4-3-3':[['RB','RCB','LCB','LB'],['RCM','CM','LCM'],['RW','CF','LW']],'4-2-3-1':[['RB','RCB','LCB','LB'],['RDM','LDM'],['RAM','CAM','LAM'],['CF']],
 '3-5-2':[['RCB','CB','LCB'],['RWB','RCM','CM','LCM','LWB'],['RCF','LCF']],'3-4-3':[['RCB','CB','LCB'],['RM','RCM','LCM','LM'],['RW','CF','LW']],'5-3-2':[['RWB','RCB','CB','LCB','LWB'],['RCM','CM','LCM'],['RCF','LCF']],
 '4-1-4-1':[['RB','RCB','LCB','LB'],['DM'],['RM','RCM','LCM','LM'],['CF']],'4-5-1':[['RB','RCB','LCB','LB'],['RM','RCM','CM','LCM','LM'],['CF']],'4-1-2-1-2':[['RB','RCB','LCB','LB'],['DM'],['RCM','LCM'],['CAM'],['RCF','LCF']],
 '3-4-2-1':[['RCB','CB','LCB'],['RM','RCM','LCM','LM'],['RAM','LAM'],['CF']],'5-4-1':[['RWB','RCB','CB','LCB','LWB'],['RM','RCM','LCM','LM'],['CF']],'4-3-2-1':[['RB','RCB','LCB','LB'],['RCM','CM','LCM'],['RAM','LAM'],['CF']],
 '4-4-1-1':[['RB','RCB','LCB','LB'],['RM','RCM','LCM','LM'],['SS'],['CF']],'3-4-1-2':[['RCB','CB','LCB'],['RM','RCM','LCM','LM'],['CAM'],['RCF','LCF']],'4-2-2-2':[['RB','RCB','LCB','LB'],['RDM','LDM'],['RAM','LAM'],['RCF','LCF']],
 '3-1-4-2':[['RCB','CB','LCB'],['DM'],['RM','RCM','LCM','LM'],['RCF','LCF']],'4-3-1-2':[['RB','RCB','LCB','LB'],['RCM','CM','LCM'],['CAM'],['RCF','LCF']],'5-2-3':[['RWB','RCB','CB','LCB','LWB'],['RCM','LCM'],['RW','CF','LW']]};
(async()=>{const b=await chromium.launch();const pg=await b.newPage({viewport:{width:W,height:900}});const errs=[];pg.on('pageerror',e=>errs.push(String(e)));
const fs=require('fs');const face=process.env.FACE&&fs.existsSync(process.env.FACE)?fs.readFileSync(process.env.FACE):null;
await pg.route('**/*',r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:'))return r.continue();if(u.startsWith('https://img.test/')&&face)return r.fulfill({status:200,contentType:'image/jpeg',body:face});return r.fulfill({status:200,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:'{}'})});
await pg.goto('file://'+file);await pg.addStyleTag({content:'#skAuth,#splash{display:none!important}'});await pg.waitForTimeout(600);
const out=[];
const pairs=Object.keys(FORMS);
for(let i=0;i<pairs.length;i++){const fh=pairs[i],fa=pairs[(i+3)%pairs.length];
 const r=await pg.evaluate(({fh,fa,FH,FA})=>{
  const photo=c=>'https://img.test/'+c.slice(1)+'.jpg';
  const mk=(teamId,name,form,rows,prefix,col)=>{let n=1;const players=[{id:prefix+'gk',name:prefix+' Kaleci Uzunsoyadlı',number:1,pos:'GK',formationLine:-1,formationSlot:0,rating:6.8,photo:photo(col)}];
   rows.forEach((row,li)=>row.forEach((pos,si)=>{n++;players.push({id:prefix+n,name:prefix+' Oyuncu'+n+' Soyadıuzun',number:n,pos,formationLine:li,formationSlot:si,rating:+(6+((n*7)%35)/10).toFixed(1),photo:photo(col)})}));
   return {team:{id:teamId,name},formation:form,confirmed:true,startXI:players.map(p=>({player:p})),substitutes:[{player:{id:prefix+'s1',name:prefix+' Yedek Bir',number:20,pos:'CM'}}]}};
  const H={id:'10',name:'Ev Takımı'},A={id:'20',name:'Deplasman'};
  const L=[mk('10','Ev Takımı',fh,FH,'E','#1b5e20'),mk('20','Deplasman',fa,FA,'D','#0d47a1')];
  // Olaylar: E Oyuncu5 2 gol, D Oyuncu3 kendi kalesine, E Oyuncu7 penaltı kaçırdı, D Oyuncu9 kırmızı, E Oyuncu8 değişiklik
  const ev=(min,tid,type,detail,player,extra)=>Object.assign({time:{elapsed:min},team:{id:tid},type,detail,player:{name:player},assist:{name:''}},extra||{});
  const m={fixture:{id:9,status:{short:'FT'}},league:{id:'tur.1',name:'Süper Lig'},teams:{home:H,away:A},goals:{home:3,away:0},lineups:L,
    events:[ev(10,'10','Goal','Normal Goal','E Oyuncu5 Soyadıuzun'),ev(30,'20','Goal','Own Goal','D Oyuncu3 Soyadıuzun'),ev(60,'10','Goal','Normal Goal','E Oyuncu5 Soyadıuzun'),ev(70,'10','Goal','Missed Penalty','E Oyuncu7 Soyadıuzun'),ev(75,'20','Card','Red Card','D Oyuncu9 Soyadıuzun'),ev(80,'10','subst','Substitution','E Oyuncu8 Soyadıuzun',{assist:{name:'E Yedek Bir'}})]};
  showSheet();document.getElementById('shBody').innerHTML='<div class="lineup-wrap">'+pitchHTML(m,L)+'</div>';
  const pp=[...document.querySelectorAll('#shBody .pp')];
  const box=el=>el.getBoundingClientRect();
  const dots=pp.map(p=>({name:p.dataset.playerProfile,d:box(p.querySelector('.dot')),n:box(p.querySelector('.pn')),r:p.querySelector('.rating')?box(p.querySelector('.rating')):null,rt:(p.querySelector('.rating')||{}).textContent,goalBadge:p.querySelectorAll('.bd-ball:not(.own)').length,goalCount:(p.querySelector('.bd-count')||{}).textContent||'',own:p.querySelectorAll('.bd-ball.own').length,red:p.querySelectorAll('.bd-card.red').length,out:!!p.querySelector('.bd.l:not(.sub-in)')}));
  const inter=(a,b,pad=1)=>a&&b&&a.left<b.right-pad&&b.left<a.right-pad&&a.top<b.bottom-pad&&b.top<a.bottom-pad;
  let dotOverlap=0,labelOverlap=0;const bad=[];
  for(let i=0;i<dots.length;i++)for(let j=i+1;j<dots.length;j++){if(inter(dots[i].d,dots[j].d)){dotOverlap++;bad.push(dots[i].name+'×'+dots[j].name)}if(inter(dots[i].n,dots[j].n,0)||inter(dots[i].n,dots[j].d)||inter(dots[j].n,dots[i].d)||inter(dots[i].r,dots[j].d)||inter(dots[j].r,dots[i].d)){labelOverlap++;if(bad.length<6)bad.push('L:'+dots[i].name+'×'+dots[j].name)}}
  const pitch=box(document.querySelector('#shBody .pitch'));
  const outside=dots.filter(x=>x.d.left<pitch.left-1||x.d.right>pitch.right+1||x.n.left<pitch.left-2||x.n.right>pitch.right+2).length;
  const by=n=>dots.find(x=>x.name===n)||{};
  const truncated=pp.filter(p=>{const n=p.querySelector('.pn');return n&&n.scrollWidth>n.clientWidth+1}).length;
  return {players:pp.length,dotOverlap,labelOverlap,outside,truncated,bad:bad.slice(0,4),dotSize:Math.round(dots[0].d.width),
    goal5:by('E Oyuncu5 Soyadıuzun').goalBadge+'/'+by('E Oyuncu5 Soyadıuzun').goalCount,own3:by('D Oyuncu3 Soyadıuzun').own+'/'+by('D Oyuncu3 Soyadıuzun').goalBadge,
    missed7:by('E Oyuncu7 Soyadıuzun').goalBadge,red9:by('D Oyuncu9 Soyadıuzun').red,out8:by('E Oyuncu8 Soyadıuzun').out,
    ratingOk:dots.every(x=>x.rt&&x.rt.trim()!==''),ratingMismatch:dots.filter(x=>{const m=/Oyuncu(\d+)/.exec(x.name);const exp=m?(6+((+m[1]*7)%35)/10).toFixed(1):'6.8';return x.rt.replace('★','').trim()!==exp.replace('.',',')}).map(x=>x.name+':'+x.rt).slice(0,3),overflowX:document.documentElement.scrollWidth>innerWidth+1}
 },{fh,fa,FH:FORMS[fh],FA:FORMS[fa]});
 out.push([fh+' vs '+fa,r]);
 if(shots&&(i<3))await pg.screenshot({path:shots+'_'+fh+'.png',fullPage:false,clip:{x:0,y:0,width:W,height:900}});
}
console.log(JSON.stringify({W,errs:errs.slice(0,3),out}));await b.close()})();
