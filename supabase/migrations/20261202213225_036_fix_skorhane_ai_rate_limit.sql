create or replace function public.sk_ai_consume_rate_limit(
  p_bucket_key text,
  p_limit integer default 12,
  p_window_seconds integer default 60
)
returns table(allowed boolean, request_count integer, reset_at timestamptz)
language plpgsql
set search_path = ''
as $function$
declare
  v_window timestamptz;
  v_count integer;
begin
  if p_bucket_key is null or pg_catalog.length(p_bucket_key) < 1
     or pg_catalog.length(p_bucket_key) > 160
     or p_limit is null or p_limit < 1 or p_limit > 1000
     or p_window_seconds is null or p_window_seconds < 1 or p_window_seconds > 86400 then
    raise exception 'Invalid rate limit arguments' using errcode = '22023';
  end if;

  v_window := pg_catalog.date_bin(
    pg_catalog.make_interval(secs => p_window_seconds),
    pg_catalog.clock_timestamp(),
    '2000-01-01 00:00:00+00'::timestamptz
  );

  insert into public.sk_ai_rate_limits as limits(bucket_key, window_start, request_count)
  values (p_bucket_key, v_window, 1)
  on conflict (bucket_key, window_start)
  do update set request_count = limits.request_count + 1
  returning limits.request_count into v_count;

  return query
  select v_count <= p_limit, v_count,
         v_window + pg_catalog.make_interval(secs => p_window_seconds);
end;
$function$;

revoke all on function public.sk_ai_consume_rate_limit(text, integer, integer) from public;
revoke execute on function public.sk_ai_consume_rate_limit(text, integer, integer) from anon, authenticated;
grant execute on function public.sk_ai_consume_rate_limit(text, integer, integer) to service_role;
