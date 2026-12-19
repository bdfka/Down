create or replace function private.can_use_app()
returns boolean
language sql
stable
security definer
set search_path to ''
as $function$
  select auth.uid() is not null and exists (
    select 1
    from public.profiles p
    where p.id = auth.uid()
      and p.is_banned is not true
      and (
        not exists (
          select 1 from public.justus_app_control a
          where a.singleton = true and a.maintenance_enabled = true
        )
        or p.username = 'bdfka'
        or exists (
          select 1 from public.justus_maintenance_bypass b
          where b.user_id = p.id
        )
      )
  );
$function$;

create or replace function private.is_conversation_member(p_conversation_id uuid)
returns boolean language sql stable security definer set search_path to ''
as $function$
  select private.can_use_app() and exists (
    select 1 from public.conversation_members cm
    where cm.conversation_id = p_conversation_id and cm.user_id = auth.uid()
  );
$function$;

create or replace function private.is_conversation_owner(p_conversation_id uuid)
returns boolean language sql stable security definer set search_path to ''
as $function$
  select private.can_use_app() and exists (
    select 1 from public.conversations c
    where c.id = p_conversation_id and c.owner_id = auth.uid()
  );
$function$;

create or replace function private.can_post_to_conversation(p_conversation_id uuid)
returns boolean language sql stable security definer set search_path to ''
as $function$
  select private.can_use_app() and exists (
    select 1
    from public.conversations c
    join public.conversation_members cm on cm.conversation_id = c.id
    where c.id = p_conversation_id
      and c.is_banned is not true
      and cm.user_id = auth.uid()
      and (
        c.type <> 'channel'
        or c.owner_id = auth.uid()
        or (c.username is distinct from 'werw_news' and cm.role in ('owner','admin'))
      )
  );
$function$;

create or replace function private.can_access_attachment(p_storage_path text)
returns boolean language sql stable security definer set search_path to ''
as $function$
  select private.can_use_app() and exists (
    select 1 from public.attachments a
    where a.storage_path = p_storage_path
      and (
        a.owner_id = auth.uid()
        or (a.conversation_id is not null and private.is_conversation_member(a.conversation_id))
      )
  );
$function$;

grant execute on function private.can_use_app() to authenticated;
