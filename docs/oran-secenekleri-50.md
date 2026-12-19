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
| 1 | Maç Sonucu (1-X-2) | Maç Sonucu | ✓ | ✓ | ✓ |
| 2 | Çifte Şans (1X, 12, X2) | Maç Sonucu | ✓ | ✓ | — |
| 3 | Beraberlikte İade | Maç Sonucu | örnekte yok | ✓ | — |
| 4 | Kazanma Farkı | Maç Sonucu | ✓ | — | — |
| 5 | İki Yarıyı da Kazanır | Maç Sonucu | ✓ | — | — |
| 6 | Herhangi Bir Yarıyı Kazanır | Maç Sonucu | ✓ | — | — |
| 7 | Alt/Üst 0,5 | Gol | ✓ | ✓ (ana çizgi) | ✓ (ana çizgi) |
| 8 | Alt/Üst 1,5 | Gol | ✓ | ana çizgiyse | ana çizgiyse |
| 9 | Alt/Üst 2,5 | Gol | ✓ | ✓ | ✓ |
| 10 | Alt/Üst 3,5 | Gol | ✓ | ana çizgiyse | ana çizgiyse |
| 11 | Alt/Üst 4,5 | Gol | ✓ | ana çizgiyse | ana çizgiyse |
| 12 | Alt/Üst 5,5 | Gol | ✓ | — | — |
| 13 | Karşılıklı Gol (Var/Yok) | Gol | ✓ | ✓ | — |
| 14 | Toplam Gol Aralığı (0-1, 2-3, 4-5, 6+) | Gol | örnekte yok | — | — |
| 15 | Tek/Çift | Gol | ✓ | — | — |
| 16 | Ev Sahibi Alt/Üst 0,5 | Gol | örnekte yok | — | — |
| 17 | Ev Sahibi Alt/Üst 1,5 | Gol | örnekte yok | — | — |
| 18 | Deplasman Alt/Üst 0,5 | Gol | örnekte yok | — | — |
| 19 | Deplasman Alt/Üst 1,5 | Gol | örnekte yok | — | — |
| 20 | İlk Golü Atan Takım | Gol | ✓ | — | — |
| 21 | Ev Sahibi Gol Yemez | Gol | örnekte yok | — | — |
| 22 | Deplasman Gol Yemez | Gol | örnekte yok | — | — |
| 23 | Handikaplı Maç Sonucu (-1) | Handikap | ✓ | — | — |
| 24 | Handikaplı Maç Sonucu (+1) | Handikap | ✓ | — | — |
| 25 | Asya Handikap (ana çizgi) | Handikap | ✓ | ✓ (spread) | ✓ (spreads) |
| 26 | İlk Yarı Handikap | Handikap | örnekte yok | — | — |
| 27 | İlk Yarı Sonucu | Yarı | ✓ | — | — |
| 28 | İkinci Yarı Sonucu | Yarı | ✓ | — | — |
| 29 | İlk Yarı Alt/Üst 0,5 | Yarı | ✓ | — | — |
| 30 | İlk Yarı Alt/Üst 1,5 | Yarı | ✓ | — | — |
| 31 | İkinci Yarı Alt/Üst 1,5 | Yarı | örnekte yok | — | — |
| 32 | İlk Yarı Karşılıklı Gol | Yarı | örnekte yok | — | — |
| 33 | Daha Çok Gol Olacak Yarı | Yarı | ✓ | — | — |
| 34 | İlk Yarı Çifte Şans | Yarı | örnekte yok | — | — |
| 35 | Doğru Skor | Skor | ✓ | — | — |
| 36 | İlk Yarı Doğru Skor | Skor | örnekte yok | — | — |
| 37 | İlk Yarı / Maç Sonucu | Kombo | ✓ | — | — |
| 38 | Maç Sonucu + Alt/Üst 2,5 | Kombo | örnekte yok | — | — |
| 39 | Maç Sonucu + Karşılıklı Gol | Kombo | örnekte yok | — | — |
| 40 | Çifte Şans + Alt/Üst 2,5 | Kombo | örnekte yok | — | — |
| 41 | Toplam Korner Alt/Üst (ana çizgi) | Korner | ✓ | ✓ (corners_total) | — |
| 42 | İlk Yarı Korner Alt/Üst | Korner | ✓ | — | — |
| 43 | En Çok Korner (1-X-2) | Korner | ✓ | — | — |
| 44 | Toplam Kart Alt/Üst (ana çizgi) | Kart | ✓ | ✓ (cards_total) | — |
| 45 | Kırmızı Kart Çıkar mı | Kart | ✓ | — | — |
| 46 | En Çok Kart Gören Takım | Kart | ✓ | — | — |
| 47 | Penaltı Olur mu | Maç Sonucu | ✓ | — | — |
| 48 | Oyuncu Gol Atar (herhangi bir zamanda) | Oyuncu | ✓ | — | — |
| 49 | İlk Golü Atan Oyuncu | Oyuncu | ✓ | — | — |
| 50 | Oyuncu Kart Görür | Oyuncu | ✓ | — | — |

OP sütunu canlı örnekten: 19 Aralık 2026, Liverpool – Tottenham Hotspur (İddaa, OddsPapi, 278 ayrı pazar adı, 329 pazar). "✓" = bu maçta vardı; "örnekte yok" = bu maçta dönmedi (başka maçta dönebilir; dönmediği maçta seçenek gösterilmez). Galatasaray – Alanyaspor 292, AS Roma – Juventus 320 pazar döndü. 50 seçenekten 34'ü örnek maçta mevcut. Dino ve The Odds API
ücretsiz planda yalnız tabloda ✓ olan ana çizgileri verir (alternatif çizgiler istenmez: kota korunur).
