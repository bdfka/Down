create table if not exists private.user_app_state_legacy_chat_quarantine (
  user_id uuid primary key references auth.users(id) on delete cascade,
  local_chats jsonb not null default '{}'::jsonb,
  quarantined_at timestamptz not null default now()
);
alter table private.user_app_state_legacy_chat_quarantine enable row level security;
alter table private.user_app_state_legacy_chat_quarantine force row level security;
revoke all on table private.user_app_state_legacy_chat_quarantine from public, anon, authenticated;

insert into private.user_app_state_legacy_chat_quarantine(user_id,local_chats,quarantined_at)
select s.user_id,jsonb_object_agg(e.key,e.value),now()
from public.user_app_state s
cross join lateral jsonb_each(coalesce(s.state->'localChats','{}'::jsonb)) e
where jsonb_typeof(coalesce(s.state->'localChats','{}'::jsonb))='object'
  and e.value->>'localOwnerId' is distinct from s.user_id::text
group by s.user_id
on conflict(user_id) do update
set local_chats=private.user_app_state_legacy_chat_quarantine.local_chats||excluded.local_chats,
    quarantined_at=now();

update public.user_app_state s
set state=jsonb_set(
  coalesce(s.state,'{}'::jsonb),
  '{localChats}',
  coalesce((
    select jsonb_object_agg(e.key,e.value)
    from jsonb_each(coalesce(s.state->'localChats','{}'::jsonb)) e
    where e.value->>'localOwnerId'=s.user_id::text
      and e.value->>'localOwner'=lower((select p.username from public.profiles p where p.id=s.user_id))
  ),'{}'::jsonb),
  true
)-'legacyLocalChats'
where jsonb_typeof(coalesce(s.state->'localChats','{}'::jsonb))='object';
