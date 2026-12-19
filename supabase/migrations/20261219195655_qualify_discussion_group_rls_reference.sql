drop policy if exists conversations_update_owner on public.conversations;
create policy conversations_update_owner
on public.conversations
for update
to authenticated
using (owner_id = (select auth.uid()))
with check (
  owner_id = (select auth.uid())
  and (type <> 'dm' or is_public = false)
  and (
    discussion_group_id is null
    or (
      type = 'channel'
      and exists (
        select 1 from public.conversations g
        where g.id = conversations.discussion_group_id
          and g.type = 'group'
          and g.owner_id = (select auth.uid())
      )
    )
  )
);
