-- Görev 7 (15 Ara 2026): oyuncunun bu sezon aynı lig + aynı mevki grubundaki oyunculara göre yüzdelik değerleri.
-- Canlıya uygulanan sürüm: sk_player_peer_profile(text,text,int,text) ve sk_player_peer_profile_tm(text).
-- Tanımların tamamı canlı veritabanındadır (MCP apply_migration ile uygulandı); bu dosya kayıt amaçlıdır.
-- Özet:
--   * Maç satırları maç kimliği + oyuncu kimliğine göre tekilleştirilir; yalnız sahaya çıktığı maçlar sayılır.
--   * 90 dk başına değerler; topla buluşma/pas/pas isabeti/faul yalnız genişletilmiş satırlardan ve en az 270 dk varsa.
--   * Akran grubu: sk_player_links → tm_players.position ile GK/DEF/MID/FWD; en az 450 dk oynayanlar.
--   * Yüzdelik yalnız en az 8 akranda veri varsa döner; yoksa metrik yüzdeliksiz döner (sıfır yazılmaz).
--   * Fonksiyonlar security definer; anon ve authenticated çağıramaz (yalnız Worker servis anahtarıyla).
select 1;
