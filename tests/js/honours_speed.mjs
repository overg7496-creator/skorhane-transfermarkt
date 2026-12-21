// Madde 3 (21 Ara): soğuk açılışta ad doğrudan Wikipedia maddesiyse arama turu beklenmez; kimlik (doğum tarihi) kuralı değişmez. Ağ yok.
import fs from 'fs';
const src=fs.readFileSync(process.argv[2],'utf8'),i=src.indexOf('async function playerWikipediaHonours('),j=src.indexOf('async function playerAchievementsWithFallback(');
const norm=v=>String(v||'').toLowerCase().trim(),wait=ms=>new Promise(r=>setTimeout(r,ms));
const G=t=>({available:true,url:'u',groups:[{role:'player',group:'X',individual:false,items:[{title:t,years:['2020']}]}]}),none={available:false,groups:[]};
const run=async(o,name='Ad Soyad',born='1993-02-19')=>{const calls=[];const f=new Function('wikiTitle','wikiHonours','wikiBirthIso','wikidataFootballerByBirth','pitchNorm','nkp',src.slice(i,j)+';return playerWikipediaHonours;')(
  async n=>{calls.push('ara');await wait(o.searchMs||0);if(o.searchFail)throw new Error('ağ');return o.title||''},async(t,l)=>{calls.push('kupa:'+(l||'en')+':'+t);return o.hon[t]||none},async t=>o.born[t]||'',async()=>{calls.push('wd');return o.wd||null},norm,norm);
  const t0=Date.now();let r;try{r=await f({},name,'',born)}catch(e){r={error:e.message}}return {ms:Date.now()-t0,titles:(r.trophies||[]).map(t=>t.title),available:r.available,reason:r.reason||r.error||'',calls}};
const out={
  direct:await run({searchMs:400,hon:{'Ad Soyad':G('Doğru')},born:{'Ad Soyad':'1993-02-19'},title:'Ad Soyad'}),
  namesake:await run({hon:{'Ad Soyad':G('Başkası'),'Ad Soyad (footballer)':G('Doğru')},born:{'Ad Soyad':'1950-01-01','Ad Soyad (footballer)':'1993-02-19'},title:'Ad Soyad (footballer)'}),
  wrongPerson:await run({hon:{'Ad Soyad':G('Başkası')},born:{'Ad Soyad':'1950-01-01'},title:'Ad Soyad'}),
  searchFail:await run({hon:{},born:{},searchFail:true}),
  directDespiteSearchFail:await run({hon:{'Ad Soyad':G('Doğru')},born:{'Ad Soyad':'1993-02-19'},searchFail:true}),
  viaWikidata:await run({hon:{'Ad Soyad (tr)':G('Doğru')},born:{'Ad Soyad':'1993-02-19'},title:'Ad Soyad',wd:{en:'',tr:'Ad Soyad (tr)'}})};
console.log(JSON.stringify(out));
