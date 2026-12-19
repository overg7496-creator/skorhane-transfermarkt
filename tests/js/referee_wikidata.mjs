// Madde 11/20: hakem araması ve profili Wikidata/Wikipedia'dan (ağ sahte). Futbol hakemi olmayan kayıt elenir,
// aynı adlı birden fazla hakemde yalnız adla profil açılmaz, bilinmeyen alan boş kalır.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skr-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { wikidataRefereeSearch, wikidataRefereeProfile, wikidataPlayerBio };\n');
const ref=(id,label,extra={})=>({id,labels:{tr:{value:label}},claims:{P106:[{mainsnak:{datavalue:{value:{id:'Q859528'}}}}],P1532:[{mainsnak:{datavalue:{value:{id:'Q43'}}}}],P569:[{mainsnak:{datavalue:{value:{time:'+1986-08-01T00:00:00Z',precision:11}}}}],...extra},sitelinks:{trwiki:{title:label}}});
const ENT={Q1:ref('Q1','Halil Umut Meler',{P1344:[{mainsnak:{datavalue:{value:{id:'Q50'}}}}]}),Q2:{id:'Q2',labels:{tr:{value:'Halil Meler'}},claims:{P106:[{mainsnak:{datavalue:{value:{id:'Q937857'}}}}]}},
  Q3:ref('Q3','Ali Yılmaz'),
  Q10:{id:'Q10',labels:{tr:{value:'Arda Güler'}},claims:{P106:[{mainsnak:{datavalue:{value:{id:'Q937857'}}}}],P569:[{mainsnak:{datavalue:{value:{time:'+2005-02-25T00:00:00Z',precision:11}}}}],P19:[{mainsnak:{datavalue:{value:{id:'Q60'}}}}],P2048:[{mainsnak:{datavalue:{value:{amount:'+1.76',unit:'http://www.wikidata.org/entity/Q11573'}}}}],
    P166:[{mainsnak:{datavalue:{value:{id:'Q70'}}},qualifiers:{P585:[{datavalue:{value:{time:'+2024-01-01T00:00:00Z',precision:9}}}]}},{mainsnak:{datavalue:{value:{id:'Q71'}}},rank:'deprecated'}],
    P54:[{mainsnak:{datavalue:{value:{id:'Q81'}}},qualifiers:{P580:[{datavalue:{value:{time:'+2023-07-01T00:00:00Z',precision:11}}}]}},{mainsnak:{datavalue:{value:{id:'Q80'}}},qualifiers:{P580:[{datavalue:{value:{time:'+2021-01-01T00:00:00Z',precision:9}}}],P582:[{datavalue:{value:{time:'+2023-01-01T00:00:00Z',precision:9}}}],P1350:[{datavalue:{value:{amount:'+51'}}}],P1351:[{datavalue:{value:{amount:'+9'}}}]}}]},sitelinks:{trwiki:{title:'Arda Güler'}}},
  Q70:{id:'Q70',labels:{tr:{value:'Golden Boy'}}},Q71:{id:'Q71',labels:{tr:{value:'Yanlış Ödül'}}},Q80:{id:'Q80',labels:{tr:{value:'Fenerbahçe'}}},Q81:{id:'Q81',labels:{tr:{value:'Real Madrid'}}},
  Q11:{id:'Q11',labels:{tr:{value:'Arda Güler'}},claims:{P106:[{mainsnak:{datavalue:{value:{id:'Q937857'}}}}],P569:[{mainsnak:{datavalue:{value:{time:'+1990-01-01T00:00:00Z',precision:11}}}}]},sitelinks:{}},
  Q60:{id:'Q60',labels:{tr:{value:'Ankara'}}},Q4:ref('Q4','Ali Yılmaz'),Q43:{id:'Q43',labels:{tr:{value:'Türkiye'}}},Q50:{id:'Q50',labels:{tr:{value:'2024 Avrupa Futbol Şampiyonası'}}}};
const seen=[];
globalThis.fetch=async(u)=>{u=String(u);seen.push(u);const url=new URL(u);
  if(url.hostname==='www.wikidata.org'){const a=url.searchParams.get('action');
    if(a==='query'){const q=url.searchParams.get('srsearch');return new Response(JSON.stringify({query:{search:/arda/i.test(q)?[{title:'Q10'},{title:'Q11'}]:/meler/i.test(q)?[{title:'Q1'}]:/yilmaz|yılmaz/i.test(q)?[{title:'Q3'},{title:'Q4'}]:[]}}));}
    if(a==='wbsearchentities'){const q=url.searchParams.get('search');return new Response(JSON.stringify({search:/meler/i.test(q)?[{id:'Q2'},{id:'Q1'}]:[]}));}
    if(a==='wbgetentities'){const ids=url.searchParams.get('ids').split('|');return new Response(JSON.stringify({entities:Object.fromEntries(ids.map(i=>[i,ENT[i]||{id:i,missing:''}]))}));}}
  if(/tr\.wikipedia\.org\/api\/rest_v1\/page\/summary\/Arda/.test(u))return new Response(JSON.stringify({extract:'Arda Güler, Real Madrid ve Türkiye millî takımında oynayan futbolcudur. '.repeat(3),content_urls:{mobile:{page:'https://tr.m.wikipedia.org/wiki/Arda_G%C3%BCler'}}}));
  if(/tr\.wikipedia\.org\/api\/rest_v1\/page\/summary/.test(u))return new Response(JSON.stringify({extract:'Halil Umut Meler Türk futbol hakemidir.',content_urls:{mobile:{page:'https://tr.m.wikipedia.org/wiki/Halil_Umut_Meler'}}}));
  return new Response('{}',{status:404});};
const w=await import(f);const out={};
out.search=(await w.wikidataRefereeSearch('meler')).map(x=>[x.qid,x.name,x.country,x.born]);
const p=await w.wikidataRefereeProfile('Q1','');
out.profile={ok:p.available,born:p.born,country:p.country,t:p.tournaments,about:!!p.about,height:p.heightCm,birthPlace:p.birthPlace};
out.notReferee=(await w.wikidataRefereeProfile('Q2','')).available;
out.ambiguous=(await w.wikidataRefereeProfile('','Ali Yılmaz')).available;
out.byName=(await w.wikidataRefereeProfile('','Halil Umut Meler')).qid||null;
const pb=await w.wikidataPlayerBio('Arda Güler','2005-02-25');
out.awards=pb.awards;out.clubs=pb.clubs;
out.playerBio={m:pb.matched,qid:pb.qid,bp:pb.birthPlace,h:pb.heightCm,lang:pb.aboutLang,by:pb.verifiedBy};
out.playerWrongBirth=(await w.wikidataPlayerBio('Arda Güler','2001-01-01')).matched;
out.playerNoBirthAmbiguous=(await w.wikidataPlayerBio('Arda Güler','')).matched;
out.refereeAsPlayer=(await w.wikidataPlayerBio('Halil Umut Meler','1986-08-01')).matched;
out.noAF=!seen.some(u=>/api-sports|api-football/.test(u));
console.log(JSON.stringify(out));
