-- 026: Normalize injury rows without requiring pgcrypto/digest.
-- Some provider injury items have no stable ID; PostgreSQL's built-in md5() is sufficient
-- to derive a deterministic key from the JSON item without installing an extension.

begin;

create or replace function public.tm_replace_player_injuries(
  p_tm_id text,
  p_source text,
  p_rows jsonb
)
returns integer
language plpgsql
security definer
set search_path = ''
as $function$
declare
  item jsonb;
  stable_key text;
  inserted_count integer := 0;
  raw_days text;
  raw_games text;
  normalized_source text := coalesce(nullif(p_source, ''), 'felipeall');
begin
  if nullif(pg_catalog.btrim(coalesce(p_tm_id, '')), '') is null then
    raise exception 'tm_replace_player_injuries: p_tm_id boş olamaz';
  end if;
  if pg_catalog.jsonb_typeof(coalesce(p_rows, '[]'::jsonb)) <> 'array' then
    raise exception 'tm_replace_player_injuries: p_rows JSON array olmalı';
  end if;

  -- An empty upstream response is not proof that earlier injury rows disappeared.
  if pg_catalog.jsonb_array_length(coalesce(p_rows, '[]'::jsonb)) = 0 then
    select count(*)::integer into inserted_count
    from public.tm_injuries
    where tm_id = p_tm_id and source = normalized_source;
    return inserted_count;
  end if;

  delete from public.tm_injuries
  where tm_id = p_tm_id and source = normalized_source;

  for item in
    select value
    from pg_catalog.jsonb_array_elements(coalesce(p_rows, '[]'::jsonb)) as rows(value)
  loop
    stable_key := coalesce(
      nullif(item->>'id', ''),
      nullif(item->>'injuryId', ''),
      nullif(item->>'injury_id', ''),
      pg_catalog.md5(item::text)
    );
    raw_days := coalesce(item->>'days', item->>'daysMissed', item->>'durationDays');
    raw_games := coalesce(item->>'games_missed', item->>'gamesMissed', item->>'missedMatches');

    insert into public.tm_injuries(
      tm_id, source, injury_key, injury, from_date, until_date, season,
      days, games_missed, payload
    ) values (
      p_tm_id,
      normalized_source,
      stable_key,
      coalesce(item->>'injury', item->>'reason', item->>'type', item->>'description', item->>'injuryType'),
      coalesce(item->>'from_date', item->>'fromDate', item->>'from', item->>'startDate', item->>'start'),
      coalesce(item->>'until_date', item->>'untilDate', item->>'until', item->>'endDate', item->>'end'),
      coalesce(item->>'season', item->>'seasonName', item->>'season_id'),
      case when raw_days ~ '^[0-9]+$' then raw_days::integer else null end,
      case when raw_games ~ '^[0-9]+$' then raw_games::integer else null end,
      item
    )
    on conflict (tm_id, source, injury_key) do update set
      injury = coalesce(excluded.injury, tm_injuries.injury),
      from_date = coalesce(excluded.from_date, tm_injuries.from_date),
      until_date = coalesce(excluded.until_date, tm_injuries.until_date),
      season = coalesce(excluded.season, tm_injuries.season),
      days = coalesce(excluded.days, tm_injuries.days),
      games_missed = coalesce(excluded.games_missed, tm_injuries.games_missed),
      payload = public.tm_merge_jsonb(tm_injuries.payload, excluded.payload),
      updated_at = now();

    inserted_count := inserted_count + 1;
  end loop;

  return inserted_count;
end;
$function$;

revoke all on function public.tm_replace_player_injuries(text,text,jsonb) from public, anon, authenticated;
grant execute on function public.tm_replace_player_injuries(text,text,jsonb) to service_role;

comment on function public.tm_replace_player_injuries(text,text,jsonb) is
  'Replaces one player/source injury set, preserving existing rows on empty source results; deterministic md5 fallback avoids pgcrypto dependency.';

notify pgrst, 'reload schema';
commit;