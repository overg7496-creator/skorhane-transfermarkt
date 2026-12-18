// Madde 4 (18 Ara): ana sayfa sıralaması önem derecesine göre; kupalar otomatik en üste çıkmaz (Görev 13 kuralının yerine).
// Örnek maçlar sahte (simülasyon); organizasyon adları 9–15 Ara gerçek ana sayfa verisinden alındı. Masaüstü Chromium.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:412,height:900}})).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(700);
  const out=await pg.evaluate(()=>{
    const mk=(id,code,name,country,time,h,a)=>({fixture:{id,date:'2026-12-16T'+time+':00Z',status:{short:'NS'}},league:{id:code,code,name,country},teams:{home:{name:h},away:{name:a}},goals:{home:null,away:null}});
    const data=[
      mk('1','eng.1','Premier Lig','İngiltere','20:00','Arsenal','Chelsea'),
      mk('2','uefa.champions','UEFA Şampiyonlar Ligi','Avrupa','20:00','Real','Inter'),
      mk('3','ita.coppa_italia','İtalya Kupası','İtalya','19:00','Juventus','Lazio'),
      mk('4','s:Polish Cup','Polish Cup','','15:00','Legia','Lech'),
      mk('5','tur.cup','Türkiye Kupası','Türkiye','17:00','Galatasaray','Kayserispor'),
      mk('6','s:UEFA Youth League','UEFA Youth League','','12:00','A','B'),
      mk('7','eng.league_cup','Lig Kupası','İngiltere','21:00','Liverpool','Spurs'),
      mk('8','tur.1','Süper Lig','Türkiye','16:00','Fenerbahçe','Göztepe'),
      mk('9','s:Japanese Emperor\'s Cup','Japanese Emperor\'s Cup','','10:00','Kobe','Urawa'),
      mk('10','s:Asean Club Championship Shopee Cup','Asean Club Championship Shopee Cup','','11:00','X','Y'),
      mk('11',"s:Women's FA Cup","Women's FA Cup",'','09:00','W1','W2'),
      mk('12','s:Thai FA Cup','Thai FA Cup','Thailand','08:00','Buriram','Port'),
      mk('13','bul.cup','Bulgarian Cup','Bulgaria','08:30','Levski','CSKA'),
      mk('14','ksa.1','Suudi Pro Lig','Suudi Arabistan','18:00','Al Hilal','Al Nassr'),
      mk('15','ger.1','Bundesliga','Almanya','19:30','Bayern','Dortmund'),
      mk('16','bul.1','Bulgarian First League','Bulgaria','12:00','Ludogorets','Botev')
    ];
    state.data=data;state.tab='all';state.q='';state.date=new Date('2026-12-16T12:00');render();
    const order=[...document.querySelectorAll('#list .lgh')].map(x=>x.getAttribute('data-lg'));
    const badges=[...document.querySelectorAll('#list .lg-cup .lgh')].map(x=>x.getAttribute('data-lg'));
    state.data=[data[0],data[7],data[1]];render();
    const noCup=[...document.querySelectorAll('#list .lgh')].map(x=>x.getAttribute('data-lg'));const noCupHasBadge=!!document.querySelector('#list .lg-cup');
    // Önemli lig yoksa önemli kupa üste çıkar; önemsiz kupa yine birinci olmaz.
    state.data=[data[11],data[12],data[2],data[15]];render();
    const cupDay=[...document.querySelectorAll('#list .lgh')].map(x=>x.getAttribute('data-lg'));
    return {order,badges,noCupHasBadge,noCup,cupDay,dbg:data.map(x=>[x.league.code,homeLeagueOrder(x.league),homeCountryTier(x.league),rank(x.league)])};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
