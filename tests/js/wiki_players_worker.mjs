// Madde 2 (21 Ara): Wikipedia bilgi kutusu (kulüp + millî) ve Wikimedia fotoğraf eşleştirmesi. Gerçek yanıtlardan alınmış sabit veri; ağ yok.
import fs from 'fs';import os from 'os';import path from 'path';import {pathToFileURL} from 'url';
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'wp-')),f=path.join(dir,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { wikiInfoboxCareer, wikimediaPhotoRows, wikimediaPickPhoto, wikimediaPlayerPhotos, wikidataPlayerBio };\n');
const w=await import(pathToFileURL(f).href);
const fx=n=>JSON.parse(fs.readFileSync(new URL('../fixtures/'+n,import.meta.url),'utf8'));
const players=fx('wiki_infobox_players.json'),sparql=fx('wikidata_photo_rows.json'),out={};
out.career=Object.fromEntries(players.map(p=>[p.name,w.wikiInfoboxCareer(p.html)]));
out.none=w.wikiInfoboxCareer('<table class="infobox"><tr><th>Born</th><td>1997</td></tr></table>');
const row='<tr><th>2019–2020</th><td>→ Kulüp (kiralık)</td><td></td><td></td></tr>';
out.synthetic=w.wikiInfoboxCareer('<table class="infobox"><tr><th>Altyapı kariyeri</th></tr><tr><th>2001-2005</th><td>Altyapı FK</td></tr><tr><th>Profesyonel kariyeri*</th></tr>'+row+row+'<tr><th>Toplam</th><td></td><td>5</td><td>(1)</td></tr><tr><th>Teknik direktörlük kariyeri</th></tr><tr><th>2024–</th><td>Yönettiği Takım</td></tr></table>');
// Ağ taklidi: Wikidata sorgusu gerçek yanıt, tm_players sahte satırlar.
const calls=[];let db=[],sparqlBody=sparql,sparqlStatus=200;
globalThis.fetch=async u=>{u=String(u);calls.push(u);
  if(u.includes('query.wikidata.org'))return new Response(JSON.stringify(sparqlBody),{status:sparqlStatus});
  if(u.includes('/rest/v1/tm_players'))return new Response(JSON.stringify(db),{status:200});
  return new Response('{}',{status:404});};
const rows=await w.wikimediaPhotoRows(players.map(p=>p.born));
out.queries=calls.length;
out.photos=Object.fromEntries(players.map(p=>[p.name,w.wikimediaPickPhoto({name:p.name.replace(' (tr)',''),born:p.born},rows)]));
const P=(o,r)=>w.wikimediaPickPhoto(o,r),base={qid:'Q1',born:'2000-01-01',file:'A.jpg',names:['Ali Kaya'],tms:['11']};
out.rules={
  wrongBorn:P({name:'Ali Kaya',born:'2000-01-02'},[base]),
  otherTmId:P({name:'Ali Kaya',born:'2000-01-01',tm:'12'},[base]),
  idWins:(P({name:'A. K.',born:'2000-01-01',tm:'11'},[base,{...base,qid:'Q2',tms:[],file:'B.jpg'}])||{}).qid,
  ambiguous:P({name:'Ali Kaya',born:'2000-01-01'},[{...base,tms:[]},{...base,qid:'Q2',tms:[]}]),
  singleWord:P({name:'Ali',born:'2000-01-01'},[{...base,tms:[]}]),
  otherName:P({name:'Veli Kaya',born:'2000-01-01'},[{...base,tms:[]}]),
  svg:P({name:'Ali Kaya',born:'2000-01-01'},[{...base,tms:[],file:''}])
};
const env={SUPABASE_URL:'https://x.supabase.co',SUPABASE_SERVICE_ROLE_KEY:'k',SUPABASE_KEY:'k'};
db=[{tm_id:'1064506',name:'Adam Boayar',team_name:'Elche CF',born:'2005-10-13'}];
try{calls.length=0;const r=await w.wikimediaPlayerPhotos(env,[{tm:'1064506',name:'Adam Boayar',team:'Elche'},{tm:'',name:'Doğumsuz Oyuncu',team:'X'}]);out.batch={keys:Object.keys(r.photos),checked:r.checked,asked:r.asked,sparql:calls.filter(u=>u.includes('query.wikidata')).length};}catch(e){out.batchError=String(e.message);}
db=[];try{calls.length=0;const r=await w.wikimediaPlayerPhotos(env,[{tm:'5',name:'Bilinmeyen Oyuncu',team:'X'}]);out.unknown={photos:r.photos,sparql:calls.filter(u=>u.includes('query.wikidata')).length};}catch(e){out.unknownError=String(e.message);}
db=[{tm_id:'1064506',name:'Adam Boayar',team_name:'Elche CF',born:'2005-10-13'}];sparqlStatus=429;
try{await w.wikimediaPlayerPhotos(env,[{tm:'1064506',name:'Adam Boayar',team:'Elche'}]);out.failThrows=false;}catch(_){out.failThrows=true;}
calls.length=0;out.noBorn=await w.wikidataPlayerBio('Arda Güler','');out.noBornCalls=calls.length;
console.log(JSON.stringify(out));fs.rmSync(dir,{recursive:true,force:true});
