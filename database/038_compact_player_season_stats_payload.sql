-- Compact duplicated metric fields in tm_player_season_stats.payload.
-- Canonical values remain in typed columns and are returned at the same top-level
-- fields by tm_player_profile_bundle(). Keep identity/season/competition labels intact.

DO $migration$
DECLARE
  v_bad bigint;
  v_keys text[] := ARRAY[
    'goals','assists','redCards','appearances','cleanSheets','yellowCards',
    'goalsConceded','minutesPlayed','secondYellowCards','minutes','starts'
  ]::text[];
  vdef text;
BEGIN
  -- Refuse to compact if any duplicated metric differs from its canonical column.
  SELECT count(*) INTO v_bad
  FROM public.tm_player_season_stats s
  WHERE
    (s.payload ? 'goals' AND s.payload->>'goals' IS DISTINCT FROM s.goals::text) OR
    (s.payload ? 'assists' AND s.payload->>'assists' IS DISTINCT FROM s.assists::text) OR
    (s.payload ? 'redCards' AND s.payload->>'redCards' IS DISTINCT FROM s.red_cards::text) OR
    (s.payload ? 'appearances' AND s.payload->>'appearances' IS DISTINCT FROM s.appearances::text) OR
    (s.payload ? 'cleanSheets' AND s.payload->>'cleanSheets' IS DISTINCT FROM s.clean_sheets::text) OR
    (s.payload ? 'yellowCards' AND s.payload->>'yellowCards' IS DISTINCT FROM s.yellow_cards::text) OR
    (s.payload ? 'goalsConceded' AND s.payload->>'goalsConceded' IS DISTINCT FROM s.goals_conceded::text) OR
    (s.payload ? 'minutesPlayed' AND s.payload->>'minutesPlayed' IS DISTINCT FROM s.minutes::text) OR
    (s.payload ? 'secondYellowCards' AND s.payload->>'secondYellowCards' IS DISTINCT FROM s.second_yellow_cards::text) OR
    (s.payload ? 'minutes' AND s.payload->>'minutes' IS DISTINCT FROM s.minutes::text) OR
    (s.payload ? 'starts' AND s.payload->>'starts' IS DISTINCT FROM s.starts::text);

  IF v_bad <> 0 THEN
    RAISE EXCEPTION 'Aborting payload compaction: % rows contain metric mismatches', v_bad;
  END IF;

  -- Make sure the function definitions still match the known safe upsert paths.
  vdef := pg_get_functiondef('public.tm_upsert_season_stat(jsonb)'::regprocedure);
  IF position('public.tm_clean_jsonb(p_row->''payload'')' in vdef) = 0 OR
     position('payload = public.tm_merge_jsonb(tm_player_season_stats.payload, excluded.payload),' in vdef) = 0 THEN
    RAISE EXCEPTION 'tm_upsert_season_stat definition changed; refusing unsafe patch';
  END IF;
  vdef := replace(
    vdef,
    'public.tm_clean_jsonb(p_row->''payload'')',
    '(public.tm_clean_jsonb(p_row->''payload'') - ARRAY[''goals'',''assists'',''redCards'',''appearances'',''cleanSheets'',''yellowCards'',''goalsConceded'',''minutesPlayed'',''secondYellowCards'',''minutes'',''starts'']::text[])'
  );
  vdef := replace(
    vdef,
    'payload = public.tm_merge_jsonb(tm_player_season_stats.payload, excluded.payload),',
    'payload = (public.tm_merge_jsonb(tm_player_season_stats.payload, excluded.payload) - ARRAY[''goals'',''assists'',''redCards'',''appearances'',''cleanSheets'',''yellowCards'',''goalsConceded'',''minutesPlayed'',''secondYellowCards'',''minutes'',''starts'']::text[]),'
  );
  EXECUTE vdef;

  vdef := pg_get_functiondef('public.tm_upsert_season_stats_batch(jsonb)'::regprocedure);
  IF position('public.tm_clean_jsonb(x.data->''payload'')' in vdef) = 0 OR
     position('payload = public.tm_merge_jsonb(tm_player_season_stats.payload, excluded.payload),' in vdef) = 0 THEN
    RAISE EXCEPTION 'tm_upsert_season_stats_batch definition changed; refusing unsafe patch';
  END IF;
  vdef := replace(
    vdef,
    'public.tm_clean_jsonb(x.data->''payload'')',
    '(public.tm_clean_jsonb(x.data->''payload'') - ARRAY[''goals'',''assists'',''redCards'',''appearances'',''cleanSheets'',''yellowCards'',''goalsConceded'',''minutesPlayed'',''secondYellowCards'',''minutes'',''starts'']::text[])'
  );
  vdef := replace(
    vdef,
    'payload = public.tm_merge_jsonb(tm_player_season_stats.payload, excluded.payload),',
    'payload = (public.tm_merge_jsonb(tm_player_season_stats.payload, excluded.payload) - ARRAY[''goals'',''assists'',''redCards'',''appearances'',''cleanSheets'',''yellowCards'',''goalsConceded'',''minutesPlayed'',''secondYellowCards'',''minutes'',''starts'']::text[]),'
  );
  EXECUTE vdef;

  -- Live appearance rollups write only their own metadata; after this one-time
  -- cleanup their merge path cannot reintroduce the removed duplicate metrics.
  -- Suppress per-row snapshot-enqueue/storage-budget triggers during this bulk
  -- payload-only rewrite. The canonical stat columns are untouched; the queue
  -- does not need refreshing because the profile bundle reads those columns.
  ALTER TABLE public.tm_player_season_stats DISABLE TRIGGER USER;
  UPDATE public.tm_player_season_stats
  SET payload = payload - v_keys
  WHERE payload ?| v_keys;
  ALTER TABLE public.tm_player_season_stats ENABLE TRIGGER USER;
END
$migration$;
