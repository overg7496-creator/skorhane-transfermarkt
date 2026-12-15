-- Çok oyunculu oda koruması: misafir/oyuncu odanın sahibini, kodunu veya oyun türünü değiştiremez;
-- misafir alanı yalnızca boş odaya kendi kimliğiyle katılırken bir kez yazılabilir. Servis rolü (auth.uid() boş) etkilenmez.
create or replace function public.sk_game_rooms_guard()
returns trigger
language plpgsql
set search_path = public
as $$
declare uid uuid := auth.uid();
begin
  if uid is null then return new; end if;
  if new.code is distinct from old.code or new.game is distinct from old.game
     or new.host_id is distinct from old.host_id or new.host_name is distinct from old.host_name then
    raise exception 'sk_game_rooms: oda sahibi/kodu değiştirilemez' using errcode = '42501';
  end if;
  if new.guest_id is distinct from old.guest_id or new.guest_name is distinct from old.guest_name then
    if not (old.guest_id is null and new.guest_id = uid) then
      raise exception 'sk_game_rooms: misafir yalnızca kendi kimliğiyle bir kez katılabilir' using errcode = '42501';
    end if;
  end if;
  return new;
end $$;
drop trigger if exists sk_game_rooms_guard on public.sk_game_rooms;
create trigger sk_game_rooms_guard before update on public.sk_game_rooms
  for each row execute function public.sk_game_rooms_guard();
revoke execute on function public.sk_game_rooms_guard() from public, anon, authenticated;
