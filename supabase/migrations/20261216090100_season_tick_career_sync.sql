-- sk_player_season_tick her lig turunda Kariyer alan kararlarını da yeniler (sk_career_sync_refresh).
-- Fonksiyonun geri kalanı aynen korunur; yalnız çalışma kaydından önce bir satır eklenir.
do $do$
declare d text := pg_get_functiondef('public.sk_player_season_tick(text,integer,jsonb)'::regprocedure);
begin
  if position('sk_career_sync_refresh' in d) = 0 then
    d := replace(d, '  insert into sk_player_update_runs (league_code', '  perform sk_career_sync_refresh(p_code, p_year);
  insert into sk_player_update_runs (league_code');
    execute d;
  end if;
end $do$;
