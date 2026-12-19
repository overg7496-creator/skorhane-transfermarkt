# Madde 43 — Kanonik 50 bahis seçeneği (19 Aralık 2026)

Bu liste oran seçicinin (public/index.html `iddaaMarketCategories`) grup sekmelerine nasıl dağıldığını ve hangi ücretsiz
kaynağın bu pazarı verebildiğini gösterir. "Kaynak" sütunu kodda kullanılan istek parametrelerine göredir:

- **OP** = OddsPapi (ücretsiz plan, ayda 250 istek; pazar listesi sağlayıcının döndürdüğü kadardır, maça göre değişir)
- **DN** = Dino Markets (`markets=moneyline_3way,total,spread,both_teams_to_score,double_chance,draw_no_bet,corners_total,cards_total`)
- **TOA** = The Odds API (`markets=h2h,totals,spreads`)

Kaynakta olmayan pazar gösterilmez; boş grup sekmesi gizlenir ("Bu grupta pazar bu maç için yok."). Oranlar İddaa'nın kendi
oranı değildir; uluslararası kaynaklarda bu not ekranda yazar.

| # | Seçenek | Sekme | OP | DN | TOA |
|---|---|---|---|---|---|
| 1 | Maç Sonucu (1-X-2) | Maç Sonucu | maça göre | ✓ | ✓ |
| 2 | Çifte Şans (1X, 12, X2) | Maç Sonucu | maça göre | ✓ | — |
| 3 | Beraberlikte İade | Maç Sonucu | maça göre | ✓ | — |
| 4 | Kazanma Farkı | Maç Sonucu | maça göre | — | — |
| 5 | İki Yarıyı da Kazanır | Maç Sonucu | maça göre | — | — |
| 6 | Herhangi Bir Yarıyı Kazanır | Maç Sonucu | maça göre | — | — |
| 7 | Alt/Üst 0,5 | Gol | maça göre | ✓ (ana çizgi) | ✓ (ana çizgi) |
| 8 | Alt/Üst 1,5 | Gol | maça göre | ana çizgiyse | ana çizgiyse |
| 9 | Alt/Üst 2,5 | Gol | maça göre | ✓ | ✓ |
| 10 | Alt/Üst 3,5 | Gol | maça göre | ana çizgiyse | ana çizgiyse |
| 11 | Alt/Üst 4,5 | Gol | maça göre | ana çizgiyse | ana çizgiyse |
| 12 | Alt/Üst 5,5 | Gol | maça göre | — | — |
| 13 | Karşılıklı Gol (Var/Yok) | Gol | maça göre | ✓ | — |
| 14 | Toplam Gol Aralığı (0-1, 2-3, 4-5, 6+) | Gol | maça göre | — | — |
| 15 | Tek/Çift | Gol | maça göre | — | — |
| 16 | Ev Sahibi Alt/Üst 0,5 | Gol | maça göre | — | — |
| 17 | Ev Sahibi Alt/Üst 1,5 | Gol | maça göre | — | — |
| 18 | Deplasman Alt/Üst 0,5 | Gol | maça göre | — | — |
| 19 | Deplasman Alt/Üst 1,5 | Gol | maça göre | — | — |
| 20 | İlk Golü Atan Takım | Gol | maça göre | — | — |
| 21 | Ev Sahibi Gol Yemez | Gol | maça göre | — | — |
| 22 | Deplasman Gol Yemez | Gol | maça göre | — | — |
| 23 | Handikaplı Maç Sonucu (-1) | Handikap | maça göre | — | — |
| 24 | Handikaplı Maç Sonucu (+1) | Handikap | maça göre | — | — |
| 25 | Asya Handikap (ana çizgi) | Handikap | maça göre | ✓ (spread) | ✓ (spreads) |
| 26 | İlk Yarı Handikap | Handikap | maça göre | — | — |
| 27 | İlk Yarı Sonucu | Yarı | maça göre | — | — |
| 28 | İkinci Yarı Sonucu | Yarı | maça göre | — | — |
| 29 | İlk Yarı Alt/Üst 0,5 | Yarı | maça göre | — | — |
| 30 | İlk Yarı Alt/Üst 1,5 | Yarı | maça göre | — | — |
| 31 | İkinci Yarı Alt/Üst 1,5 | Yarı | maça göre | — | — |
| 32 | İlk Yarı Karşılıklı Gol | Yarı | maça göre | — | — |
| 33 | Daha Çok Gol Olacak Yarı | Yarı | maça göre | — | — |
| 34 | İlk Yarı Çifte Şans | Yarı | maça göre | — | — |
| 35 | Doğru Skor | Skor | maça göre | — | — |
| 36 | İlk Yarı Doğru Skor | Skor | maça göre | — | — |
| 37 | İlk Yarı / Maç Sonucu | Kombo | maça göre | — | — |
| 38 | Maç Sonucu + Alt/Üst 2,5 | Kombo | maça göre | — | — |
| 39 | Maç Sonucu + Karşılıklı Gol | Kombo | maça göre | — | — |
| 40 | Çifte Şans + Alt/Üst 2,5 | Kombo | maça göre | — | — |
| 41 | Toplam Korner Alt/Üst (ana çizgi) | Korner | maça göre | ✓ (corners_total) | — |
| 42 | İlk Yarı Korner Alt/Üst | Korner | maça göre | — | — |
| 43 | En Çok Korner (1-X-2) | Korner | maça göre | — | — |
| 44 | Toplam Kart Alt/Üst (ana çizgi) | Kart | maça göre | ✓ (cards_total) | — |
| 45 | Kırmızı Kart Çıkar mı | Kart | maça göre | — | — |
| 46 | En Çok Kart Gören Takım | Kart | maça göre | — | — |
| 47 | Penaltı Olur mu | Maç Sonucu | maça göre | — | — |
| 48 | Oyuncu Gol Atar (herhangi bir zamanda) | Oyuncu | maça göre | — | — |
| 49 | İlk Golü Atan Oyuncu | Oyuncu | maça göre | — | — |
| 50 | Oyuncu Kart Görür | Oyuncu | maça göre | — | — |

"maça göre": OddsPapi pazar listesi maça ve bahis şirketine göre değişir; hiçbir pazar önceden varsayılmaz. Canlı örnek doğrulaması raporda ayrıca verilir. OddsPapi bu pazarı bazı maçlarda döndürür; döndürmediği maçta seçenek gösterilmez. Dino ve The Odds API
ücretsiz planda yalnız tabloda ✓ olan ana çizgileri verir (alternatif çizgiler istenmez: kota korunur).
