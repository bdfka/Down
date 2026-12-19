drop policy if exists profiles_update_self on public.profiles;
create policy profiles_update_self
on public.profiles
for update
to authenticated
using (id = (select auth.uid()))
with check (
  id = (select auth.uid())
  and (
    theme in ('white','gray','black','blue','red','pink','yellow','orange')
    or (theme = 'rainbow' and public.justus_is_owner())
  )
  and profile_effect in ('none','solar','sparkles','pulse','aurora','solar_sparkles')
  and (
    profile_frame_item_id is null
    or exists (
      select 1 from public.user_cards uc
      where uc.user_id = (select auth.uid())
        and uc.store_item_id = profile_frame_item_id
        and uc.quantity > 0
    )
  )
  and (
    profile_glow_item_id is null
    or exists (
      select 1 from public.user_cards uc
      where uc.user_id = (select auth.uid())
        and uc.store_item_id = profile_glow_item_id
        and uc.quantity > 0
    )
  )
  and (
    featured_channel_id is null
    or exists (
      select 1 from public.conversations c
      where c.id = featured_channel_id
        and c.owner_id = (select auth.uid())
        and c.type = 'channel'
    )
  )
);
