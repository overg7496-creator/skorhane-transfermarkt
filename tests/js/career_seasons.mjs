// Kariyer sezonları (26 Ara): aktarılan kayıtta takvim yılı liglerinin sezon kimliği bir yıl geridedir; aynı kulübün lig ve kupa satırları çakışıp
// siliniyordu; U21 / B takımı satırları A takıma karışıyordu. Satırlar gerçek oyuncuların kaydından alınmıştır (kimlik, sayı); ağ kullanılmaz.
import fs from 'fs'; import os from 'os'; import path from 'path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'skr-cs-')), f = path.join(tmp, 'w.mjs');
fs.writeFileSync(f, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { tmPlayer, playerFull, mergeCareerRows, tmSeasonNamer, TM_CAL, resolveUnnamedCareerClubs };\n');
globalThis.fetch = async u => { throw new Error('ağ yok: ' + String(u).slice(0, 80)); };
const M = await import(f);
const rows = text => text.split(';').map(x => { const [y, comp, club, name, a, g] = x.split('~'); return { season_id: y + '/' + String((Number(y) + 1) % 100).padStart(2, '0'), competition_id: comp, competition_name: '', club_id: club, club_name: name, appearances: Number(a), goals: Number(g), assists: 0, starts: 0, minutes: Number(a) * 90, yellow_cards: 0, red_cards: 0 }; });
const run = async (text, transfers = []) => {
  const R = rows(text), out = await M.playerFull({}, '', 'Deneme', '1', '', '', 'all', '', '', '', '', '', '', '', '', '', null, { player: { tm_id: '1', name: 'Deneme', profile_payload: { id: '1', name: 'Deneme' } }, season_stats: R, transfers }, true);
  const S = out.seasons || [];
  return { rows: S.map(r => [r['Sezon'], r['Takım'], r['Maç'], r['Gol'], (r.comps || []).map(c => c.id + ' ' + c.m).sort().join(',')]),
    inApps: R.reduce((n, r) => n + r.appearances, 0), outApps: S.reduce((n, r) => n + r['Maç'], 0), inGoals: R.reduce((n, r) => n + r.goals, 0), outGoals: S.reduce((n, r) => n + r['Gol'], 0),
    even: S.every(r => (r.comps || []).reduce((n, c) => n + c.m, 0) === r['Maç'] && (r.comps || []).reduce((n, c) => n + c.g, 0) === r['Gol']) };
};
const out = {};
out.gozo = await run('2026~CGB~873~Crystal Palace~1~0;2026~EL~873~Crystal Palace~0~0;2026~GB1~873~Crystal Palace~3~0;2026~GB21~6945~Crystal Palace U21~2~1;2026~GBFL~6945~Crystal Palace U21~1~0;2025~MLS1~6643~Real Salt Lake City~16~6;2025~USMX~6643~Real Salt Lake City~0~0;2024~CCL~6643~Real Salt Lake City~2~0;2024~MLS1~6643~Real Salt Lake City~25~4;2024~POUS~6643~Real Salt Lake City~1~0;2024~USMX~6643~Real Salt Lake City~3~0;2024~MNP3~45806~Real Monarchs SLC~1~0;2023~MLS1~6643~Real Salt Lake City~1~0;2023~MLSP~6643~Real Salt Lake City~1~0;2023~MNP3~45806~Real Monarchs SLC~16~5');
out.batalla = await run("2026~ES1~367~Rayo Vallecano~2~0;2025~UCOL~367~Rayo Vallecano~13~0;2025~ES1~367~Rayo Vallecano~34~0;2022~CS~1775~CA San Lorenzo de Almagro~10~0;2022~AR1N~1775~CA San Lorenzo de Almagro~22~0;2022~ARCA~1775~CA San Lorenzo de Almagro~5~0;2022~CDLP~1775~CA San Lorenzo de Almagro~14~0;2020~CLPD~11470~CD O'Higgins~9~0;2020~CH1C~11470~CD O'Higgins~4~0;2019~CLPD~11470~CD O'Higgins~33~0;2018~AR1N~11831~Club Atlético Tigre~10~0;2018~CS~20514~Unión La Calera~4~0;2018~CH1C~20514~Unión La Calera~5~0;2018~CLPD~20514~Unión La Calera~22~0;2017~AR1N~14554~Club Atlético Tucumán~13~0;2017~CLI~14554~Club Atlético Tucumán~5~0;2017~ARY3~14837~CA River Plate II~3~0;2017~AR1N~209~CA River Plate~3~0;2016~AR1N~209~CA River Plate~29~0;2016~CLI~209~CA River Plate~6~0;2016~SCAG~209~CA River Plate~1~0;2015~AR1N~209~CA River Plate~4~0;2015~ARCA~209~CA River Plate~6~0;2015~RECO~209~CA River Plate~2~0");
out.protesoni = await run('2021~CS~1234~CA Independiente~4~0;2021~CDLP~1234~CA Independiente~12~1;2020~AR1N~1234~CA Independiente~6~2;2019~AR1N~1234~CA Independiente~3~0;2019~CDCA~1234~CA Independiente~2~0;2019~CDLP~1234~CA Independiente~3~0;2019~CS~1234~CA Independiente~3~0;2018~AR1N~1234~CA Independiente~3~0;2018~ARCA~1234~CA Independiente~1~0;2017~SURU~1234~CA Independiente~1~0;2017~URU1~2619~Defensor Sporting Club~10~1;2017~CLI~2619~Defensor Sporting Club~6~3;2017~URUI~2619~Defensor Sporting Club~5~0;2016~URUE~2619~Defensor Sporting Club~10~1;2016~URUI~2619~Defensor Sporting Club~4~0;2016~URUC~2619~Defensor Sporting Club~8~1;2016~CS~2619~Defensor Sporting Club~1~0;2015~URUC~2619~Defensor Sporting Club~5~0');
out.mastantuono = await run('2025~ES1~418~Real Madrid~23~1;2025~CL~418~Real Madrid~8~1;2024~CLI~209~CA River Plate~6~2;2024~A1P1~209~CA River Plate~2~1;2024~ARG1~209~CA River Plate~10~3;2024~KLUB~209~CA River Plate~3~0;2024~ARCA~209~CA River Plate~1~1;2023~CLPI~14837~CA River Plate II~1~1;2023~AR1N~209~CA River Plate~24~1;2023~SCIN~209~CA River Plate~1~0');
out.malmo = await run('2025~SE1~496~Malmö FF~28~6;2025~SEC~496~Malmö FF~5~1;2025~EL~496~Malmö FF~8~2;2025~CLQ~496~Malmö FF~4~0;2024~SE1~496~Malmö FF~20~3');
out.flamengo = await run('2019~BRA1~614~CR Flamengo~30~10;2019~KLUB~614~CR Flamengo~2~1;2018~BRA1~614~CR Flamengo~33~12;2018~CLI~614~CR Flamengo~12~9;2018~BRCG~614~CR Flamengo~8~4;2024~FIC1~614~CR Flamengo~1~0;2024~BRA1~614~CR Flamengo~11~2');
out.tijuana = await run('2022~MEXA~6712~Club Tijuana~15~2;2022~USMX~6712~Club Tijuana~2~1;2023~MEXA~6712~Club Tijuana~14~1');
out.chile = await run('2016~CHLA~2433~Colo-Colo~13~1;2016~CHL1~2433~Colo-Colo~13~2;2016~CHIÜ~2433~Colo-Colo~14~3;2017~CLPD~2433~Colo-Colo~30~9;2011~CHLA~2433~Colo-Colo~17~2');
out.japan = await run('2024~JAP1~3957~Vissel Kobe~32~4;2025~J1YV~3957~Vissel Kobe~19~3;2026~JAP1~3957~Vissel Kobe~18~5;2024~ACLE~3957~Vissel Kobe~7~1;2020~AFCL~3957~Vissel Kobe~5~1;2020~JAP1~3957~Vissel Kobe~33~2');
// Aynı takvim yılı içinde iki MLS kulübü: son transfer edilen kulüp üstte.
out.order = await run('2025~MLS1~1~Austin FC~10~1;2025~MLS1~2~Nashville SC~12~2;2024~MLS1~1~Austin FC~30~3', [{ transfer_date: '2026-07-20', from_club: 'Austin FC', to_club: 'Nashville SC', payload: { date: '2026-07-20', clubFrom: { id: '1', name: 'Austin FC' }, clubTo: { id: '2', name: 'Nashville SC' } } }]);
// Kimliği olmayan eski satırlar adla birleşir ama U19 A takıma karışmaz.
out.byName = M.mergeCareerRows([[{ Sezon: '2020/21', 'Takım': 'Ajax', 'Maç': 3, Gol: 0 }, { Sezon: '2020/21', 'Takım': 'Ajax U19', 'Maç': 9, Gol: 7 }, { Sezon: '2020', 'Takım': 'Ajax', 'Maç': 1, Gol: 1 }, { Sezon: '2020/21', 'Takım': 'AFC Ajax', 'Maç': 3, Gol: 0, Asist: 2 }]]).map(r => [r.Sezon, r['Takım'], r['Maç'], r.Gol, r.Asist ?? null]);
out.table = { size: M.TM_CAL.size, bad: [...M.TM_CAL].filter(([k, l]) => !k || !l.length || l.some(([a, b, s]) => !(a >= 0 && b >= a && (s === 0 || s === 1)))).map(x => x[0]) };
// Adı kayıtta bulunmayan kulüpler: önce kendi transfer kayıtlarımız (tek okuma), sonra oyuncunun aynı dönemdeki tek kulübü; iki kulüp varsa tahmin yok. Transfermarkt'ın iç adresi hiç çağrılmaz.
{
  const asked = [], names = { 73900: 'Basaksehir FK U19' }, row = (Sezon, team, id, comp, m) => ({ Sezon, 'Takım': team, clubId: id, comps: [{ id: 'X', name: comp, m }] });
  globalThis.fetch = async u => { asked.push(decodeURIComponent(String(u))); return new Response(JSON.stringify(Object.entries(names).flatMap(([id, n]) => [{ a: id, b: n, c: '1', d: 'Başka Kulüp' }, { a: '2', b: 'Öteki', c: id, d: n }])), { status: 200, headers: { 'content-type': 'application/json' } }); };
  const list = [row('2025/26', 'Basaksehir FK', '6890', 'Süper Lig', 0), row('2025/26', 'Kulüp #73900', '73900', 'U19 Süper Lig', 29),
    row('2024/25', 'SL Benfica B', '9', 'Liga Portugal 2', 20), row('2024/25', 'Portugal U19', '8', 'Friendlies', 3), row('2024/25', 'Kulüp #41593', '41593', 'UEFA Youth League', 6),
    row('2023/24', 'Malmö FF', '496', 'Allsvenskan', 4), row('2024', 'Malmö FF', '496', 'Allsvenskan', 9), row('2023/24', 'Kulüp #41570', '41570', 'UEFA Youth League', 5),
    row('2022/23', 'FC Porto', '720', 'Liga Portugal', 2), row('2022/23', 'Rio Ave', '2425', 'Liga Portugal', 11), row('2022/23', 'Kulüp #41580', '41580', 'UEFA Youth League', 4),
    row('2021/22', 'FC Porto', '720', 'Liga Portugal', 2), row('2021/22', 'Kulüp #555', '555', 'Future Cup', 4), row('2026/27', 'Rio Ave', '2425', 'Liga Portugal', 1), row('2025/26', 'Kulüp #41571', '41571', 'UEFA Youth League', 1)];
  await M.resolveUnnamedCareerClubs({ PLAYER_PROFILE_SUPABASE_URL: 'https://db.test', PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY: 'x' }, list);
  out.unnamed = { names: list.filter(r => ['73900', '41593', '41570', '41580', '555', '41571'].includes(r.clubId)).map(r => r['Takım']), asked: asked.length, own: asked.every(u => /^https:\/\/db\.test\/rest\/v1\/tm_transfers\?select=a:payload->clubFrom->>id/.test(u) && /or=\(payload->clubFrom->>id\.in\.\([\d,]+\),payload->clubTo->>id\.in\.\([\d,]+\)\)/.test(u)) };
  globalThis.fetch = async () => { throw new Error('ağ yok'); };
  const again = [row('2020/21', 'Ajax', '610', 'Eredivisie', 3), row('2020/21', 'Kulüp #777', '777', 'UEFA Youth League', 7)]; await M.resolveUnnamedCareerClubs({ PLAYER_PROFILE_SUPABASE_URL: 'https://db.test', PLAYER_PROFILE_SUPABASE_SERVICE_ROLE_KEY: 'x' }, again);
  out.unnamed.down = again.map(r => r['Takım']);
}
console.log(JSON.stringify(out));
