// Madde 31: sakatlık sistemi simülasyonu (sahte KV + sahte API-Football; gerçek canlı test değildir).
// Doğrulananlar: merkezi kota (diğer kullanımlar 60ın altına inemez, sakatlık 8'in altına inemez), değişiklik odaklı yazma,
// iyileşmede "completed", yeniden sakatlanmada yeni kayıt, mükerrer kayıt yok, boş yanıt mevcut veriyi silmez, isimle arama.
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
function grabFn(name) {
  const i = src.indexOf(name); if (i < 0) throw new Error('yok: ' + name);
  let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } }
  return src.slice(i, k + 1);
}
const startI = src.indexOf('const AF_RESERVE'), endI = src.indexOf('async function apiFootballJSON(');
const quotaBlock = src.slice(startI, endI);
const injStart = src.indexOf('const INJ_STATE_KEY'), injEnd = src.indexOf('async function apiFootballPaged(');
const injBlock = src.slice(injStart, injEnd);
const store = new Map(); let puts = 0;
const KV = { get: async (k, t) => store.has(k) ? JSON.parse(store.get(k)) : null, put: async (k, v) => { if (!k.startsWith('inj:day:')) puts++; store.set(k, v); } /* günün eksik listesi her gün yazılır; oyuncu kayıtları yalnız değişince */ };
let refuseDay = true, byDay = null, remaining = 60, rate429 = 0, calls = [], fixturesDay = [], injuriesResp = [], sidelinedResp = [];
const fetchFake = async (url) => {
  calls.push(url); if (rate429 > 0) { rate429--; return { ok: false, status: 429, headers: { get: () => null }, json: async () => ({}) }; } remaining--;
  const u = new URL(url); let body = { response: [] };
  if (u.pathname.endsWith('/fixtures')) body.response = fixturesDay;
  if (u.pathname.endsWith('/injuries')) body.response = byDay ? byDay[u.searchParams.get('date')] || [] : injuriesResp;
  if (refuseDay && u.pathname.endsWith('/injuries') && !u.searchParams.get('league') && !u.searchParams.get('ids')) body = { errors: { plan: 'Free plans do not have access to this request' }, response: [] };
  if (u.pathname.endsWith('/sidelined')) body.response = sidelinedResp;
  return { ok: true, status: 200, headers: { get: h => h === 'x-ratelimit-requests-remaining' ? String(remaining) : h === 'x-ratelimit-requests-limit' ? '100' : null }, json: async () => body };
};
const META = { 'tur.1': ['tur.1', 203, 'Süper Lig', 'Türkiye'], 'eng.1': ['eng.1', 39, 'Premier Lig', 'İngiltere'] };
const pitchNorm = v => String(v || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ı/g, 'i').replace(/[^a-z0-9]+/g, ' ').trim();
const pitchTeamNameMatches = (a, b) => pitchNorm(a) === pitchNorm(b);
const apiFootballKey = () => 'k';
const API_FOOTBALL_BASE = 'https://v3.football.api-sports.io';
const factory = new Function('fetch', 'META', 'pitchNorm', 'pitchTeamNameMatches', 'apiFootballKey', 'API_FOOTBALL_BASE', 'skTimeout', 'monSafeText',
  quotaBlock + grabFn('async function apiFootballJSON(') + injBlock + ';return {apiFootballJSON,injuryCronTick,injuryLookup,AF_Q,injKvGet};');
