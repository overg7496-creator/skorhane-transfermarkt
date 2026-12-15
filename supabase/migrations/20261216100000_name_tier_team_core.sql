-- P0-1 hazırlık: ad eşleşme seviyesi (exact | swap | subset | probable) ve takım adı çekirdeği (genel ekler atılır).
-- Yalnız yeni yardımcı fonksiyonlar; veri değiştirmez. (Canlıya uygulandı.)
CREATE OR REPLACE FUNCTION public.sk_team_core(p text)
 RETURNS text LANGUAGE sql IMMUTABLE SET search_path TO 'public', 'pg_catalog'
AS $function$
  select btrim(regexp_replace(' ' || btrim(sk_norm(coalesce(p, ''))) || ' ',
    ' (fc|fk|sk|jk|as|ac|afc|cf|sc|sv|cd|ud|sd|if|bk|ff|ik|kv|krc|rsc|sportif|faaliyetler|kulubu|club|futbol|football|calcio|spor kulubu|a s|s a|sad|sa|1)(?= )', ' ', 'g'))
$function$;

CREATE OR REPLACE FUNCTION public.sk_name_tier(a text, b text)
 RETURNS text LANGUAGE plpgsql IMMUTABLE SET search_path TO 'public', 'pg_catalog'
AS $function$
declare ka text := btrim(sk_norm(coalesce(a, ''))); kb text := btrim(sk_norm(coalesce(b, '')));
  ta text[]; tb text[]; s text[]; l text[]; t text;
begin
  if ka = '' or kb = '' then return null; end if;
  if ka = kb then return 'exact'; end if;
  ta := string_to_array(ka, ' '); tb := string_to_array(kb, ' ');
  if array_length(ta, 1) >= 2 and array_length(ta, 1) = array_length(tb, 1)
     and (select array_agg(x order by x) from unnest(ta) x) = (select array_agg(x order by x) from unnest(tb) x) then return 'swap'; end if;
  if array_length(ta, 1) <= array_length(tb, 1) then s := ta; l := tb; else s := tb; l := ta; end if;
  if array_length(s, 1) >= 2 and s[1] = l[1] and s[array_length(s, 1)] = l[array_length(l, 1)] then
    foreach t in array s loop if not (t = any (l)) then return null; end if; end loop;
    return 'subset';
  end if;
  if array_length(s, 1) >= 2 and s[array_length(s, 1)] = l[array_length(l, 1)] and length(s[array_length(s, 1)]) >= 3
     and (s[1] = l[1] or (length(s[1]) >= 3 and (l[1] like s[1] || '%' or s[1] like l[1] || '%'))) then return 'probable'; end if;
  return null;
end $function$;
revoke all on function public.sk_name_tier(text, text) from public, anon, authenticated;
revoke all on function public.sk_team_core(text) from public, anon, authenticated;
