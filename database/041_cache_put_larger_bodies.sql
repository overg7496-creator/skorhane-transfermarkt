-- sk_response_cache: tam sezon fikstürü gibi büyük yanıtlar da kalıcı önbelleğe alınabilsin (400 KB sınır),
-- süresi dolan satırlar 1 gün sonra temizlenir (Supabase ücretsiz plan depolama koruması).
create or replace function public.sk_cache_put(p_key text, p_body jsonb, p_ttl_seconds integer)
returns void language plpgsql security definer set search_path = public as $$
begin
  if p_key is null or length(p_key) > 300 or p_body is null or pg_column_size(p_body) > 400000 then
    return;
  end if;
  insert into public.sk_response_cache(cache_key, body, expires_at, updated_at)
  values (p_key, p_body, now() + make_interval(secs => greatest(10, least(coalesce(p_ttl_seconds, 600), 2592000))), now())
  on conflict (cache_key) do update
    set body = excluded.body, expires_at = excluded.expires_at, updated_at = now();
  if random() < 0.1 then
    delete from public.sk_response_cache
    where cache_key in (select cache_key from public.sk_response_cache
                        where expires_at < now() - interval '1 day' limit 300);
  end if;
end
$$;
revoke all on function public.sk_cache_put(text, jsonb, integer) from public, anon, authenticated;
grant execute on function public.sk_cache_put(text, jsonb, integer) to service_role;
