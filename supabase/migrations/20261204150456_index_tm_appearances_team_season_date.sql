-- Match the exact JSONB predicates used by /tm-team-data when it loads
-- a club's season fixtures. Without this expression index PostgreSQL scanned
-- every row in tm_appearances before sorting the requested club's matches.
CREATE INDEX IF NOT EXISTS tm_appearances_team_season_date_idx
ON public.tm_appearances
USING btree (
  ((payload->'club'->>'id')),
  ((payload->>'season_id')),
  played_at DESC
);
