// Madde 7 (20 Ara): maç Kadro sekmesi "Bu sekme şu anda açılamadı. Veri biçimi beklenmedik geldi." hatası.
// Kök neden: sağlayıcıdan/önbellekten dizi beklenen alanın nesne ya da metin, nesne beklenen alanın null gelmesi
// (lineups, startXI, substitutes, events, statistics, pitch.* alt alanları). Bu test ağ kapalıyken farklı biçimdeki kayıtlarla
// altı alt görünümün hepsini gerçek fare tıklamasıyla açar. Masaüstü Chromium 360 / 430 px (gerçek Android testi değildir).
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const res={};
  for(const width of [360,430]){
    const pg=await b.newPage({viewport:{width,height:820}});await pg.route(/^https?:\/\//,r=>r.abort());
    const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));
    const logged=[];pg.on('console',m=>{if(m.type()==='error'&&/match tab render|kadro view/.test(m.text()))logged.push(m.text().slice(0,200))});
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
    const cases=await pg.evaluate(()=>{
      const a=document.getElementById('skAuth');if(a)a.remove();
      window.api=async()=>({});showSheet();
      const xi=(side,n=11)=>Array.from({length:n},(_,i)=>({player:{id:side+i,name:(side==='h'?'Ev ':'Dep ')+'Oyuncu '+(i+1),number:i+1,pos:i?'M':'G',grid:i?(1+Math.ceil(i/4))+':'+(1+i%4):'1:1'}}));
      const base=()=>({fixture:{id:9001,date:'2026-12-19T17:00:00Z',status:{short:'FT',elapsed:90},venue:{name:'Test Stadı'}},
        league:{id:'tur.1',code:'tur.1',name:'Süper Lig',season:2026},teams:{home:{id:'1',name:'Ev Sahibi'},away:{id:'2',name:'Deplasman'}},goals:{home:1,away:0},
        events:[{time:{elapsed:30},team:{id:'1',name:'Ev Sahibi'},player:{id:'h9',name:'Ev Oyuncu 10'},type:'Goal',detail:'Normal Goal'}],
        lineups:[{team:{id:'1',name:'Ev Sahibi'},formation:'4-4-2',startXI:xi('h'),substitutes:xi('hs',3),coach:{name:'Hoca A'}},{team:{id:'2',name:'Deplasman'},formation:'4-4-2',startXI:xi('a'),substitutes:xi('as',3),coach:{name:'Hoca B'}}],
        statistics:[{team:{id:'1'},statistics:[{type:'Shots on Goal',value:4}]},{team:{id:'2'},statistics:[{type:'Shots on Goal',value:2}]}],
        pitch:{}});
      const C={};
      C.normal=base();
      C.lineupsObject=(()=>{const m=base();m.lineups={home:m.lineups[0],away:m.lineups[1]};m.lineups.home.startXI=Object.fromEntries(m.lineups.home.startXI.map((p,i)=>['p'+i,p]));m.lineups.away.substitutes={};return m})();
      C.eventsStatsObject=(()=>{const m=base();m.events={e1:m.events[0]};m.statistics[0].statistics={'Shots on Goal':4,'Ball Possession':'55%'};m.statistics[1].statistics=null;return m})();
      C.nullParts=(()=>{const m=base();m.fixture.status=null;m.teams.away=null;m.lineups.push(null);m.lineups[0].startXI.push(null);m.events.push(null);m.goals=null;return m})();
      C.pitchOddShapes=(()=>{const m=base();m.pitch={
        advanced:{data:{teams:{home:{team:{id:'1',name:'Ev Sahibi'},defending:{ppda:9.1}},away:{team:{id:'2',name:'Deplasman'},defending:{ppda:12.4}}}}},
        heatmaps:{teams:{home:{side:'home',cells:[[1,2,5],null,'x',[3,4,2]]},away:{side:'away',cells:[[5,5,3]]}},players:{x:null}},
        network:{networks:[{nodes:[{player:{id:'h1',name:'Ev Oyuncu 2'},avg_x:40,avg_y:30,passes:20},null,{player:{id:'h2',name:'Ev Oyuncu 3'},avg_x:60,avg_y:20,passes:12}],edges:{a:{from:'h1',to:'h2',passes:5},b:null}}]},
        momentum:[{minute:1,value:2},null,{minute:45,value:-3},{minute:80,value:1}],
        shots:{periods:{first:{shots:[{x:90,y:34,minute:12,player:{name:'Ev Oyuncu 10'},expected_goals:.3,result:'goal',side:'home'},null]},second:null}}};return m})();
      C.pitchStrings=(()=>{const m=base();m.pitch={advanced:'x',heatmaps:'x',network:'x',momentum:'x',shots:'x',live:'x'};return m})();
      window.__m7cases=C;return Object.keys(C);
    });
    const views=['kadro','heat','ppda','network','momentum','shots'];
    for(const name of cases){
      const r={views:{}};
      pg.evaluate(name=>{const m=window.__m7cases[name];cur={kind:'match',id:'e:tur.1:9001',data:JSON.parse(JSON.stringify(m)),base:JSON.parse(JSON.stringify(m)),tab:'kadro',kview:'kadro',
        probableLoaded:true,probable:{available:false},matchCacheHydrated:true,h2hLoaded:true,stPrefetchStarted:true,matchStatsAttempted:true};try{renderMatch();return ''}catch(e){return String(e.message).slice(0,160)}},name).then(x=>{r.renderError=x});
      await pg.waitForTimeout(60);
      for(const kv of views){
        const clicked=await pg.click('#shBody .pitch-views button[data-kview="'+kv+'"]',{timeout:1500}).then(()=>true,()=>false);await pg.waitForTimeout(60);
        if(!clicked){r.views[kv]={on:'',navButtons:0,catchAll:false,viewError:false,pitch:false,overflow:false,noNav:true};continue;}
        r.views[kv]=await pg.evaluate(kv=>{const body=document.getElementById('shBody'),t=body.innerText;
          return {on:(body.querySelector('.pitch-views button.on')||{}).dataset?.kview||'',navButtons:body.querySelectorAll('.pitch-views button').length,
            catchAll:/Veri biçimi beklenmedik/.test(t),viewError:!!body.querySelector('.lu-view-error'),
            pitch:!!body.querySelector('.pitch,.pitch-wrap,.lu-pitch,svg,.sk-card,.sk-empty,.empty'),
            overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth+1}},kv);
      }
      res['w'+width+':'+name]=r;
    }
    // Bir alt görünüm yine de çökerse: yalnız o görünüm hata gösterir, gezinme düğmeleri çalışmaya devam eder.
    await pg.evaluate(()=>{window.__origShots=pitchShotsHTML;pitchShotsHTML=function(){throw new TypeError('deneme')};cur.kview='kadro';renderMatch()});
    await pg.click('#shBody .pitch-views button[data-kview="shots"]',{timeout:1500}).catch(()=>{});await pg.waitForTimeout(60);
    const forced={};
    forced.shots=await pg.evaluate(()=>({catchAll:/Veri biçimi beklenmedik/.test(document.getElementById('shBody').innerText),viewError:(document.querySelector('#shBody .lu-view-error')||{}).dataset?.luError||'',
      text:(document.querySelector('#shBody .lu-view-error b')||{}).innerText||'',nav:document.querySelectorAll('#shBody .pitch-views button').length}));
    await pg.click('#shBody .pitch-views button[data-kview="kadro"]',{timeout:1500}).catch(()=>{});await pg.waitForTimeout(60);
    forced.back=await pg.evaluate(()=>({viewError:!!document.querySelector('#shBody .lu-view-error'),on:(document.querySelector('#shBody .pitch-views button.on')||{}).dataset?.kview||''}));
    await pg.evaluate(()=>{pitchShotsHTML=window.__origShots});
    res['w'+width+':forced']=forced;
    res['w'+width+':errors']=errors;res['w'+width+':logged']=logged;await pg.close();
  }
  // İsteğe bağlı ekran görüntüleri (3. argüman klasör): 360/390/412/430 px, açık ve koyu tema.
  if(process.argv[3]){
    for(const theme of ['dark','light'])for(const width of [360,390,412,430]){
      const pg=await b.newPage({viewport:{width,height:820}});await pg.route(/^https?:\/\//,r=>r.abort());
      await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(300);
      await pg.evaluate(t=>{const a=document.getElementById('skAuth');if(a)a.remove();document.body.classList.toggle('light',t==='light');window.api=async()=>({});showSheet();},theme);
      for(const [shot,kv,force] of [['kadro','kadro',false],['network','network',false],['hata','shots',true]]){
        await pg.evaluate(([kv,force])=>{const xi=(side,n=11)=>Array.from({length:n},(_,i)=>({player:{id:side+i,name:(side==='h'?'Ev ':'Dep ')+'Oyuncu '+(i+1),number:i+1,pos:i?'M':'G',grid:i?(1+Math.ceil(i/4))+':'+(1+i%4):'1:1'}}));
          const m={fixture:{id:9001,date:'2026-12-19T17:00:00Z',status:{short:'FT',elapsed:90}},league:{code:'tur.1',name:'Süper Lig'},teams:{home:{id:'1',name:'Ev Sahibi'},away:{id:'2',name:'Deplasman'}},goals:{home:1,away:0},events:{},
            lineups:{home:{team:{id:'1',name:'Ev Sahibi'},formation:'4-4-2',startXI:xi('h'),substitutes:{}},away:{team:{id:'2',name:'Deplasman'},formation:'4-4-2',startXI:xi('a'),substitutes:[]}},
            pitch:{network:{networks:[{nodes:[{player:{id:'h1',name:'Ev Oyuncu 2'},avg_x:40,avg_y:30,passes:20},null,{player:{id:'h2',name:'Ev Oyuncu 3'},avg_x:60,avg_y:20,passes:12}],edges:{a:{from:'h1',to:'h2',passes:5},b:null}}]}}};
          window.__origShots=window.__origShots||pitchShotsHTML;pitchShotsHTML=force?function(){throw new TypeError('deneme')}:window.__origShots;
          cur={kind:'match',id:'e:tur.1:9001',data:m,base:JSON.parse(JSON.stringify(m)),tab:'kadro',kview:kv,probableLoaded:true,probable:{available:false},matchCacheHydrated:true,h2hLoaded:true,stPrefetchStarted:true,matchStatsAttempted:true};renderMatch();},[kv,force]);
        await pg.waitForTimeout(120);await pg.screenshot({path:process.argv[3]+'/m7-'+shot+'-'+theme+'-'+width+'.png'});
      }
      await pg.close();
    }
  }
  await b.close();console.log(JSON.stringify(res));
})().catch(e=>{console.log(JSON.stringify({fatal:String(e&&e.stack||e)}));process.exit(1)});
