// Madde 35-39: resmî kanal RSS akışı (kanal kimliği Wikidata P2397), kota/anahtar yok. Ağ sahte.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'skm-'));const f=path.join(tmp,'w.mjs');
fs.writeFileSync(f,fs.readFileSync(process.argv[2],'utf8')+'\nexport { mediaFeed };\n');
const CH='UCabcdefghijklmnopqrstuv';
const RSS=`<feed><author><name>Premier League</name></author><entry><yt:videoId>AAAAAAAAAAA</yt:videoId><title>Goals &amp; Highlights</title><published>2026-12-18T10:00:00+00:00</published></entry><entry><yt:videoId>BBBBBBBBBBB</yt:videoId><title>Matchweek</title><published>2026-12-19T10:00:00+00:00</published></entry></feed>`;
const seen=[];
globalThis.fetch=async(u)=>{u=String(u);seen.push(u);const url=new URL(u);
  if(url.hostname==='www.wikidata.org'){if(url.searchParams.get('sites'))return new Response(JSON.stringify({entities:{Q9448:{id:'Q9448'}}}));return new Response(JSON.stringify({entities:{Q9448:{id:'Q9448',claims:{P2397:[{mainsnak:{datavalue:{value:CH}}},{mainsnak:{datavalue:{value:'bad'}}}]}}}}));}
  if(url.hostname==='www.youtube.com')return new Response(RSS);
  return new Response('{}',{status:404});};
const w=await import(f);
const r=await w.mediaFeed('eng.1','');
console.log(JSON.stringify({ok:r.available,channels:r.channels,items:r.items.map(i=>[i.id,i.title,i.channel]),feedUrl:seen.some(u=>u==='https://www.youtube.com/feeds/videos.xml?channel_id='+CH),noKey:!seen.some(u=>/googleapis|key=/.test(u)),noMap:(await w.mediaFeed('zzz.9','')).available}));
