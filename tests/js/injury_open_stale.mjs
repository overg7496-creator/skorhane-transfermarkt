// 20 Ara gece doğrulaması: /sidelined bitişsiz eski kayıtlar "Devam ediyor" görünmesin. Sahte KV (simülasyon; canlı test değildir).
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
const injBlock = src.slice(src.indexOf('const INJ_STATE_KEY'), src.indexOf('async function apiFootballPaged('));
const pitchNorm = v => String(v || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ı/g, 'i').replace(/[^a-z0-9]+/g, ' ').trim();
const M = new Function('pitchNorm', 'pitchTeamNameMatches', 'apiFootballJSON', 'afUtcDay', 'apiFootballKey',
  injBlock + ';return {injMergeSidelined,injMergeCurrent,injPublicRecords,injuryLookup,injNameKey,injIstDay};')(pitchNorm, (a, b) => pitchNorm(a) === pitchNorm(b), async () => ({}), () => '2026-12-20', () => 'k');
const today = '2026-12-20';
// A. Ochoa (Malaga) canlı KV kaydındaki biçim
const rec = { id: '444451', name: 'A. Ochoa', team: 'Malaga', records: [] };
M.injMergeSidelined(rec, [
  { type: 'Jumpers Knee', start: '2026-08-20' },              // 122 gün, bitişsiz → bilinmiyor
  { type: 'Foot Injury', start: '2025-04-15' },               // 20 ay, bitişsiz → bilinmiyor
  { type: 'Foot Injury', start: '2025-04-11', end: '2025-04-13' }, // tamamlandı
  { type: 'Hamstring', start: '2026-12-01' },                 // 19 gün, bitişsiz → devam ediyor
  { type: 'Ankle Injury', start: '2026-11-01', end: '2027-01-05' } // bitiş gelecekte → devam ediyor
], today);
const st = k => (rec.records.find(r => r.key === k) || {}).status;
const out = { merged: { jk: st('sl:2026-08-20:' + 'jumpers knee'), foot: st('sl:2025-04-15:foot'), footDone: st('sl:2025-04-11:foot'), ham: st('sl:2026-12-01:hamstring'), ankle: st('sl:2026-11-01:ankle') } };
out.keys = rec.records.map(r => r.key);
// KV'de eski sürümün "active" yazdığı kayıtlar okuma anında düzeltilir (KV yazması gerekmez)
const legacy = [{ key: 'sl:2025-04-15:foot', reason: 'Foot Injury', start: '2025-04-15', status: 'active', source: 'sidelined' },
  { key: 'cur:knee:2026-03-01', reason: 'Knee Injury', start: '2026-03-01', status: 'active', source: 'injuries' },
  { key: 'sl:2026-12-10:hamstring', reason: 'Hamstring', start: '2026-12-10', status: 'active', source: 'sidelined' }];
const pub = M.injPublicRecords(legacy, today);
out.pub = pub.map(r => [r.status, r.statusNote || '']);
out.legacyUntouched = legacy[0].status === 'active';
// Eski bitişsiz "Foot Injury" kaydı yeni eksik bildirimini yutmamalı → yeni güncel kayıt açılır
const rec2 = { id: '9', name: 'X', team: 'Y', records: [{ ...legacy[0] }] };
const changed = M.injMergeCurrent(rec2, { player: { id: 9, name: 'X', reason: 'Foot Injury', type: 'Missing Fixture' }, team: { id: 1, name: 'Y' }, fixture: { date: '2026-12-21T18:00:00Z' } }, today);
out.newCurrent = { changed, keys: rec2.records.map(r => r.key + ':' + r.status) };
// Yakın tarihli bitişsiz aktif kayıt ise aynı sakatlık sayılır (yeni kayıt açılmaz)
const rec3 = { id: '9', name: 'X', team: 'Y', teamId: '1', records: [{ ...legacy[2] }] };
M.injMergeCurrent(rec3, { player: { id: 9, name: 'X', reason: 'Hamstring', type: 'Missing Fixture' }, team: { id: 1, name: 'Y' }, fixture: { date: '2026-12-21T18:00:00Z' } }, today);
out.recentKept = rec3.records.length;
console.log(JSON.stringify(out));
