// Madde 1 (22 Ara): ana sayfa günün listesini tek istekle alır; merkez "parçalı iste" derse eski yola döner; Wikipedia satırında kaynak ve tarih,
// sonucu bilinmeyen maçta uyarı işareti görünür. Masaüstü Chromium, 360 px mobil boyut taklidi (gerçek Android değildir).
const {chromium}=require('playwright');
const file=process.argv[2];
// Saat sabit başlar (18:00 TSİ): İstanbul'da gece yarısına yakın çalışınca maçlar başka güne düşüyor ve test saate göre kırılıyordu.
const SHIFT=Date.parse('2026-12-22T15:00:00Z')-Date.now(),NOW=()=>Date.now()+SHIFT;
const iso=min=>new Date(NOW()+min*60000).toISOString();
const today=()=>new Date(NOW()+3*3600e3).toISOString().slice(0,10);
const mk=(id,code,name,country,st,h,a,g,x={})=>({fixture:{id,date:x.date||iso(-60),status:{short:st,elapsed:st==='2H'?67:null},...(x.pending?{pending:true}:{})},league:{id:'e:'+code,code,name,country,round:x.round||'',logo:''},teams:{home:{id:h,name:h,logo:''},away:{id:a,name:a,logo:''}},goals:{home:g?g[0]:null,away:g?g[1]:null},...(x.alt?{alt:x.alt}:{}),...(x.credit?{credit:x.credit}:{})});
const credit={n:'Wikipedia',t:'2026–27 Turkish Cup',d:'2026-12-22'};
const cup=mk('w:tur.cup:2026:konyaspor:umraniyespor','tur.cup','Türkiye Kupası','Türkiye','NS','Konyaspor','Ümraniyespor',null,{pending:true,credit,round:'5. Tur',date:iso(-150)});
const rows=[mk('e:eng.1:1','eng.1','Premier Lig','İngiltere','2H','Arsenal','Chelsea',[1,0],{alt:['p:m_1']}),cup,mk('e:eng.1:2','eng.1','Premier Lig','İngiltere','FT','Everton','Fulham',[2,2]),mk('p:m_7','kor.1','K League 1','G. Kore','FT','Ulsan','Jeonbuk',[0,1])];
(async()=>{
  const b=await chromium.launch(),out={};
  const open=async(opts={})=>{
    const ctx=await b.newContext({viewport:{width:360,height:800}}),pg=await ctx.newPage(),seen=[],errors=[],mode={all:opts.all||'ok'};
    pg.on('pageerror',e=>errors.push(String(e.message||e).slice(0,160)));
    await pg.addInitScript(off=>{const D=Date;window.Date=class extends D{constructor(...a){if(a.length)super(...a);else super(D.now()+off)}static now(){return D.now()+off}}},SHIFT);
    await pg.addInitScript(f=>{try{if(!localStorage.getItem('favs'))localStorage.setItem('favs',JSON.stringify(f))}catch(_){}},opts.favs||[]);
    await pg.route('**/*',async r=>{const u=r.request().url();if(u.startsWith('file:')||u.startsWith('data:')||u.startsWith('blob:'))return r.continue();
      if(!/workers\.dev|supabase\.co/.test(u))return r.fulfill({status:404,body:''});
      const url=new URL(u),send=(body,status=200)=>r.fulfill({status,contentType:'application/json',headers:{'access-control-allow-origin':'*'},body:JSON.stringify(body)});
      if(url.pathname==='/fixtures'){const part=url.searchParams.get('part'),d=url.searchParams.get('date');seen.push(d===today()?part:'+'+part);
        if(part==='all'){if(mode.all==='down')return send({error:'hazır değil',useParts:true},503);return send({board:1,response:d===today()?(mode.all==='short'?rows.slice(0,1):rows):[],incomplete:mode.all==='short',updatedAt:new Date().toISOString()});}
        return send({parts:8,partSize:20,response:d===today()&&part==='0'?rows.filter(m=>!m.credit):[]});}
      if(url.pathname==='/match'){const id=url.searchParams.get('id');if(id===cup.fixture.id)return send({match:{...cup,league:{...cup.league,round:''},credit:{...credit,url:'https://en.wikipedia.org/wiki/2026%E2%80%9327_Turkish_Cup'},events:[],lineups:[],statistics:[],referee:'',attendance:12345}});return send({error:'yok'},404);}
      return send({});});
    await pg.goto('file://'+file);await pg.evaluate(()=>{const a=document.getElementById('skAuth');if(a)a.remove()});await pg.waitForTimeout(opts.wait||2500);
    return {pg,seen,errors,mode,ctx};};
  // 1) tek istek
  {const {pg,seen,errors,mode,ctx}=await open({favs:['p:m_1']});
    const info=()=>pg.evaluate(()=>({n:state.data.length,ids:state.data.map(m=>m.fixture.id),favs:[...state.favs],cnt:document.querySelector('#cnt').textContent,src:[...document.querySelectorAll('#list .lg-src')].map(e=>e.textContent),marks:[...document.querySelectorAll('#list .st-stale')].map(e=>e.title),sections:[...document.querySelectorAll('#list .lgh b,#list .lgh .lgn,#list .lgh')].length,over:document.documentElement.scrollWidth>innerWidth,bad:/undefined|\bnull\b|NaN|\[object/.test(document.body.innerText)}));
    const a=await info();out.one={calls:seen.filter(x=>!x.startsWith('+')),near:[...new Set(seen.filter(x=>x.startsWith('+')))],...a,errors};
    // sessiz yenilemede kaynaklardan biri yoksa dolu liste kısa listeyle ezilmez
    mode.all='short';await pg.evaluate(()=>load(true));await pg.waitForTimeout(600);out.shorter=(await info()).n;
    mode.all='ok';await pg.evaluate(()=>load(true));await pg.waitForTimeout(600);
    // maç ekranı: kaynak bağlantısı, tarih, "sonuç bekleniyor"
    await pg.evaluate(id=>openMatch(id),cup.fixture.id);await pg.waitForTimeout(1200);
    out.match=await pg.evaluate(()=>{const t=document.querySelector('#shBody');const l=t.querySelector('.match-credit a');return {pending:!!t.querySelector('.match-pending'),credit:(t.querySelector('.match-credit')||{}).textContent,href:l&&l.href,rel:l&&l.rel,head:(()=>{const c=t.querySelector('.sb-lg').cloneNode(true);c.querySelectorAll('[aria-hidden]').forEach(x=>x.remove());return c.textContent.replace(/\s+/g,' ').trim()})(),ko:(t.querySelector('.sb-ko')||{}).textContent,bad:/undefined|\bnull\b|NaN|\[object/.test(t.innerText)}});
    await pg.evaluate(()=>{cur.tab='bilgi';renderMatch()});await pg.waitForTimeout(200);out.info=await pg.evaluate(()=>({credit:!!document.querySelector('#shBody .match-credit'),crowd:/12\.345/.test(document.querySelector('#shBody').innerText)}));
    // lig adları: özgün marka adı yarım çevrilmez ("Ligi One"), başka ülkenin ligi "La Liga 2" olmaz, eleme turu ana turla karışmaz
    out.names=await pg.evaluate(()=>[['eng.3','League One','İngiltere'],['eng.4','League Two','İngiltere'],['eng.5','National League','İngiltere'],['kor.1','K League 1','G. Kore'],['kor.2','K League 2','G. Kore'],['jpn.3','J3 League','Japonya'],['aus.w.1','A-League Kadınlar','Avustralya'],['vie.1','V.League 1','Vietnam'],['uru.2','Segunda División','Uruguay'],['esp.2','Segunda División','İspanya'],['uefa.europa.conf_qual','UEFA Konferans Ligi Elemeleri','Avrupa'],['uefa.europa.conf','Conference League','Avrupa'],['','Champions League Group','Europe'],['','Egyptian Premier League','']].map(([code,name,country])=>lgT({id:'e:'+code,code,name,country}).name));
    out.oneErrors=errors.slice();await ctx.close();}
  // 2) merkez kapalı: eski parçalı yol, bir dakika boyunca toplu istek yinelenmez
  {const {pg,seen,errors,ctx}=await open({all:'down',wait:4500});await pg.evaluate(()=>load(true));await pg.waitForTimeout(1200);
    const c=seen.filter(x=>!x.startsWith('+'));out.down={all:c.filter(x=>x==='all').length,parts:[...new Set(c.filter(x=>x!=='all'))].sort(),n:await pg.evaluate(()=>state.data.length),errors};await ctx.close();}
  console.log(JSON.stringify(out));await b.close();
})().catch(e=>{console.error(e);process.exit(1)});
