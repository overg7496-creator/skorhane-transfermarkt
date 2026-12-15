-- Ücretsiz plan (500 MB) koruması için veritabanı boyutu; yalnız servis rolü çağırır.
create or replace function public.sk_db_size()
returns bigint
language sql
stable security definer
set search_path to 'public'
as $$ select pg_database_size(current_database()); $$;
revoke execute on function public.sk_db_size() from public, anon, authenticated;
