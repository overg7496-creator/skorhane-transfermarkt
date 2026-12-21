// Madde 6 (21 Ara): PitchAPI kaydı katalogdaki lig adı/ülke/numarayla döner; diğer liglerde kaynak adı korunur.
import fs from 'fs'; import path from 'path'; import os from 'os';
const f = path.join(os.tmpdir(), 'w_n6_' + process.pid + '.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { pitchAppFixture as __p, fixturesListTtl as __ttl };\n');
const w = await import(f); fs.unlinkSync(f);
const item = (o = {}) => ({ id: 'm_1', time_utc: '2026-12-21T17:00:00Z', status: 'live', minute: 67, home_team: { id: 't1', name: 'Manisa' }, away_team: { id: 't2', name: 'Sarıyer' }, score_home: 3, score_away: 2, league: { name: '1. Lig' }, ...o });
const live = w.__p(item(), 'tur.2', '1. Lig', '2026/2027');
const row = (short) => [{ ...live, fixture: { ...live.fixture, status: { short } } }];
console.log(JSON.stringify({ live, ksa: w.__p(item({ league: { name: '1. Lig' } }), 'ksa.2', 'x', 2026).league, none: w.__p(item({ league: { name: 'Foo' } }), 'zzz.9', 'x', 2026).league,
  ttlLive: w.__ttl(row('2H'), '2026-12-21', '2026-12-21', false) }));
