create table if not exists public.tm_competition_achievements (
  competition_id text not null,
  competition_code text not null,
  competition_name text not null default '',
  season_id text not null,
  season_name text not null default '',
  club_id text not null,
  club_name text not null,
  logo_url text,
  position integer not null,
  matches integer,
  points integer,
  source text not null default 'Transfermarkt',
  source_url text,
  fetched_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint tm_competition_achievements_pk
    primary key (competition_id, season_id, club_id)
);

create index if not exists tm_competition_achievements_code_rank_idx
  on public.tm_competition_achievements (competition_code, position, season_id desc);

create index if not exists tm_competition_achievements_code_club_idx
  on public.tm_competition_achievements (competition_code, club_id, season_id desc);

alter table public.tm_competition_achievements enable row level security;

revoke all on public.tm_competition_achievements from anon, authenticated;
grant select, insert, update, delete on public.tm_competition_achievements to service_role;

comment on table public.tm_competition_achievements is
  'Transfermarkt competition season final standings, used to calculate verified league champions and all-time title leaders.';
