// Madde 43 (19 Ara canlı örnek): OddsPapi pazar adları Türkçe. Adlar Liverpool–Tottenham (19 Ara 2026) canlı yanıtındaki İngilizce
// katalog adlarıdır; oyuncu "ilk gol" pazarı takım pazarı sanılmaz. Ağ yok.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-mk-')); const f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { oddsPapiTurkishMarketName };\n');
globalThis.fetch = async () => new Response('{}', { status: 404 });
const w = await import(f);
const names = ['Anytime Goal Scorer', 'First Goal Scorer', 'First Goal', 'Bookings - 1X2', 'Bookings - Over Under Full Time', 'Corners - 1X2', 'First Corner Full Time',
  'Corners - Over Under Team 1', 'Corners - Over Under Team 2', 'Corners - Over Under Full Time', 'Shots - Over Under Team 1', 'Shots - Over Under Full Time',
  'Highest Scoring Half', 'Team 1 Highest Scoring Half', 'Team 2 To Win Both Halves', 'Team 1 To Win Either Halves', 'Full Time Result', 'Double Chance', 'Player Cards'];
console.log(JSON.stringify(Object.fromEntries(names.map(n => [n, w.oddsPapiTurkishMarketName({ marketName: n })]))));
