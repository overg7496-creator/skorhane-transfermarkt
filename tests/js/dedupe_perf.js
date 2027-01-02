// Ekran denetimi (19 Ara): ana sayfa dedupe() 560 maçlık gerçek günde 848 ms sürüyordu (takım adı normalleştirmesi her ikili
// karşılaştırmada yeniden yapılıyordu). Bellekli sürümün sonucu, eski (belleksiz) karşılaştırma fonksiyonlarıyla BİREBİR aynı olmalı.
// Veri: 19 Aralık 2026'nın gerçek fikstür listesi (ESPN parçaları + SportScore, 652 satır; yalnız dedupe'un kullandığı alanlar).
const {chromium}=require('playwright');const fs=require('fs'),zlib=require('zlib'),path=require('path');
(async()=>{
  const rows=JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(__dirname,'..','fixtures','fixtures_day_2026-12-19.json.gz'))).toString());
  const b=await chromium.launch();const pg=await b.newPage({viewport:{width:390,height:844}});await pg.route(/^https?:\/\//,r=>r.abort());
  const errors=[];pg.on('pageerror',e=>errors.push(String(e.message).slice(0,150)));
  await pg.goto('file://'+process.argv[2]);await pg.waitForTimeout(500);
  const out=await pg.evaluate(input=>{
    const clone=()=>JSON.parse(JSON.stringify(input));
    const sig=list=>list.map(m=>[m.fixture.id,m.fixture.status&&m.fixture.status.short,m.teams.home.name,m.teams.away.name,m.goals&&m.goals.home,m.goals&&m.goals.away].join('|'));
    let t=performance.now();const fast=dedupe(clone());let fastMs=performance.now()-t;
    for(let i=0;i<3;i++){const list=clone();TEAM_ALIAS_MEMO.clear();t=performance.now();dedupe(list);fastMs=Math.min(fastMs,performance.now()-t);} // paylaşılan CI makinesindeki tek takılma ölçümü bozmasın: soğuk bellekle dört denemenin en iyisi
    const once=dedupe(fast.map(m=>JSON.parse(JSON.stringify(m))));t=performance.now();dedupe(fast);const secondMs=performance.now()-t;
    // Eski (belleksiz) karşılaştırma: 19 Aralık öncesi gövde, ham normalleştirme ile.
    const teamTokens=k=>String(k||'').split(' ').filter(Boolean);
    const refSame=(a,b)=>{const x=teamAliasKeyRaw(a),y=teamAliasKeyRaw(b);if(!x||!y)return false;if(x===y)return true;const reserve=/\b(women|u\d{2}|ii|iii|b|castilla|reserves?|youth|academy|jong|primavera|amateur)\b/;if(reserve.test(x)!==reserve.test(y))return false;if(Math.min(x.length,y.length)>=6&&(x.includes(y)||y.includes(x)))return true;const ta=teamTokens(x),tb=teamTokens(y);if(ta.length!==tb.length||ta.length<1)return false;return ta.every(t=>tokenPartner(t,tb))&&tb.every(t=>tokenPartner(t,ta));};
    const refShare=(a,b)=>{const ta=teamTokens(teamAliasKeyRaw(a)),tb=teamTokens(teamAliasKeyRaw(b));return ta.some(t=>t.length>=4&&tokenPartner(t,tb))};
    const keepSame=sameTeamName,keepShare=shareTeamToken;sameTeamName=refSame;shareTeamToken=refShare;
    t=performance.now();const ref=dedupe(clone());const refMs=performance.now()-t;
    sameTeamName=keepSame;shareTeamToken=keepShare;
    // Takım adı eşleşme kararları da tek tek aynı olmalı (örnek çiftler).
    const names=[...new Set(input.flatMap(m=>[m.teams.home.name,m.teams.away.name]))].slice(0,160);let pairDiff=0;
    for(const a of names)for(const c of names){if(keepSame(a,c)!==refSame(a,c)||keepShare(a,c)!==refShare(a,c))pairDiff++;}
    return {input:input.length,out:fast.length,identical:JSON.stringify(sig(fast))===JSON.stringify(sig(ref)),stable:JSON.stringify(sig(once))===JSON.stringify(sig(fast)),pairDiff,fastMs:Math.round(fastMs),secondMs:Math.round(secondMs),refMs:Math.round(refMs)};
  },rows);
  out.errors=errors;console.log(JSON.stringify(out));await b.close();
})();
