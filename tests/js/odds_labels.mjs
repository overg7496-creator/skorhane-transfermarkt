// Oran pazarları: "Çifte Şans" seçenekleri takım adından tanınır; kanıtlanamayan ya da yinelenen seçenek gösterilmez.
// Kullanım: node tests/js/odds_labels.mjs SkorHane-Worker.js → JSON
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { pathToFileURL } from 'node:url';
const f = join(mkdtempSync(join(tmpdir(), 'odds-')), 'w.mjs');
writeFileSync(f, readFileSync(process.argv[2], 'utf8') + '\nexport { altMarketsFromEvent };\n');
const { altMarketsFromEvent } = await import(pathToFileURL(f).href);
const dc = (home, away, rows, reversed = false) => altMarketsFromEvent({ home, away, books: [{ key: 'x', name: 'X', markets: [{ key: 'double_chance', period: 'game', main: true, outcomes: rows.map(([name, price]) => ({ name, side: null, price })) }] }] }, reversed).map(m => m.outcomes.map(o => o.label + ' ' + o.odd).join(' · '));
const out = {
  belge: dc('Manchester United', 'Nottingham Forest', [['Manchester United or Draw', 1.34], ['Nottingham Forest or Draw', 1.817], ['Manchester United or Nottingham Forest', 1.307]]),
  ters: dc('Nottingham Forest', 'Manchester United', [['Nottingham Forest or Draw', 1.817], ['Manchester United or Draw', 1.34], ['Nottingham Forest or Manchester United', 1.307]], true),
  rakamli: dc('1. FC Köln', 'Schalke 04', [['1. FC Köln or Draw', 1.5], ['Schalke 04 or Draw', 1.6], ['1. FC Köln or Schalke 04', 1.2]]),
  icice: dc('Inter', 'Inter Miami', [['Inter or Draw', 1.5], ['Inter Miami or Draw', 1.6], ['Inter or Inter Miami', 1.2]]),
  kod: dc('A', 'B', [['1X', 1.5], ['X2', 1.6], ['12', 1.2]]),
  belirsiz: dc('Arsenal', 'Chelsea', [['Option A', 1.5], ['Option B', 1.6], ['Option C', 1.2]]),
  eksik: dc('Arsenal', 'Chelsea', [['Arsenal or Draw', 1.5], ['Arsenal or Draw', 1.6], ['Chelsea or Draw', 1.2]]),
  uclu: altMarketsFromEvent({ home: 'A', away: 'B', books: [{ key: 'x', name: 'X', markets: [{ key: 'moneyline_3way', period: 'game', main: true, outcomes: [{ name: 'B', side: 'away', price: 3 }, { name: 'A', side: 'home', price: 2 }, { name: 'Draw', side: 'draw', price: 3.2 }] }] }] }, false).map(m => m.outcomes.map(o => o.label).join(' ')),
};
console.log(JSON.stringify(out));