const M = factory(fetchFake, META, pitchNorm, pitchTeamNameMatches, apiFootballKey, API_FOOTBALL_BASE, () => undefined, v => String(v));
const env = { SKORHANE_KV: KV };
const out = {};
// 1) Kota (19 Ara: alt sınır 60): kalan 61de "diğer" kullanım 1 istek yapar (kalan 60 olur), sonra durur; sakatlık kullanımı devam eder.
remaining = 61; M.AF_Q.day = '';
// 19 Ara: sakatlık dışı kullanım kota ne olursa olsun hiç ağa çıkmaz (değişmez kural: API-Football yalnız sakatlık için).
const callsBefore = calls.length;
let otherBlocked = false, otherPolicy = false;
for (const path of ['/players', '/fixtures', '/fixtures/events', '/odds']) { try { await M.apiFootballJSON(env, path, { date: '2026-12-19' }); } catch (e) { otherBlocked = !!e.quota; otherPolicy = !!e.policy; } }
const otherNetworkCalls = calls.length - callsBefore;
const injuryAllowed = await M.apiFootballJSON(env, '/sidelined', { player: 1 }).then(() => true, () => false);
out.quota = { otherBlocked, injuryAllowed, persisted: !!store.get('af:quota:' + new Date().toISOString().slice(0, 10)) };
out.otherPolicy = { otherPolicy, otherNetworkCalls };
// 2) Cron: fikstürler → eksikler → geçmiş
remaining = 90; M.AF_Q.remaining = null; M.AF_Q.loadedAt = Date.now(); store.delete('af:quota:' + new Date().toISOString().slice(0, 10));
fixturesDay = [{ fixture: { id: 1001 }, league: { id: 203 }, teams: { home: { id: 645 }, away: { id: 611 } } }, { fixture: { id: 1002 }, league: { id: 999999 }, teams: { home: { id: 1 }, away: { id: 2 } } }];
injuriesResp = [
  { player: { id: 50, name: 'Victor Osimhen', type: 'Missing Fixture', reason: 'Knee Injury' }, team: { id: 645, name: 'Galatasaray' }, fixture: { id: 1001, date: '2026-12-20T17:00:00+03:00' } },
  { player: { id: 51, name: 'Mauro Icardi', type: 'Questionable', reason: 'Muscle Injury' }, team: { id: 645, name: 'Galatasaray' }, fixture: { id: 1001, date: '2026-12-20T17:00:00+03:00' } }];
