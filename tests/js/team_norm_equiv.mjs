// Madde 1.a: hızlandırılmış takım adı normalleştirmesi eskisiyle aynı sonucu verir; ikili tekilleştirme sonucu değişmez.
import fs from 'fs';
const src = fs.readFileSync(process.argv[2], 'utf8');
function grab(name) { const i = src.indexOf(name); if (i < 0) throw new Error('yok: ' + name); let d = 0, k = src.indexOf('{', src.indexOf(')', i)); for (;; k++) { if (src[k] == '{') d++; else if (src[k] == '}') { d--; if (!d) break; } } return src.slice(i, k + 1); }
const oldNorm = value => {
  if (value && typeof value === "object") value = value.name || value.short_name || value.display_name || value.title || "";
  return String(value || "").normalize("NFD").split("").filter(c => { const p = c.codePointAt(0); return p < 0x300 || p > 0x36f; }).join("").toLowerCase().replace(/[ıøđłßæœ]/g, c => ({ "ı": "i", "ø": "o", "đ": "d", "ł": "l", "ß": "ss", "æ": "ae", "œ": "oe" })[c]).replace(/[^a-z0-9]+/g, " ").trim();
};
const f = new Function(`const TEAM_VARIANTS_MEMO = new Map();\n${grab('function pitchTeamTextNorm(')}\n${grab('function pitchTeamNameVariants(')}\n${grab('function pitchTeamNameVariantsRaw(')}\n${grab('function pitchTeamNameMatches(')}\nreturn { pitchTeamTextNorm, pitchTeamNameVariants, pitchTeamNameMatches, TEAM_VARIANTS_MEMO };`)();
const names = ['Beşiktaş JK', 'Fenerbahçe', 'Galatasaray U19', 'Galatasaray', 'İstanbul Başakşehir', 'Çaykur Rizespor', 'Atlético Madrid', 'Bayern München', 'Bayern Munich', 'FC Bayern München', 'Borussia Mönchengladbach',
  'Moenchengladbach', 'TSG Hoffenheim', 'Hoffenheim', 'Sporting CP', 'Brøndby IF', 'Łódź', 'Æ Øre', 'Straße FC', 'Göztepe', 'Kasımpaşa', 'Dinamo București', 'Crvena Zvezda', 'Śląsk Wrocław', 'Ñublense', 'Ümraniyespor',
  'Ajax II', 'Real Madrid Castilla', 'FC Barcelona W', '', null, undefined, { name: 'Trabzonspor' }, { short_name: 'Şanlıurfa' }, 'A\u0301B\u0327', 'Café 1907', 'Inter 1908', 'Al-Hilal', 'Sønderjyske', 'Hertha BSC'];
const mismatch = names.filter(n => f.pitchTeamTextNorm(n) !== oldNorm(n)).map(String);
const pairs = [['Bayern München', 'Bayern Munich'], ['TSG Hoffenheim', 'Hoffenheim'], ['Galatasaray', 'Galatasaray U19'], ['Beşiktaş JK', 'Besiktas JK'], ['Fenerbahçe', 'Galatasaray'], ['Borussia Mönchengladbach', 'Borussia Moenchengladbach']];
const matches = pairs.map(([a, b]) => f.pitchTeamNameMatches(a, b));
f.pitchTeamNameMatches('Fenerbahçe', 'Fenerbahce'); const memo = f.TEAM_VARIANTS_MEMO.size;
const same = f.pitchTeamNameVariants('Fenerbahçe') === f.pitchTeamNameVariants('Fenerbahçe');
console.log(JSON.stringify({ checked: names.length, mismatch, matches, memo: memo > 0, same }));
