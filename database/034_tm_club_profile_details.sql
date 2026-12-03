create table if not exists public.tm_club_profile_details (
  club_id text primary key,
  name text not null default '',
  founded_year integer,
  championships integer,
  achievements jsonb not null default '[]'::jsonb,
  profile jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  constraint tm_club_profile_details_founded_year_check
    check (founded_year is null or founded_year between 1800 and 2100),
  constraint tm_club_profile_details_championships_check
    check (championships is null or championships >= 0)
);

alter table public.tm_club_profile_details enable row level security;
revoke all on table public.tm_club_profile_details from public, anon, authenticated;
grant select, insert, update, delete on public.tm_club_profile_details to service_role;

create or replace function public.tm_upsert_club_profile_detail(
  p_club_id text,
  p_name text default null,
  p_founded_year integer default null,
  p_championships integer default null,
  p_achievements jsonb default null,
  p_profile jsonb default null
) returns void
language plpgsql
security definer
set search_path = ''
as $function$
begin
  if nullif(pg_catalog.btrim(coalesce(p_club_id,'')), '') is null then
    raise exception 'club_id is required';
  end if;

  insert into public.tm_club_profile_details(
    club_id,name,founded_year,championships,achievements,profile,updated_at
  ) values (
    pg_catalog.btrim(p_club_id),
    coalesce(nullif(pg_catalog.btrim(p_name),''),''),
    p_founded_year,
    p_championships,
    coalesce(p_achievements,'[]'::jsonb),
    coalesce(p_profile,'{}'::jsonb),
    pg_catalog.now()
  )
  on conflict (club_id) do update set
    name=case
      when nullif(pg_catalog.btrim(excluded.name),'') is not null
        then excluded.name
      else tm_club_profile_details.name
    end,
    founded_year=coalesce(excluded.founded_year,tm_club_profile_details.founded_year),
    championships=coalesce(excluded.championships,tm_club_profile_details.championships),
    achievements=case
      when excluded.achievements <> '[]'::jsonb then excluded.achievements
      else tm_club_profile_details.achievements
    end,
    profile=case
      when excluded.profile <> '{}'::jsonb then excluded.profile
      else tm_club_profile_details.profile
    end,
    updated_at=pg_catalog.now();
end;
$function$;

revoke all on function public.tm_upsert_club_profile_detail(text,text,integer,integer,jsonb,jsonb)
  from public,anon,authenticated;
grant execute on function public.tm_upsert_club_profile_detail(text,text,integer,integer,jsonb,jsonb)
  to service_role;
