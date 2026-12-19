revoke update on table public.conversations from authenticated;
revoke update (id, type, username, owner_id, is_verified, is_banned, last_message_at, created_at, updated_at, dm_pair_key)
  on table public.conversations from authenticated;
grant update (title, description, avatar_path, is_public, discussion_group_id)
  on table public.conversations to authenticated;

revoke update on table public.bots from authenticated;
revoke update (id, owner_id, username, token_hash, created_at, is_banned)
  on table public.bots from authenticated;
grant update (display_name, description, is_active)
  on table public.bots to authenticated;

revoke update on table public.down_bots from authenticated;
revoke update (id, owner_id, username, created_at, is_banned)
  on table public.down_bots from authenticated;
grant update (display_name, description, code, is_public, is_active)
  on table public.down_bots to authenticated;
