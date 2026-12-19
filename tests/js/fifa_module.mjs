// Madde 27 (19 Ara): tam FIFA sıralaması Wikipedia veri modülünden. Modül metni yapay (biçim gerçek modülden: data.updated,
// data.previous, data.rankings {"Ad", sıra, hareket, puan}, data.alias {"KOD","Ad"}). Ağ sahte; canlı test değildir.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-fifa-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { fifaModuleParse, fifaRankFor, fifaRankingFull, MEM };\n');
const names = ['Spain', 'Argentina', 'Türkiye', 'USA', "Côte d'Ivoire"];
const rows = [];
for (let i = 1; i <= 180; i++) rows.push('  {  "' + (names[i - 1] || 'Team' + i) + '", ' + i + ', ' + (i === 3 ? -2 : i === 4 ? 1 : 0) + ', ' + (2000 - i).toFixed(2) + ' },');
const mod = (r) => "local data = {}\ndata.updated  = { \tday = 25, \tmonth = 'November',  year =2026 }\ndata.previous = { \tday = 7, \tmonth = 'October',  year =2026 }\ndata.next     = { \tday = 31, \tmonth = 'March',  year =2027 }\ndata.rankings = {\n" + r.join('\n') + "\n}\ndata.alias = { \n  { \"TUR\",  \"Türkiye\" },\n  { \"TUR\",  \"Turkey\" },\n  { \"USA\",  \"USA\" },\n  { \"USA\",  \"United States\" },\n  { \"CIV\",  \"Côte d'Ivoire\" },\n  { \"CIV\",  \"Ivory Coast\" },\n  { \"ESP\",  \"Spain\" }\n}\nreturn data\n";
let body = mod(rows), calls = 0;
globalThis.fetch = async (u) => { calls++; if (/FIFA_World_Rankings&action=raw/.test(String(u))) return new Response(body); return new Response('{}', { status: 404 }); };
const w = await import(f);
const out = {};
const full = await w.fifaRankingFull();
out.full = { ok: full.available, count: full.count, asOf: full.asOf, previous: full.previous, next: full.next, trend: full.trendReliable, top: full.rows.slice(0, 4).map(r => [r.rank, r.team, r.change, r.points, r.code]) };
out.tr = await w.fifaRankFor('Turkey');
out.us = await w.fifaRankFor('United States');
out.civ = await w.fifaRankFor('Ivory Coast');
out.none = await w.fifaRankFor('Atlantis');
out.calls = calls;
// Çakışan hareket verisi: her takım aynı önceki sıraya düşüyorsa oklar gizlenir
const bad = rows.map((l, i) => l.replace(/, (-?\d+), ([\d.]+) \},$/, ', ' + (-i) + ', $2 },'));
out.badTrend = (() => { const d = w.fifaModuleParse(mod(bad)); return { trend: d.trendReliable, changes: [...new Set(d.rows.map(r => r.change))] }; })();
// Biçim bozuksa (az satır) hata: eski ilk-20 tablosuna düşülür
w.MEM.clear(); body = mod(rows.slice(0, 20));
out.short = await w.fifaRankingFull().then(() => 'ok', e => String(e.message).slice(0, 40));
console.log(JSON.stringify(out));
