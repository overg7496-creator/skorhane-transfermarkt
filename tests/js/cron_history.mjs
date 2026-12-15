// Bölüm 8: cron iş geçmişi — her tik başlangıç/bitiş, aşama (ingest/season/storage_stop) ve sonuçla durum kaydında tutulur;
// en fazla 90 kayıt; hata kaydı; depolama durdurması. Veritabanı/PitchAPI sahte (simülasyon) — gerçek canlı test değildir.
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
function grab(name) {
  const i = src.indexOf(name); if (i < 0) throw new Error('yok: ' + name);
  let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } }
  return src.slice(i, k + 1);
}
let stored = null, dbBytes = 400e6, ingestFail = false, saves = 0, starts = 0;
const MON = { calls: 0 };
const ctx = {
  MON, PITCH_DB_STOP_BYTES: 460e6,
  pitchApiKey: () => 'k',
  persistGet: async () => (stored ? { body: JSON.parse(JSON.stringify(stored)) } : null),
  persistPut: async (env, key, value) => { if (String(key).startsWith('pitch:cron-start:')) { starts++; return; } saves++; stored = JSON.parse(JSON.stringify(value)); },
  pitchCronLeagueCodes: () => ['tur.1', 'eng.1'],
  pitchCronFillQueue: (queue, codes, i) => { const m = new Map(); const c = codes[(Number(i) || 0) % codes.length]; queue.push(c); m.set(c, (Number(i) || 0) + 1); return m; },
  profileDbRpc: async (env, fn) => (fn === 'sk_db_size' ? dbBytes : null),
  pitchCronSeasonYear: async () => 2026,
  pitchIngestLeague: async (env, code) => { MON.calls += 4; if (ingestFail) throw new Error('PitchAPI 503'); return { season: 2026, completed: 10, stored: 9, ingested: 1, remaining: 0, failed: 0, refreshed: 0 }; },
  pitchSeasonStatsStep: async (env, state) => ({ code: 'tur.1', linked: 5, players: 40, ms: 900 }),
  monSafeText: (x) => String(x).slice(0, 160)
};
const tick = new Function(...Object.keys(ctx), grab('async function pitchCronTick(') + ';return pitchCronTick;')(...Object.values(ctx));
await tick({});                 // tik 1 (tek): ingest + sezon
const t1 = { ...stored.history[0] };
ingestFail = true; await tick({}); // tik 2 (çift): ingest hatası, sezon adımı yok
const t2 = { ...stored.history[1] };
ingestFail = false;
for (let i = 0; i < 95; i++) await tick({});
const capped = stored.history.length === 60 && stored.history[59].tick === 97;
dbBytes = 470e6; stored.dbSizeAt = null; await tick({});
const last = stored.history[stored.history.length - 1];
console.log(JSON.stringify({
  tick1: t1.tick === 1 && t1.stage === 'season' && t1.ok === true && !!t1.startAt && !!t1.endAt && t1.ingest && t1.ingest.code === 'tur.1' && t1.season && t1.season.linked === 5,
  tick2: t2.tick === 2 && t2.stage === 'ingest' && t2.ok === false && /PitchAPI 503/.test(t2.error),
  capped,
  storageStop: last.stage === 'storage_stop' && last.ok === true && stored.storageStop != null,
  noOverlap: !stored.overlaps,
  startMarked: starts === 98, starts
}));
