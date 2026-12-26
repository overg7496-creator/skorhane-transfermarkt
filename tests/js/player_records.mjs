// Oyuncu kayıtları (26 Ara): arşivdeki ham transfer kaydı ile veritabanı satırı aynı sonucu verir (canlıda arşiv oyuncularının transfer tarihi,
// türü ve bedeli kayboluyordu); iki yazımla kayıtlı sezon satırı tamamlanır; maddedeki lig adı bağlantısından doğru ülkenin ligine bağlanır.
// Çalıştırma: node player_records.mjs <SkorHane-Worker.js> → son satırda JSON. Ağ kullanılmaz.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'skr-pr-')), 'w.mjs'); fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { playerFull, plDivision };\n');
globalThis.fetch = async u => { throw new Error('ağ yok: ' + String(u).slice(0, 80)); };
const M = await import(pathToFileURL(f).href), out = {}, c = (id, name) => ({ id, name });
const full = b => M.playerFull({}, '', 'Deneme', '1', '', '', 'all', '', '', '', '', '', '', '', '', '', null, { player: { tm_id: '1', name: 'Deneme', profile_payload: { id: '1', name: 'Deneme' } }, season_stats: [], transfers: [], ...b }, true);
const raw = [
  { id: '6', date: '2027-06-30', clubFrom: c('306', 'SC Heerenveen'), clubTo: c('324', 'Pogon Szczecin'), season: '26/27', transferType: 'endOfLoan', upcoming: true },
  { id: '1', date: '2025-09-18', clubFrom: c('515', 'Without Club'), clubTo: c('324', 'Pogon Szczecin'), season: '25/26', transferType: 'transfer', contractUntil: '2028-06-30' },
  { id: '2', date: '2025-07-01', clubFrom: c('306', 'SC Heerenveen'), clubTo: c('515', 'Without Club'), season: '25/26', transferType: 'transfer' },
  { id: '3', date: '2022-07-19', clubFrom: c('1056', 'Örebro SK'), clubTo: c('306', 'SC Heerenveen'), season: '22/23', transferType: 'loan', contractUntil: '2023-06-30', fee: 500000 },
  { id: '4', clubFrom: c('9', 'Tarihsiz A'), clubTo: c('1056', 'Örebro SK'), season: '20/21', transferType: 'freeTransfer' },
  { id: '5', date: '2018-01-01', clubFrom: c('40593', 'Malmö FF U17'), clubTo: c('7917', 'Malmö FF U19'), season: '17/18', transferType: 'internal' }];
const db = raw.map(x => ({ transfer_date: x.date || null, from_club: x.clubFrom.name, to_club: x.clubTo.name, transfer_type: x.transferType, fee_text: x.fee ? String(x.fee) : null, fee_eur: x.fee ?? null, payload: x }));
const show = o => o.transfers.map(x => [x.date || '', x.from, x.to, x.kind, x.fee || '', x.season || '', x.until || '', x.inner ? 1 : 0]);
out.raw = show(await full({ transfers: raw })); out.db = show(await full({ transfers: db }));
// İki yazım ("2026" ve "2026/27"): maç sayısı aynıysa boş alanlar öbür satırdan tamamlanır, sayılar toplanmaz; kulüp adı kimlikten bulunur.
const row = (s, x) => ({ season_id: s, competition_id: 'SA1', competition_name: 'Betway Premiership', club_id: '6945', club_name: 'Kulüp #6945', appearances: 12, goals: 3, assists: null, starts: null, minutes: null, yellow_cards: 1, red_cards: 0, ...x });
const pick = o => o.seasons.map(r => [r['Sezon'], r['Takım'], r['Maç'], r['Gol'], r['Asist'], r['İlk 11'], r['Toplam Dakika']]);
out.twin = pick(await full({ season_stats: [row('2026', { starts: 11, minutes: 980, assists: 2, club_name: 'Orlando Pirates' }), row('2026/27', {})] }));
out.newer = pick(await full({ season_stats: [row('2026', { appearances: 9, starts: 8, minutes: 700, club_name: 'Orlando Pirates' }), row('2026/27', { club_name: 'Orlando Pirates' })] }));   // yeni satır daha güncel: eskinin sayısı karışmaz
// Aynı adı taşıyan ligler: yalnız maddenin bağlantısı ülkeyi söyler
out.div = Object.fromEntries(['2026–27 Süper Lig', 'Süper Lig', '2018–19 Premier League', 'Serie A', '2025 Campeonato Brasileiro Série A', '2023–24 Serie A', 'Uruguayan Primera División', 'Chilean Primera División', 'Argentine Primera División', '2. Liga (Slovakia)', 'TFF Second League', 'TFF First League', '2. Bundesliga', '3. Liga', 'Primera División', 'Premier League', '2. Liga', 'Eerste Divisie', 'Regionalliga', 'Championnat National'].map(t => [t, M.plDivision(t)]));
console.log(JSON.stringify(out));
