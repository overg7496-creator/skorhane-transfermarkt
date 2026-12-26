// Teknik direktör ve oyuncu sayfalarının "Honours" bölümü: derece, yıl, rekor, ödül ve dönem ayrımı (gerçek sayfalardaki yazılışlar).
// Çalıştırma: node honours_roles.mjs <SkorHane-Worker.js> → son satırda JSON
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'hon-')), 'w.mjs'); fs.writeFileSync(file, fs.readFileSync(process.argv[2], 'utf8') + '\nexport { wikiHonoursParse, honourRoles };\n');
const { wikiHonoursParse, honourRoles } = await import(pathToFileURL(file).href), li = a => '<ul>' + a.map(x => '<li>' + x + '</li>').join('') + '</ul>', b = t => '<p><b>' + t + '</b></p>', h = (n, t) => '<h' + n + '>' + t + '</h' + n + '>';
const show = gs => gs.map(g => [g.role, g.group, g.individual, ...g.items.map(x => [x.title, x.place || '', x.years.join(','), x.note || ''].join('|'))]);
const out = {};
// Emre Belözoğlu: ikincilik, üçüncülük, yarı final ve yılı başta yazan satır; "FIFA 100" adın kendisidir
out.emre = show(wikiHonoursParse(h(3, 'Player') + b('İstanbul Başakşehir') + li(['Turkish Cup runner-up: 2016–17', 'Süper Lig runner-up: 2016–17, 2018–19; third place 2015–16, 2017–18']) + b('Turkey') + li(['2002 FIFA World Cup third place', 'UEFA Euro semi-finalist: 2008']) + b('Individual') + li(['FIFA 100', "Pirata d'Oro (Inter Milan Player of the Year): 2002–03"]) + b('Orders') + li(['Turkish State Medal of Distinguished Service: 2002']) + h(3, 'Manager') + b('İstanbul Başakşehir') + li(['Turkish Cup runner-up: 2022–23'])));
// Şenol Güneş: ödüller takım kupası değildir
out.gunes = show(wikiHonoursParse(h(3, 'Manager') + b('Turkey') + li(['FIFA World Cup third place: 2002']) + b('Awards and achievements') + li(['UEFA Team of the Year: 2002', "IFFHS's third best national team coach of the world: 2002", '2002 Turkish State Medal of Distinguished Service'])));
// Zinedine Zidane: başlıksız rekor cümleleri
out.zidane = show(wikiHonoursParse(h(3, 'Manager') + b('Real Madrid') + li(['La Liga: 2016–17, 2019–20', 'UEFA Champions League: 2015–16, 2016–17, 2017–18']) + h(4, 'Records') + li(['Longest unbeaten run in Real Madrid history: 40 games']) + h(3, 'Player') + li(['Most red cards received in FIFA World Cup matches: 2 (shared with Rigobert Song)', 'First manager to reach three consecutive UEFA Champions League finals since Marcello Lippi: 2015–16, 2016–17, 2017–18', 'Most Valuable Player of the Season: 1998', 'First Division: 1991'])));
// "Player honours / Managerial honours" başlıkları ve sayısı yazan adlar
out.kocaman = show(wikiHonoursParse(h(3, 'Player honours') + li(['Turkish Cup (2): 1987–88, 1988–89']) + h(3, 'Managerial honours') + li(['Turkish Cup 2016–17 and 2017', 'Süper Kupa (1)'])));
out.diger = show(wikiHonoursParse(b('Turkey national under-17 football team') + li(['2005 FIFA U-17 World Championship: Fourth place']) + b('Mainz 05') + li(['2. Bundesliga third-place promotion: 2003–04']) + b('Individual') + li(["The Best FIFA Men's Coach (2nd Place): 2017", "Football Extravaganza's League of Legends (2011)", 'UEFA Cup Winners\' Cup top scorer: 1997'])));
// Dönemi ayrılmamış sayfa: yıllar ve kulüpler
const card = { career: [{ club: 'Galatasaray', from: 2009, to: 2009, role: '' }, { club: 'Gençlerbirliği', from: 2007, to: 2008, role: '' }, { club: 'Galatasaray', from: 2005, to: 2007, role: 'Yardımcı antrenör' }], playing: [{ club: 'Galatasaray', from: 1987, to: 2005 }], national: [{ team: 'Türkiye', from: 1990, to: 2005 }] };
out.korkmaz = show(honourRoles(wikiHonoursParse(b('Galatasaray') + li(['Süper Lig: 1987–88, 2001–02', 'Turkish Super Cup: 2008', 'UEFA Super Cup: 2000']) + b('Turkey') + li(['FIFA World Cup third-place: 2002']) + b('Order') + li(['Turkish State Medal of Distinguished Service'])), card));
out.kis = show(honourRoles([{ role: 'unknown', group: 'Porto', individual: false, items: [{ title: 'UEFA Cup', years: ['2004–05', '2003–04', '1999–2000'] }] }], { career: [{ club: 'Porto', from: 2005, to: 2006 }], playing: [{ club: 'Benfica', from: 1990, to: 2002 }], national: [] }));
console.log(JSON.stringify(out));
