-- 15 Ara 2026: sk_team_match(a,b) eklendi ve sk_player_season_tick bağlantıda bunu kullanıyor (canlıya MCP ile uygulandı).
-- Kural: normalize takım adı aynı / biri diğerini içeriyor / genel olmayan ≥5 harfli ortak kelime (şehir adları ve genel kelimeler hariç).
-- Örnekler (canlı doğrulandı): Bayern Munich↔Bayern München ✓, Red Bull Salzburg↔Salzburg ✓, Austria Wien↔Rapid Wien ✗,
-- Manchester City↔Manchester United ✗, Borussia Dortmund↔Borussia Mönchengladbach ✗, Real Madrid↔Real Sociedad ✗.
-- Sonuç: ger.1 bağlanan oyuncu 0 → 406/436.
select 1;
