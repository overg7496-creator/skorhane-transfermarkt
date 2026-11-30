-- 024: determine queue priority only from a player's current active team.
-- This avoids ranking a retired/transferred player by a historical club.

begin;

create or replace function public.tm_player_profile_snapshot_priority(p_tm_id text)
returns smallint
language sql
stable
set search_path = ''
as $function$
  select case
    when exists (
      select 1
      from public.tm_players p
      join public.tm_team_season_squads s on s.tm_id = p.tm_id
      where p.tm_id = p_tm_id
        and p.is_active is true
        and public.tm_leader_normalize_name(p.team_name) =
            public.tm_leader_normalize_name(s.club_name)
        and upper(s.competition_id) in ('TR1', 'TR2')
    ) then 1
    when exists (
      select 1
      from public.tm_players p
      join public.tm_team_season_squads s on s.tm_id = p.tm_id
      where p.tm_id = p_tm_id
        and p.is_active is true
        and public.tm_leader_normalize_name(p.team_name) =
            public.tm_leader_normalize_name(s.club_name)
        and upper(s.competition_id) in ('GB1', 'ES1', 'IT1', 'L1', 'FR1')
    ) then 2
    else 3
  end::smallint;
$function$;

with current_league as materialized (
  select
    q.tm_id,
    bool_or(upper(s.competition_id) in ('TR1', 'TR2')) as tr_top,
    bool_or(upper(s.competition_id) in ('GB1', 'ES1', 'IT1', 'L1', 'FR1')) as big5
  from public.tm_player_profile_snapshot_refresh_queue q
  join public.tm_players p
    on p.tm_id = q.tm_id
   and p.is_active is true
  join public.tm_team_season_squads s
    on s.tm_id = p.tm_id
   and public.tm_leader_normalize_name(p.team_name) =
       public.tm_leader_normalize_name(s.club_name)
  group by q.tm_id
),
priority_map as (
  select
    q.tm_id,
    case
      when coalesce(c.tr_top, false) then 1
      when coalesce(c.big5, false) then 2
      else 3
    end::smallint as priority
  from public.tm_player_profile_snapshot_refresh_queue q
  left join current_league c on c.tm_id = q.tm_id
)
update public.tm_player_profile_snapshot_refresh_queue q
set priority = p.priority
from priority_map p
where p.tm_id = q.tm_id
  and q.priority is distinct from p.priority;

notify pgrst, 'reload schema';
commit;
