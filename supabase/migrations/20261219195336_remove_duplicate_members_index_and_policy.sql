drop index if exists public.conversation_members_user_idx;
drop policy if exists "Moderators can read own role" on public.werw_moderators;
