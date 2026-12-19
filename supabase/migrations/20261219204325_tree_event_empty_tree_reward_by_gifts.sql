create or replace function public.justus_tree_event_light_tree()
returns jsonb
language plpgsql
security definer
set search_path=''
as $function$
declare
  v_user uuid:=auth.uid();
  v_progress public.justus_tree_event_progress%rowtype;
  v_balance bigint;
  v_owner uuid;
  v_rewarded boolean:=false;
begin
  if not private.can_use_app() then raise exception 'Доступ к приложению ограничен'; end if;
  if v_user is null then raise exception 'Требуется авторизация'; end if;
  if not exists(select 1 from public.justus_tree_event where singleton=true and enabled=true) then
    raise exception 'Ивент сейчас выключен';
  end if;
  select * into v_progress from public.justus_tree_event_progress where user_id=v_user for update;
  if not found or jsonb_array_length(v_progress.found)<15 then
    raise exception 'Сначала собери все 15 подарков';
  end if;
  if not v_progress.reward_claimed then
    insert into public.wallet_accounts(user_id,balance) values(v_user,0)
    on conflict(user_id) do nothing;
    update public.wallet_accounts set balance=balance+10000,updated_at=now()
     where user_id=v_user returning balance into v_balance;
    select id into v_owner from public.profiles where lower(username)='bdfka' limit 1;
    insert into public.wallet_transactions(from_user_id,to_user_id,amount,kind,description)
     values(coalesce(v_owner,v_user),v_user,10000,'grant','Награда за событие «Зимнее событие»');
    update public.justus_tree_event_progress set tree_lit=true,reward_claimed=true,updated_at=now()
     where user_id=v_user returning * into v_progress;
    v_rewarded:=true;
  else
    select balance into v_balance from public.wallet_accounts where user_id=v_user;
  end if;
  insert into public.user_profile_pins(user_id,pin_key,source)
  values(v_user,'new_year_2026','tree_event')
  on conflict(user_id,pin_key) do nothing;
  return jsonb_build_object('found',v_progress.found,'ornaments',v_progress.ornaments,
    'tree_lit',v_progress.tree_lit,'reward_claimed',v_progress.reward_claimed,
    'rewarded',v_rewarded,'reward',10000,'balance',coalesce(v_balance,0),
    'pin_awarded',true);
end;
$function$;
