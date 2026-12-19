// Madde 11/20: hakem araması ve profili Wikidata/Wikipedia'dan (ağ sahte). Futbol hakemi olmayan kayıt elenir,
// aynı adlı birden fazla hakemde yalnız adla profil açılmaz, bilinmeyen alan boş kalır.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skr-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { wikidataRefereeSearch, wikidataRefereeProfile };\n');
const ref=(id,label,extra={})=>({id,labels:{tr:{value:label}},claims:{P106:[{mainsnak:{datavalue:{value:{id:'Q859528'}}}}],P1532:[{mainsnak:{datavalue:{value:{id:'Q43'}}}}],P569:[{mainsnak:{datavalue:{value:{time:'+1986-08-01T00:00:00Z',precision:11}}}}],...extra},sitelinks:{trwiki:{title:label}}});
const ENT={Q1:ref('Q1','Halil Umut Meler',{P1344:[{mainsnak:{datavalue:{value:{id:'Q50'}}}}]}),Q2:{id:'Q2',labels:{tr:{value:'Halil Meler'}},claims:{P106:[{mainsnak:{datavalue:{value:{id:'Q937857'}}}}]}},
  Q3:ref('Q3','Ali Yılmaz'),Q4:ref('Q4','Ali Yılmaz'),Q43:{id:'Q43',labels:{tr:{value:'Türkiye'}}},Q50:{id:'Q50',labels:{tr:{value:'2024 Avrupa Futbol Şampiyonası'}}}};
const seen=[];
globalThis.fetch=async(u)=>{u=String(u);seen.push(u);const url=new URL(u);
  if(url.hostname==='www.wikidata.org'){const a=url.searchParams.get('action');
    if(a==='query'){const q=url.searchParams.get('srsearch');return new Response(JSON.stringify({query:{search:/meler/i.test(q)?[{title:'Q1'}]:/yilmaz|yılmaz/i.test(q)?[{title:'Q3'},{title:'Q4'}]:[]}}));}
    if(a==='wbsearchentities'){const q=url.searchParams.get('search');return new Response(JSON.stringify({search:/meler/i.test(q)?[{id:'Q2'},{id:'Q1'}]:[]}));}
    if(a==='wbgetentities'){const ids=url.searchParams.get('ids').split('|');return new Response(JSON.stringify({entities:Object.fromEntries(ids.map(i=>[i,ENT[i]||{id:i,missing:''}]))}));}}
  if(/tr\.wikipedia\.org\/api\/rest_v1\/page\/summary/.test(u))return new Response(JSON.stringify({extract:'Halil Umut Meler Türk futbol hakemidir.',content_urls:{mobile:{page:'https://tr.m.wikipedia.org/wiki/Halil_Umut_Meler'}}}));
  return new Response('{}',{status:404});};
const w=await import(f);const out={};
out.search=(await w.wikidataRefereeSearch('meler')).map(x=>[x.qid,x.name,x.country,x.born]);
const p=await w.wikidataRefereeProfile('Q1','');
out.profile={ok:p.available,born:p.born,country:p.country,t:p.tournaments,about:!!p.about,height:p.heightCm,birthPlace:p.birthPlace};
out.notReferee=(await w.wikidataRefereeProfile('Q2','')).available;
out.ambiguous=(await w.wikidataRefereeProfile('','Ali Yılmaz')).available;
out.byName=(await w.wikidataRefereeProfile('','Halil Umut Meler')).qid||null;
out.noAF=!seen.some(u=>/api-sports|api-football/.test(u));
console.log(JSON.stringify(out));
