// Oyuncu ekranındaki adlar ve biçimler (26 Ara): müsabaka, kulüp ve lig adları, bedel ve yıl yazımı, kulüpten lig tahmini, bölge karması, transfer satırları.
// Beklenen adlar tests/fixtures/player_names.json içindedir (634 müsabaka, 575 Türk kulübü, 133 maddede geçen lig; tek tek okunmuş listeler).
// Çalıştırma: node player_names.js <index.html'nin tam yolu> → son satırda JSON { wrong: [...], … }
const {chromium}=require('playwright'),fs=require('fs'),path=require('path');
(async()=>{
  const F=JSON.parse(fs.readFileSync(path.join(__dirname,'../fixtures/player_names.json'),'utf8')),b=await chromium.launch(),p=await b.newPage(),errors=[];
  p.on('pageerror',e=>errors.push(String(e.message).slice(0,200)));await p.route(/^https?:/,r=>r.abort());await p.goto('file://'+process.argv[2]);await p.waitForFunction(()=>typeof pxOrg==='function');
  const out=await p.evaluate(F=>{
    cur={kind:'player',it:{},scr:null};const wrong=[],eq=(k,a,b)=>{if(JSON.stringify(a)!==JSON.stringify(b))wrong.push([k,a,b])};
    for(const [id,n,tr,k,t,y] of F.comps){const o=pxOrg(n,'',id);eq('müsabaka '+id+' '+n,[o.n,o.k,o.t||'',o.yng?1:0],[tr,k,t,y])}
    for(const [n,tr] of F.clubs)eq('kulüp '+n,pxTeam(n),tr);
    for(const [d,a,c,tr] of F.div)eq('lig '+d+' '+a+' '+c,pxDiv({division:d,article:a,code:c}).n,tr);
    const row=(date,from,to,kind,fee,x)=>({date,from,to,kind,fee:fee||'',...x}),tr=(rows,card)=>pxTransfers({transfers:rows},{my:{},card:card?{career:[],transfers:card}:null,wiki:null}).map(x=>[x.d||String(x.y||''),x.f.n,x.o.n,x.k,x.fee,x.until||'',x.home?1:0]);
    // Tanıtım metni: biten görevi ya da bırakılan kulübü "şu anda" diye anlatan cümle yazılmaz; ilk cümle düşerse metin hiç yazılmaz
    const ab=(coach,career,club,t)=>pxAboutNow({coach,my:{},j:{},club:club?{name:club}:null,card:{career}},t),gs=[{club:'Galatasaray',from:2019,to:2025}];
    const about=[ab(true,[{club:'Türkiye',nat:true,from:2023,to:2026}],'',"Vincenzo Montella, İtalyan teknik direktör ve eski millî futbolcudur. 2023'ten beri Türkiye millî futbol takımını çalıştırmaktadır."),
      ab(true,[{club:'Liverpool',from:2015,to:2024},{club:'Germany',nat:true,from:2026,open:true}],'Germany','Jürgen Norbert Klopp, Alman teknik direktördür. Almanya millî futbol takımının teknik direktörlüğünü yapmaktadır.'),
      ab(false,gs,'Benfica',"Kerem, Süper Lig kulüplerinden Galatasaray'da forma giyen Türk millî futbolcudur. Kanat mevkisinde oynamaktadır."),
      ab(false,gs,'Fenerbahçe',"Kerem, Süper Lig kulüplerinden Fenerbahçe'de forma giyen Türk futbolcudur."),ab(false,gs,'','Kerem, Galatasaray takımında forma giyen futbolcudur.')];
    // Altyapı ve yedek takım geçişi satır olarak durur ama transfer sayılmaz; ayrı adlı yedek takım da (Club NXT) kulübün kendisidir
    const seen=(rows,my)=>{const d=document.createElement('div');d.innerHTML=pxMoves({my:my||{},j:{},card:{career:[],transfers:rows},wiki:null});const t=e=>e?e.textContent.replace(/\s+/g,' ').trim():'';return {side:t(d.querySelector('.ds-hd em,.ds-hd small,.ds-hd span:last-child'))||t(d.querySelector('.ds-hd')),rows:[...d.querySelectorAll('.transfer-history-row')].map(e=>[t(e.querySelector('time')),t(e.querySelector('span b')),t(e.querySelector('small')),t(e.querySelector('.px-tag')),e.closest('details')?1:0])}};
    const youth=seen([{year:2018,from:'Betis',to:'Betis B',kind:'a',youth:1},{year:2021,from:'Betis B',to:'Betis',kind:'a'},{year:2022,from:'Betis',to:'Club NXT',kind:'b',amount:500000,currency:'€'},{year:2023,from:'Club NXT',to:'Club Brugge',kind:'a'},{year:2024,from:'Club Brugge',to:'Lugo',kind:'k',until:2024},{year:2025,from:'Club Brugge',to:'Gent',kind:'k',until:2026}]);
    const first=seen([{year:2012,from:'Horizonte',to:'Horizonte',kind:'a',youth:1},{year:2013,from:'Horizonte',to:'Litex Lovech',kind:''}]);
    // Maddesi eski kalmış oyuncu: yeni kulübü kendi maç kayıtlarımızdan; aynı kulübün başka yazılışı ikinci kulüp sayılmaz
    const T=(id,name)=>[{id,name}],own=(season,id,name,apps,goals,last)=>({season,code:'tha.1',kind:'lig',teams:T(id,name),apps,goals,last}),nw=(club,career,rows,article,x)=>{const card={club,career,article,transfers:[],...x},my={scr:{card,seasons:{rows}}},N=pxNewer(my,card),M={my,j:{},card,wiki:null,newer:N};return N?{n:[N.name,N.from,N.m,N.g,N.was],spans:pxSpans(my,{},M).map(s=>[s.name,s.from,s.to,s.open?1:0,s.unk?1:0,s.m]),moves:pxTransfers({},M).map(t=>[t.y,t.f.n,t.o.n,t.seen?1:0])}:null};
    const R=own(2025,'t_ray','Rayong FC',28,14,'2026-05-10'),C=own(2026,'t_cho','Chonburi FC',13,4,'2026-12-24'),cl={id:'t_cho',name:'Chonburi FC',code:'tha.1',lastMatch:'2026-12-24'},ray={club:'Rayong',id:'t_ray',from:2024,open:true,apps:58,goals:34},art={date:'2026-11-13',clubDate:'2026-03-07'};
    const newer={moved:nw(cl,[{club:'Chiangmai',from:2023,to:2024,apps:9,goals:1},ray],[C,R],art),
      spelling:nw({id:'t_amd',name:'Amed Sportif',code:'tur.1',lastMatch:'2026-12-20'},[{club:'Amedspor',from:2026,open:true,apps:16,goals:9}],[own(2026,'t_amd','Amed Sportif',16,9,'2026-12-20'),own(2025,'t_hof','Hoffenheim',20,5,'2026-05-10')],art),
      same:nw(cl,[{club:'Chonburi',id:'t_cho',from:2024,open:true}],[C,R],art),fresh:nw(cl,[ray],[C,R],{date:'2026-12-25',clubDate:'2026-12-25'}),known:nw(cl,[ray],[C,R],art,{movedTo:{name:'Rayong'}}),empty:nw(cl,[ray],[],art)};
    return {wrong,about,youth,first,newer,exo:['FC Bayern Munich','Bayern München Youth','FK Crvena Zvezda','AC Milan','İstanbul Başakşehir F.K.','S.L. Benfica','Sporting CP B','AS Roma','FC Porto'].map(x=>pxTeam(x)),
      money:Object.fromEntries(['€22.50m','16,5 mil. €','16,50 mil. €','€65.0K','€4.00M','500 bin €','3,5 milyon €','€3.500.000','500.000 €','995000','€1.2bn','1,2 mrd €','750 tsd. €','Bedelsiz','draft','',null,0,1250000].map(v=>[String(v),playerMarketValueNumber(v)])),
      till:['2025','2026','2027','2028','2029','2030','2031','2040','2027-06-30'].map(pxTill),
      guess:Object.fromEntries(['Inter Miami CF','Inter','Arsenal FC','Arsenal Kyiv','Galatasaray','Barcelona SC'].map(t=>[t,guessPitchCodeFromTeam(t)])),
      region:[['Asturias','A'],['Katalonya','A'],['İspanya','A'],['İspanya','U23']].map(([team,level])=>[team,pxLevelOf({team,level}),/<img class="fl"/.test(pxFl(team))]),
      // Planlı kiralık dönüşü ayrı transfer sayılmaz; kiralık satırına bitiş günü olarak yazılır
      loan:tr([row('2099-06-30','İstanbul Başakşehir','Bodrum FK','Kiralıktan dönüş'),row('2026-08-20','Bodrum FK','İstanbul Başakşehir','Kiralık'),row('2024-07-01','Altınordu FK','Bodrum FK','Bonservis','€400.000')]),
      // Aynı kulübün takımları arasındaki geçiş transfer değildir
      home:tr([row('2023-07-01','SL Benfica U23','FC Midtjylland','Bedelsiz'),row('2022-07-01','SL Benfica U19','SL Benfica U23','Transfer','',{inner:true})]),
      // Tarihsiz kayıt: maddede o kulübe aynı türde tek geçiş varsa onun yılı ve bedeli; birden çoksa tahmin yok
      undated:tr([row('','Ajax','Fulham','Bonservis')],[{year:2021,from:'Ajax',to:'Fulham',kind:'b',amount:5e6,currency:'€'}]),
      unsure:tr([row('','Ajax','Fulham','Bonservis')],[{year:2021,from:'Ajax',to:'Fulham',kind:'b',amount:5e6,currency:'€'},{year:2024,from:'Roma',to:'Fulham',kind:'b',amount:7e6,currency:'€'}]).filter(x=>x[1]==='Ajax'&&!x[0]).length};
  },F);
  console.log(JSON.stringify({...out,errors}));await b.close();
})();
