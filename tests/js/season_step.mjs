// Görev 14: arka plan sezon toplamı adımı. Yeni maç yazılan lig önce, sonra sırayla tüm ligler; R2 adayları yalnız ilgili lig
// klasöründen; veritabanı hatası durumu bozmaz. Veritabanı ve R2 sahte (simülasyon) — gerçek canlı test değildir.
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
function grab(name) {
  const i = src.indexOf(name); if (i < 0) throw new Error('yok: ' + name);
  let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } }
  return src.slice(i, k + 1);
}
const mapLine = src.slice(src.indexOf('const PITCH_TO_R2_ARCHIVE'), src.indexOf('\n', src.indexOf('const PITCH_TO_R2_ARCHIVE')));
const calls = [];
let failNext = false;
const ctx = {
  pitchCronLeagueCodes: () => ['tur.1', 'eng.1', 'aus.1', 'ger.1'],
  r2ArchivePlayerMap: async () => ({ '111': [{ l: 'AUS1', n: 'A Player', cn: 'Sydney FC' }], '222': [{ l: 'DK1', n: 'B Player', cn: 'FC Kobenhavn' }], '333': [{ l: 'AUS1', n: '', cn: 'X' }] }),
  profileDbRpc: async (env, fn, args) => { calls.push({ fn, code: args.p_code, year: args.p_year, extra: args.p_extra }); if (failNext) { failNext = false; throw new Error('HTTP 500'); } return { code: args.p_code, linked: 3 }; },
  monSafeText: (x) => String(x).slice(0, 160)
};
const body = mapLine + '\n' + grab('async function pitchSeasonStatsStep(') + ';return pitchSeasonStatsStep;';
const step = new Function(...Object.keys(ctx), body)(...Object.values(ctx));
const state = { leagues: { 'tur.1': { year: 2026 }, 'eng.1': { year: 2026 }, 'aus.1': { year: 2026 }, 'ger.1': {} } };
// 1) yeni maç yazılan lig (eng.1) önce
state.seasonStats = { i: 0, dirty: ['eng.1'], done: {} };
await step({}, state);
// 2) sonra sırayla: tur.1, aus.1 (ger.1'in sezon yılı bilinmiyor → atlanır)
await step({}, state); await step({}, state);
// 3) hepsi son 30 dk içinde hesaplandı → yeni iş yok
const idle = await step({}, state);
// 4) veritabanı hatası: durum kaydedilir, lig "yapıldı" sayılmaz
state.seasonStats.dirty = ['tur.1']; const before = state.seasonStats.done['tur.1']; failNext = true; await step({}, state);
const aus = calls.find(c => c.code === 'aus.1');
console.log(JSON.stringify({
  order: calls.slice(0, 3).map(c => c.code),
  skipsUnknownYear: !calls.some(c => c.code === 'ger.1'),
  idleWhenFresh: idle === null && calls.length === 4,
  r2OnlyFromLeagueFolder: !!aus && aus.extra.length === 1 && aus.extra[0].tm_id === '111' && aus.extra[0].club === 'Sydney FC',
  noR2ForUnmappedLeague: calls.filter(c => c.code !== 'aus.1').every(c => c.extra.length === 0),
  errorRecorded: /tur\.1: HTTP 500/.test(state.seasonStats.lastError || ''),
  errorKeepsDoneTime: state.seasonStats.done['tur.1'] === before
}));
