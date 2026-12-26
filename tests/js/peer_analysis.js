// Görev 7/8/3: oyuncu güçlü/gelişime açık yönler (akran yüzdeliği), karşılaştırma arama sonucu düzeni, kadro hata metinleri.
// Gerçek Worker yanıtı biçimindeki örnek veri (tur.1 2026, Osimhen — 15 Ara canlı RPC çıktısından alınmıştır); tarayıcı masaüstü Chromium.
const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();const pg=await (await b.newContext({viewport:{width:360,height:800}})).newPage();
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
  await pg.route(/^https?:\/\//,r=>r.abort());
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(600);
  const out=await pg.evaluate(()=>{
    const osimhen={available:true,group:'FWD',code:'tur.1',season:2026,minutes:555,peers:62,metrics:[{key:'goals',per90:1.459,percentile:99,peersWithData:62},{key:'xg',per90:1.151,percentile:99,peersWithData:62},{key:'shots',per90:9.243,percentile:99,peersWithData:62},{key:'shots_on_target',per90:4.054,percentile:99,peersWithData:62},{key:'dribbles',per90:0.324,percentile:15,peersWithData:62},{key:'duels',per90:0.324,percentile:6,peersWithData:62},{key:'tackles',per90:0,percentile:1,peersWithData:62},{key:'saves',per90:0,percentile:50,peersWithData:62}]};
    const el=document.getElementById('shBody'),draw=(peer,tab)=>{showSheet();cur={kind:'player',it:{name:'Victor Osimhen',pos:'Centre-Forward'},tab,info:{bio:{'Mevki':'Centre-Forward'}},stats:null,infoLoaded:true,wikiBioLoaded:true,pitchRecentMatches:[],pitchRecentEnrichmentAttempted:true,scr:{peer}};renderPlayer();return el.innerText.replace(/\s+/g,' ')};
    const html=draw(osimhen,'ozet'),card=[...el.querySelectorAll('.ds-card')].find(x=>/^Ligdeki yeri/.test(x.innerText.trim())),names=t=>{const out=[];let on=false;for(const x of card.querySelectorAll('.px-grp,.px-pc')){if(x.classList.contains('px-grp'))on=x.textContent===t;else if(on)out.push(x.querySelector('span').firstChild.textContent)}return out};
    const strong=names('Güçlü yönleri'),weak=names('Geride kaldığı alanlar'),full=draw(osimhen,'analiz'),low=draw({...osimhen,minutes:200},'analiz'),lowBrief=draw({...osimhen,minutes:200},'ozet'),none=draw({available:false,reason:'no_link'},'analiz');
    return {strong,weak,tacklesInFullList:/Top kapma/.test(full),savesIgnored:!/Kurtarış/.test(full),
      htmlHasPeers:/62 hücum oyuncusu/.test(html),lowMinutesMsg:/200 dakika oynadı/.test(low)&&/en az 450 dakika/.test(low)&&!/Yüzdelik/.test(low)&&!/Ligdeki yeri/.test(lowBrief),noCardWhenNoData:!/Ligdeki yeri/.test(none),
      rosterQuota:/günlük istek sınırı/.test(rosterErrorText('Error: You have reached the request limit for the day')),rosterMissing:/bulunamadı/.test(rosterErrorText('Bu takımın güncel kadrosu kaynaklarda bulunamadı.'))};
  });
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
