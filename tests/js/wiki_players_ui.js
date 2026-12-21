// Madde 2 (21 Ara): eksik fotoğraf tamamlayıcısı, baş harfli yer tutucu, Wikimedia kaynak satırı; kariyer/transfer/millî takım bölümleri. Ağ yok.
// argv: html, kariyer JSON'u (wiki_players_worker.mjs çıktısı), ekran görüntüsü klasörü (isteğe bağlı)
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{
  const career=JSON.parse(fs.readFileSync(process.argv[3],'utf8')).career,shots=process.argv[4]||'';
  const b=await chromium.launch(),out={errors:[],photo:{},career:{},overflow:[]};
  const PNG=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAYAAABytg0kAAAAFElEQVR4nGNkaGD4z8DAwMDEAAUADiQBgn8qFtUAAAAASUVORK5CYII=','base64');
  for(const width of [360,390,412,430])for(const theme of ['dark','light']){
    const pg=await b.newPage({viewport:{width,height:800}});
    await pg.route(/^https?:\/\//,r=>/commons\.wikimedia\.org.*Good/.test(r.request().url())||/ok\.example/.test(r.request().url())?r.fulfill({status:200,contentType:'image/png',body:PNG}):r.abort());
    pg.on('pageerror',e=>out.errors.push(String(e.message).slice(0,150)));
    await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(400);
    await pg.evaluate(t=>{const a=document.getElementById('skAuth');if(a)a.remove();document.body.classList.toggle('light',t==='light');},theme);
    const first=width===360&&theme==='dark';
    if(first){
      out.photo=await pg.evaluate(async()=>{
        const r={},calls=[];const wait=ms=>new Promise(x=>setTimeout(x,ms));
        window.api=async p=>{calls.push(p);if(p.startsWith('/player-photos?'))return {photos:{'adam boayar|elche':{name:'Adam Boayar',photo:'https://commons.wikimedia.org/wiki/Special:FilePath/Good.jpg?width=240',page:'https://commons.wikimedia.org/wiki/File:Good.jpg'},'bozuk foto|elche':{name:'Bozuk Foto',photo:'https://commons.wikimedia.org/wiki/Special:FilePath/Broken.jpg?width=240',page:'x'}}};return {};};
        cur={kind:'x'};showSheet();const el=document.querySelector('#shBody');
        const html='<div data-wptm="111" data-wpteam="Elche">'+avatar('','Adam Boayar')+'</div><div data-wptm="222" data-wpteam="Elche">'+avatar('','Bozuk Foto')+'</div><div data-wptm="333" data-wpteam="Elche">'+avatar('https://ok.example/a.png','Var Olan')+'</div><div data-wptm="444" data-wpteam="Elche">'+avatar('','Fotosuz Oyuncu')+'</div><div>'+avatar('','Kimliksiz Kişi')+'</div>'+skPic([],'Adam Boayar','round',{tm:'111',team:'Elche'})+skPic([],'Teknik Direktör','round');
        el.innerHTML=html;await wait(900);
        const box=[...el.querySelectorAll('.avw')];
        r.src=box.map(x=>{const i=x.querySelector('img');return i?i.getAttribute('src'):x.textContent.trim()});
        r.skp=[...el.querySelectorAll('.skp')].map(x=>!!x.querySelector('img'));
        r.calls=calls.filter(c=>c.startsWith('/player-photos')).map(c=>decodeURIComponent(c));
        r.credit=(el.querySelector(':scope>.wiki-photo-credit')||{}).innerText||'';r.creditHref=[...el.querySelectorAll('.wiki-photo-credit a')].map(a=>a.href);
        // Ekran yeniden çizilince fotoğraf bellekteki sonuçtan gelir; ikinci istek yok, kaynak satırı tek.
        skPatchHTML(el,html);await wait(600);
        r.again={calls:calls.filter(c=>c.startsWith('/player-photos')).length,img:!!el.querySelector('.avw img[src*="Good.jpg"]'),credits:el.querySelectorAll('.wiki-photo-credit').length};
        el.innerHTML='<div data-wptm="111" data-wpteam="Elche">'+avatar('https://ok.example/kirik-degil.png','Adam Boayar')+'</div>';await wait(300);r.keep=el.querySelector('.avw img').getAttribute('src');r.creditGone=!el.querySelector('.wiki-photo-credit');
        return r;
      });
    }
    for(const [name,c] of Object.entries(career)){
      if(!first&&!['Cenk Tosun','Salih Özcan'].includes(name))continue;
      const res=await pg.evaluate(async([name,c])=>{
        const calls=[];const wait=ms=>new Promise(x=>setTimeout(x,ms));
        window.api=async p=>{calls.push(p);if(p.startsWith('/player-wiki-bio?'))return {matched:true,qid:'Q1',verifiedBy:'birthDate',photo:'https://commons.wikimedia.org/wiki/Special:FilePath/Good.jpg?width=400',photoPage:'https://commons.wikimedia.org/wiki/File:Good.jpg',infoboxCareer:c.clubs,infoboxNational:c.national,infoboxUrl:'https://en.wikipedia.org/wiki/X',clubs:[],awards:[]};return {};};
        const it={name:name.replace(' (tr)',''),team:c.clubs[c.clubs.length-1].team,pos:'Attacking Midfield'};
        cur={kind:'player',it,tab:'transferler',infoLoaded:true,info:{player:{name:it.name},bio:{'Doğum Tarihi':'29 Ocak 1997'},about:'',transfers:[],historyProviderAvailable:true},stats:null};
        showSheet();renderPlayer();await wait(60);const el=document.querySelector('#shBody'),T=x=>x.innerText.replace(/\s+/g,' ').trim();
        const r={transfers:[...el.querySelectorAll('.transfer-history-row')].map(T),clubs:[...el.querySelectorAll('.wiki-career-clubs .player-history-row')].map(T),national:[...el.querySelectorAll('.wiki-career-national .player-history-row')].map(T),titles:[...el.querySelectorAll('.player-summary-title b')].map(T)};
        r.over=[...el.querySelectorAll('.player-history-row,.player-transfer-route,.wiki-photo-credit')].filter(x=>{const q=x.getBoundingClientRect();return q.width&&(q.right>innerWidth+1||q.left<-1)}).length+(document.documentElement.scrollWidth>innerWidth?100:0);
        return r;
      },[name,c]);
      if(first)out.career[name]=res;if(res.over)out.overflow.push([width,theme,name,res.over]);
      if(shots&&name==='Cenk Tosun')await pg.screenshot({path:shots+`/n2_transfer_${width}_${theme}.png`,fullPage:false});
    }
    if(first){
      out.tab=await pg.evaluate(async()=>{const wait=ms=>new Promise(x=>setTimeout(x,ms)),el=document.querySelector('#shBody'),r={};
        cur.tab='kariyer';renderPlayer();await wait(60);r.career=[...el.querySelectorAll('.player-summary-title b')].map(x=>x.innerText.trim());r.emptyMsg=[...el.querySelectorAll('.empty')].map(x=>x.innerText.trim());
        cur.tab='ozet';renderPlayer();await wait(500);const h=el.querySelector('.pvx-photo img');r.hero=h&&h.getAttribute('src');r.heroCredit=[...el.querySelectorAll('.pvx-id .wiki-photo-credit')].map(a=>[a.innerText.trim(),a.href]);
        // Doğum tarihi yoksa Wikipedia/Wikidata kaydı istenmez.
        const calls=[];window.api=async p=>{calls.push(p);return {}};cur={kind:'player',it:{name:'Tarihsiz Oyuncu',team:'X'},tab:'transferler',infoLoaded:true,info:{player:{name:'Tarihsiz Oyuncu'},bio:{},transfers:[]},stats:null};renderPlayer();await wait(80);r.noBornCalls=calls.filter(c=>c.startsWith('/player-wiki-bio')).length;r.noBornText=[...el.querySelectorAll('.empty')].map(x=>x.innerText.trim());
        return r;});
    }
    await pg.close();
  }
  console.log(JSON.stringify(out));await b.close();
})();
