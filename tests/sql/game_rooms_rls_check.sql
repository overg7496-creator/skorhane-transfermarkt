-- Gerçek rollerle (anon / authenticated) oyun odası yetki testi. Supabase SQL editöründe çalıştırılır.
-- Test odası 'ZZTEST' oluşturulur ve sonunda silinir; başka kayıt değişmez.
-- Beklenen (2026-12-15 canlı sonuç):
--   host_insert OK | guest_sees_open_room rows=1 | pre_join_take_host DENIED | guest_join rows=1
--   guest_take_host DENIED | guest_rename_host DENIED | guest_hand_seat_to_other DENIED | guest_move rows=1
--   guest_delete rows=0 | outsider_steal_guest rows=0 | outsider_state rows=0 | outsider_delete rows=0
--   host_swap_guest DENIED | host_move rows=1 | host_delete rows=1
--   anon_read_pitch_matches DENIED | anon_read_response_cache DENIED | anon_cache_put DENIED | anon_cache_get DENIED
create temp table if not exists _rls_res(i serial, step text, outcome text);
truncate _rls_res;
do $$
declare
  a uuid := '00000000-0000-4000-8000-00000000000a';
  b uuid := '00000000-0000-4000-8000-00000000000b';
  c uuid := '00000000-0000-4000-8000-00000000000c';
  res text[] := '{}'::text[];
  n int;
begin
  delete from public.sk_game_rooms where code='ZZTEST';
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true);
  set local role authenticated;
  begin insert into public.sk_game_rooms(code,game,host_id,host_name,state,status) values ('ZZTEST','x',a,'A','{}','open'); res := res || 'host_insert:OK'::text; exception when others then res := res || ('host_insert:ERR '||sqlstate)::text; end;
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',b,'role','authenticated')::text, true);
  set local role authenticated;
  select count(*) into n from public.sk_game_rooms where code='ZZTEST'; res := res || ('guest_sees_open_room:rows='||n)::text;
  begin update public.sk_game_rooms set host_id=b where code='ZZTEST'; get diagnostics n = row_count; res := res || ('pre_join_take_host:rows='||n)::text; exception when others then res := res || ('pre_join_take_host:DENIED '||sqlstate)::text; end;
  begin update public.sk_game_rooms set guest_id=b, guest_name='B', status='playing' where code='ZZTEST' and guest_id is null and status='open'; get diagnostics n = row_count; res := res || ('guest_join:rows='||n)::text; exception when others then res := res || ('guest_join:ERR '||sqlstate)::text; end;
  begin update public.sk_game_rooms set host_id=b where code='ZZTEST'; get diagnostics n = row_count; res := res || ('guest_take_host:rows='||n)::text; exception when others then res := res || ('guest_take_host:DENIED '||sqlstate)::text; end;
  begin update public.sk_game_rooms set host_name='HACK' where code='ZZTEST'; get diagnostics n = row_count; res := res || ('guest_rename_host:rows='||n)::text; exception when others then res := res || ('guest_rename_host:DENIED '||sqlstate)::text; end;
  begin update public.sk_game_rooms set guest_id=c where code='ZZTEST'; get diagnostics n = row_count; res := res || ('guest_hand_seat_to_other:rows='||n)::text; exception when others then res := res || ('guest_hand_seat_to_other:DENIED '||sqlstate)::text; end;
  begin update public.sk_game_rooms set state='{"t":1}', version=version+1 where code='ZZTEST'; get diagnostics n = row_count; res := res || ('guest_move:rows='||n)::text; exception when others then res := res || ('guest_move:ERR '||sqlstate)::text; end;
  begin delete from public.sk_game_rooms where code='ZZTEST'; get diagnostics n = row_count; res := res || ('guest_delete:rows='||n)::text; exception when others then res := res || ('guest_delete:ERR '||sqlstate)::text; end;
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',c,'role','authenticated')::text, true);
  set local role authenticated;
  begin update public.sk_game_rooms set guest_id=c where code='ZZTEST'; get diagnostics n = row_count; res := res || ('outsider_steal_guest:rows='||n)::text; exception when others then res := res || ('outsider_steal_guest:DENIED '||sqlstate)::text; end;
  begin update public.sk_game_rooms set state='{}' where code='ZZTEST'; get diagnostics n = row_count; res := res || ('outsider_state:rows='||n)::text; exception when others then res := res || ('outsider_state:DENIED '||sqlstate)::text; end;
  begin delete from public.sk_game_rooms where code='ZZTEST'; get diagnostics n = row_count; res := res || ('outsider_delete:rows='||n)::text; exception when others then res := res || ('outsider_delete:ERR '||sqlstate)::text; end;
  reset role;
  perform set_config('request.jwt.claims', json_build_object('sub',a,'role','authenticated')::text, true);
  set local role authenticated;
  begin update public.sk_game_rooms set guest_id=c where code='ZZTEST'; get diagnostics n = row_count; res := res || ('host_swap_guest:rows='||n)::text; exception when others then res := res || ('host_swap_guest:DENIED '||sqlstate)::text; end;
  begin update public.sk_game_rooms set state='{"t":2}', version=version+1 where code='ZZTEST'; get diagnostics n = row_count; res := res || ('host_move:rows='||n)::text; exception when others then res := res || ('host_move:ERR '||sqlstate)::text; end;
  begin delete from public.sk_game_rooms where code='ZZTEST'; get diagnostics n = row_count; res := res || ('host_delete:rows='||n)::text; exception when others then res := res || ('host_delete:ERR '||sqlstate)::text; end;
  reset role;
  perform set_config('request.jwt.claims', '{"role":"anon"}', true);
  set local role anon;
  begin select count(*) into n from public.sk_pitch_matches; res := res || ('anon_read_pitch_matches:rows='||n)::text; exception when others then res := res || ('anon_read_pitch_matches:DENIED '||sqlstate)::text; end;
  begin select count(*) into n from public.sk_response_cache; res := res || ('anon_read_response_cache:rows='||n)::text; exception when others then res := res || ('anon_read_response_cache:DENIED '||sqlstate)::text; end;
  begin perform public.sk_cache_put('x','{}'::jsonb,60); res := res || 'anon_cache_put:ALLOWED'::text; exception when others then res := res || ('anon_cache_put:DENIED '||sqlstate)::text; end;
  begin perform public.sk_cache_get('pitch:cron-state:v2'); res := res || 'anon_cache_get:ALLOWED'::text; exception when others then res := res || ('anon_cache_get:DENIED '||sqlstate)::text; end;
  reset role;
  delete from public.sk_game_rooms where code='ZZTEST';
  insert into _rls_res(step,outcome) select split_part(x,':',1), split_part(x,':',2) from unnest(res) x;
end $$;
select step, outcome from _rls_res order by i;
