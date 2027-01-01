// Menüdeki favori oyuncuların kulübü (1 Oca 2027): oyuncu veritabanından tek sorgu; kayıtta olmayan en çok dört oyuncu aramadan, yalnız adı birebir tutarsa.
// Kullanım: node fav_clubs.mjs SkorHane-Worker.js → JSON
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { pathToFileURL } from 'node:url';
let src = readFileSync(process.argv[2], 'utf8');
for (const [a, b] of [['async function profileDbRows(', 'async function profileDbRowsReal('], ['async function searchAll(', 'async function searchAllReal(']]) { if (src.split(a).length !== 2) throw new Error(a); src = src.replace(a, b); }
const f = join(mkdtempSync(join(tmpdir(), 'fav-')), 'w.mjs');
writeFileSync(f, src + '\nconst T = globalThis.__T;\nasync function profileDbRows(env, q) { T.db.push(q); if (T.dbErr) throw new Error("veritabanı"); return T.rows; }\nasync function searchAll(env, term) { T.ask.push(term); if (T.srErr) throw new Error("arama"); return { items: T.items[term] || [] }; }\nexport { favClubs };\n');
const run = async o => { const T = globalThis.__T; Object.assign(T, { db: [], ask: [], rows: [], items: {}, dbErr: false, srErr: false }, o); const m = await W.favClubs({}); return { clubs: Object.fromEntries(m), db: T.db, ask: T.ask }; };
globalThis.__T = {}; const W = await import(pathToFileURL(f).href), rows = [[148455, 'Trabzonspor'], [401923, 'Galatasaray'], [532826, 'Fenerbahçe'], ['357498', 'Beşiktaş'], [342229, 'Real Madrid'], [937958, 'FC Barcelona'], [132098, 'Bayern Münih'], [418560, 'Manchester City'], [999, 'Yabancı Kayıt']].map(([tm_id, team_name]) => ({ tm_id, team_name }));
const out = {};
out.full = await run({ rows, items: { 'Cristiano Ronaldo': [{ name: 'Cristiano Ronaldo Jr.', team: 'Genç Takım' }, { name: 'Cristiano Ronaldo', team: 'Al-Nassr' }], 'Lionel Messi': [{ name: 'Lionel Messi', team: '' }, { name: 'Lionel Mesi', team: 'Yanlış Kulüp' }] } });
out.noDb = await run({ dbErr: true, items: { 'Victor Osimhen': [{ name: 'Victor Osimhen', team: 'Galatasaray' }] } });
out.allDown = await run({ dbErr: true, srErr: true });
console.log(JSON.stringify(out)); process.exit(0);
