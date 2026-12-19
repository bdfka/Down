create or replace function public.justus_tree_event_award_message()
returns trigger
language plpgsql
security definer
set search_path to ''
as $function$
declare
  v_progress public.justus_tree_event_progress%rowtype;
  v_pool text[] := array[
    '🔴 Красный шар','🔔 Колокольчик','🎀 Бантик','❄️ Снежинка','🍬 Леденец',
    '🧸 Мишка','⭐ Золотая звезда','🪄 Волшебная палочка','🎁 Подарок','🕯️ Свеча',
    '🪽 Ангел','🦌 Олень','🍭 Карамель','💎 Ледяной кристалл','🌙 Луна'
  ];
  v_missing text[];
  v_item text;
begin
  if new.deleted_at is not null or coalesce(new.kind,'') <> 'text'
     or length(trim(coalesce(new.body,''))) < 5 then
    return new;
  end if;
  if not exists(select 1 from public.justus_tree_event where singleton=true and enabled=true) then
    return new;
  end if;
  insert into public.justus_tree_event_progress(user_id) values(new.sender_id)
  on conflict(user_id) do nothing;
  select * into v_progress from public.justus_tree_event_progress
   where user_id=new.sender_id for update;
  if v_progress.reward_claimed or jsonb_array_length(v_progress.found)>=15 then
    return new;
  end if;
  if v_progress.last_activity_at is not null and
     v_progress.last_activity_at > now() - interval '30 seconds' then
    return new;
  end if;
  update public.justus_tree_event_progress as progress
     set activity_messages_count=progress.activity_messages_count+1,
         last_activity_at=now(), updated_at=now()
   where progress.user_id=new.sender_id returning progress.* into v_progress;
  if mod(v_progress.activity_messages_count,3)<>0 then
    return new;
  end if;
  select array_agg(x) into v_missing
    from unnest(v_pool) x
   where not (v_progress.found @> jsonb_build_array(x));
  if coalesce(array_length(v_missing,1),0)=0 then return new; end if;
  v_item:=v_missing[1+floor(random()*array_length(v_missing,1))::int];
  update public.justus_tree_event_progress as progress
     set found=progress.found||jsonb_build_array(v_item), updated_at=now()
   where progress.user_id=new.sender_id;
  return new;
end;
$function$;

drop trigger if exists justus_tree_event_message_activity on public.messages;
create trigger justus_tree_event_message_activity
after insert on public.messages
for each row execute function public.justus_tree_event_award_message();

revoke all on function public.justus_tree_event_award_message() from public, anon, authenticated;
