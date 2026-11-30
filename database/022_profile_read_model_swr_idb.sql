-- 022: prepared profile read-model hardening.
-- The profile-open path must never build the multi-table package synchronously.
-- Empty fields in a later refresh must never erase previously valid snapshot data.

begin;

create or replace function public.tm_profile_jsonb_preserve_existing(
  p_new jsonb,
  p_old jsonb
)
returns jsonb
language plpgsql
immutable
set search_path = public
as $function$
declare
  v_result jsonb;
  v_key text;
  v_value jsonb;
  v_old_value jsonb;
begin
  if p_new is null or p_new = 'null'::jsonb then
    return p_old;
  end if;

  case jsonb_typeof(p_new)
    when 'object' then
      v_result := case when jsonb_typeof(p_old) = 'object' then p_old else '{}'::jsonb end;
      for v_key, v_value in select key, value from jsonb_each(p_new)
      loop
        v_old_value := v_result -> v_key;
        v_result := jsonb_set(
          v_result, array[v_key],
          public.tm_profile_jsonb_preserve_existing(v_value, v_old_value),
          true
        );
      end loop;
      return v_result;

    when 'array' then
      if jsonb_array_length(p_new) = 0 and jsonb_typeof(p_old) = 'array' then
        if jsonb_array_length(p_old) > 0 then return p_old; end if;
      end if;
      return p_new;

    when 'string' then
      if p_new = '""'::jsonb and p_old is not null
         and p_old <> '""'::jsonb and p_old <> 'null'::jsonb then
        return p_old;
      end if;
      return p_new;

    else
      -- Numeric zero and boolean false are valid facts, not missing data.
      return p_new;
  end case;
end;
$function$;

create or replace function public.tm_enqueue_player_profile_snapshots(
  p_tm_ids text[],
  p_reason text default 'profile_read_miss'
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_enqueued integer := 0;
begin
  insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
  select distinct nullif(trim(candidate.tm_id), ''), now(),
         left(coalesce(nullif(trim(p_reason), ''), 'profile_read_miss'), 120)
  from unnest(coalesce(p_tm_ids, array[]::text[])) as candidate(tm_id)
  where nullif(trim(candidate.tm_id), '') is not null
  on conflict (tm_id) do update
    set requested_at = least(
          public.tm_player_profile_snapshot_refresh_queue.requested_at,
          excluded.requested_at
        ),
        reason = excluded.reason;

  get diagnostics v_enqueued = row_count;
  return jsonb_build_object('enqueued', v_enqueued);
end;
$function$;

-- Legacy clients get a quick identity record on miss and background queueing only.
create or replace function public.tm_player_profile_snapshot_get(p_tm_id text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  v_payload jsonb;
  v_player jsonb;
begin
  if nullif(trim(coalesce(p_tm_id, '')), '') is null then return null; end if;

  select s.payload into v_payload
  from public.tm_player_profile_snapshots s
  where s.tm_id = p_tm_id;

  if v_payload is not null then return v_payload; end if;

  perform public.tm_enqueue_player_profile_snapshots(
    array[p_tm_id], 'legacy_profile_snapshot_miss'
  );

  select jsonb_build_object(
    'tm_id', p.tm_id,
    'name', p.name,
    'team_name', p.team_name,
    'position', p.position,
    'photo_url', p.photo_url,
    'profile_payload', p.profile_payload,
    'current_market_value_eur', p.current_market_value_eur,
    'current_market_value_text', p.current_market_value_text,
    'current_market_value_date', p.current_market_value_date
  )
  into v_player
  from public.tm_players p
  where p.tm_id = p_tm_id
  limit 1;

  return jsonb_build_object('player', v_player, 'snapshot_pending', true);
end;
$function$;

-- Replace the refresh upsert payload assignment with a preservation-aware merge.
do $patch_refresh$
declare
  v_definition text;
  v_patched text;
begin
  v_definition := pg_get_functiondef(
    'public.tm_refresh_player_profile_snapshots(integer)'::regprocedure
  );
  v_patched := replace(
    v_definition,
    'set payload = excluded.payload,',
    'set payload = public.tm_profile_jsonb_preserve_existing(excluded.payload, tm_player_profile_snapshots.payload),'
  );
  if v_patched = v_definition then
    raise exception 'tm_refresh_player_profile_snapshots upsert target was not found';
  end if;
  execute v_patched;
end;
$patch_refresh$;

-- Initial build for every imported player; the scheduled refresher drains bounded batches.
insert into public.tm_player_profile_snapshot_refresh_queue (tm_id, requested_at, reason)
select p.tm_id, now(), 'initial_profile_snapshot_backfill'
from public.tm_players p
where nullif(trim(p.tm_id), '') is not null
on conflict (tm_id) do nothing;

revoke all on function public.tm_profile_jsonb_preserve_existing(jsonb,jsonb)
  from public, anon, authenticated;
revoke all on function public.tm_enqueue_player_profile_snapshots(text[],text)
  from public, anon, authenticated;
revoke all on function public.tm_player_profile_snapshot_get(text)
  from public, anon, authenticated;

grant execute on function public.tm_enqueue_player_profile_snapshots(text[],text)
  to service_role;
grant execute on function public.tm_player_profile_snapshot_get(text)
  to service_role;

comment on function public.tm_player_profile_snapshot_get(text) is
  'Fast snapshot lookup. Cache miss returns a lightweight identity row and queues asynchronous hydration; it never builds the heavy profile bundle.';
comment on function public.tm_enqueue_player_profile_snapshots(text[],text) is
  'Enqueue one or more Transfermarkt players for asynchronous prepared-profile hydration.';
comment on function public.tm_profile_jsonb_preserve_existing(jsonb,jsonb) is
  'Merge a fresh snapshot without replacing previously populated fields with empty values.';

notify pgrst, 'reload schema';
commit;