sidelinedResp = [{ id: 50, sidelined: [{ type: 'Knee Injury', start: '2026-12-15', end: '2027-01-10' }, { type: 'Hamstring', start: '2025-03-01', end: '2025-03-20' }] }];
const r1 = await M.injuryCronTick(env); // fikstür (2 istek)
const r2 = await M.injuryCronTick(env); // eksikler (1) + eksikler kuyruğu boş → sidelined (1)
const r3 = await M.injuryCronTick(env); // bitti
const p50 = JSON.parse(store.get('inj:p:50')), p51 = JSON.parse(store.get('inj:p:51'));
out.cron = { r1, r2, r3, dayAsked: calls.filter(c => /injuries\?date=\d{4}-\d\d-\d\d&timezone/.test(c)).length, fixtureFilter: calls.filter(c => /injuries/.test(c) && !/injuries\?date=/.test(c)).every(c => /ids=1001(&|$)/.test(c)), p50: p50.records.map(r => [r.status, r.start, r.source]), p51: p51.records.map(r => [r.status, r.source]) };
// 3) Ertesi gün: aynı veriler → yazma yok (değişiklik odaklı)
const st = JSON.parse(store.get('inj:state:v1')); st.day = '2000-01-01'; store.set('inj:state:v1', JSON.stringify(st));
const before = puts;
sidelinedResp = [];
await M.injuryCronTick(env); await M.injuryCronTick(env); await M.injuryCronTick(env);
const stateWrites = 3;
out.noChangeWrites = puts - before - stateWrites; // yalnız durum kaydı yazılmalı (0 oyuncu yazması)
// 4) Iyileşme: Icardi artık listede değil ama takım başka eksik bildirdi → completed; boş yanıt silmez
const st2 = JSON.parse(store.get('inj:state:v1')); st2.day = '2000-01-02'; store.set('inj:state:v1', JSON.stringify(st2));
injuriesResp = [injuriesResp[0]];
await M.injuryCronTick(env); await M.injuryCronTick(env); await M.injuryCronTick(env);
out.recovered = JSON.parse(store.get('inj:p:51')).records.map(r => [r.status, r.end ? 'end' : '']);
const st3 = JSON.parse(store.get('inj:state:v1')); st3.day = '2000-01-03'; store.set('inj:state:v1', JSON.stringify(st3));
injuriesResp = [];
await M.injuryCronTick(env); await M.injuryCronTick(env);
out.emptyKeeps = JSON.parse(store.get('inj:p:50')).records.length;
// 5) Yeniden sakatlanma (aynı neden 30 gün sonra) → yeni kayıt
const st4 = JSON.parse(store.get('inj:state:v1')); st4.day = '2000-01-04'; store.set('inj:state:v1', JSON.stringify(st4));
injuriesResp = [{ player: { id: 51, name: 'Mauro Icardi', type: 'Missing Fixture', reason: 'Muscle Injury' }, team: { id: 645, name: 'Galatasaray' }, fixture: { id: 1001, date: '2027-02-20T17:00:00+03:00' } }, injuriesResp[0] || { player: { id: 50, name: 'Victor Osimhen', type: 'Missing Fixture', reason: 'Knee Injury' }, team: { id: 645, name: 'Galatasaray' }, fixture: { id: 1001, date: '2027-02-20T17:00:00+03:00' } }];
await M.injuryCronTick(env); await M.injuryCronTick(env);
const p51b = JSON.parse(store.get('inj:p:51'));
out.reinjury = p51b.records.map(r => [r.status, r.start]);
// 6) Arama
out.lookup = await M.injuryLookup(env, 'Victor Osimhen', 'Galatasaray').then(r => ({ matched: r.matched, n: r.records.length }));
out.lookupWrongTeam = await M.injuryLookup(env, 'Victor Osimhen', 'Fenerbahçe').then(r => r.matched);
// 7) Sağlayıcı sıfırlaması UTC 00:00'dan geç: "doldu" kaydı 46 dk önceyse sakatlık sistemi tek yoklama yapar; hak yükselince herkes açılır.
M.AF_Q.day=new Date().toISOString().slice(0,10);M.AF_Q.remaining=0;M.AF_Q.exhausted=true;M.AF_Q.at=Date.now()-46*60000;M.AF_Q.probeAt=0;M.AF_Q.loadedAt=Date.now();
const blockedOther=await M.apiFootballJSON(env,'/players',{}).then(()=>false,e=>!!e.quota);
remaining=96;
const probe=await M.apiFootballJSON(env,'/sidelined',{player:1}).then(()=>true,()=>false);
const otherAfterReset=await M.apiFootballJSON(env,'/players',{}).then(()=>true,()=>false);
M.AF_Q.remaining=0;M.AF_Q.exhausted=true;M.AF_Q.at=Date.now()-10*60000;
const tooSoon=await M.apiFootballJSON(env,'/sidelined',{player:1}).then(()=>false,e=>!!e.quota);
// Eski sürüm kaydı: exhausted alanı yok, kalan 0 → yine yoklama yapılabilmeli.
M.AF_Q.remaining=0;M.AF_Q.exhausted=false;M.AF_Q.at=Date.now()-50*60000;M.AF_Q.probeAt=0;remaining=90;
const legacyProbe=await M.apiFootballJSON(env,'/injuries',{ids:'1'}).then(()=>true,()=>false);
out.reset={blockedOther,probe,otherAfterReset,remainingAfter:95,tooSoon,legacyProbe};
// 8) Dakikalık sınır (429): hata sayılmaz, gün kapanmaz, 2 dk sonra devam.
M.AF_Q.remaining=80;M.AF_Q.exhausted=false;
const st5=JSON.parse(store.get('inj:state:v1'));st5.day='2000-01-05';store.set('inj:state:v1',JSON.stringify(st5));
rate429=1;await M.injuryCronTick(env);
const s5=JSON.parse(store.get('inj:state:v1'));
out.rate={phase:s5.phase,errorCount:s5.errorCount||0,retryInMin:Math.round((s5.retryAfter-Date.now())/60000)};
// 9) Lig+tarih modu: ücretsiz planda "ids" yok; maçı olan her öncelikli lig için tek istek.
const st6=JSON.parse(store.get('inj:state:v1'));st6.day='2000-01-06';store.set('inj:state:v1',JSON.stringify(st6));
fixturesDay=[{fixture:{id:2001},league:{id:203,season:2026},teams:{home:{id:645},away:{id:611}}},{fixture:{id:2002},league:{id:203,season:2026},teams:{home:{id:1},away:{id:2}}},{fixture:{id:2003},league:{id:39,season:2026},teams:{home:{id:3},away:{id:4}}}];
injuriesResp=[{player:{id:60,name:'H. Kane',type:'Missing Fixture',reason:'Ankle Injury'},team:{id:157,name:'Bayern München'},fixture:{id:2003,date:'2026-12-19T17:00:00+03:00'}}];calls.length=0;
for(let k=0;k<5;k++)await M.injuryCronTick(env);
// 10) Kısaltılmış ad: "H. Kane" kaydı tam adla ve takımla bulunur; takımsız ya da yanlış takımla bulunmaz.
out.abbr={full:await M.injuryLookup(env,'Harry Kane','Bayern München').then(r=>r.matched),noTeam:await M.injuryLookup(env,'Harry Kane','').then(r=>r.matched),wrongTeam:await M.injuryLookup(env,'Harry Kane','Galatasaray').then(r=>r.matched),otherInitial:await M.injuryLookup(env,'Tom Kane','Bayern München').then(r=>r.matched)};
out.league=calls.filter(c=>/injuries/.test(c)).map(c=>new URL(c).search);
// 11) Gün sorgusu: kaynak izin veriyorsa bugün + yarın iki istekle BÜTÜN liglerin eksiklerini verir; liste güne göre saklanır, öncelikli ligin oyuncusu kaydına işlenir, 6 saat geçmeden tekrar sorulmaz.
{ const ist = k => new Date(Date.now() + 3 * 36e5 + k * 864e5).toISOString().slice(0, 10), row = (id, name, tid, team, lid, fid, d, type = 'Missing Fixture') => ({ player: { id, name, type, reason: 'Knee Injury' }, team: { id: tid, name: team }, league: { id: lid, season: 2026 }, fixture: { id: fid, date: d + 'T19:00:00+03:00' } });
  refuseDay = false; store.delete('inj:state:v1'); M.AF_Q.remaining = 90; M.AF_Q.exhausted = false; remaining = 90; calls.length = 0; sidelinedResp = [];
  byDay = { [ist(0)]: [row(70, 'A Bir', 645, 'Galatasaray', 203, 3001, ist(0)), row(71, 'B İki', 9001, 'Küçük Kulüp', 999999, 3002, ist(0), 'Questionable')], [ist(1)]: [row(72, 'C Üç', 611, 'Fenerbahçe', 203, 3003, ist(1))] };
  const t = []; for (let k = 0; k < 4; k++) t.push(await M.injuryCronTick(env)); const s = JSON.parse(store.get('inj:state:v1')), d0 = JSON.parse(store.get('inj:day:' + ist(0))).t, d1 = JSON.parse(store.get('inj:day:' + ist(1))).t;
  out.day = { calls: t.map(x => x.calls || 0), injuries: calls.filter(c => /\/injuries/.test(c)).length, fixtures: calls.filter(c => /\/fixtures/.test(c)).length, mode: s.dateMode, d0: Object.fromEntries(Object.entries(d0).map(([k, v]) => [k, [v[0], v[1].map(x => x[1])]])), d1: Object.keys(d1), player: !!store.get('inj:p:70'), small: !!store.get('inj:p:71') }; }
console.log(JSON.stringify(out));
