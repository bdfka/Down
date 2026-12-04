create extension if not exists pg_trgm with schema extensions;

create index if not exists profiles_username_trgm_idx
  on public.profiles using gin (username extensions.gin_trgm_ops);

create index if not exists profiles_display_name_trgm_idx
  on public.profiles using gin (display_name extensions.gin_trgm_ops);

create index if not exists conversation_members_user_conversation_idx
  on public.conversation_members (user_id, conversation_id);

create index if not exists contacts_user_created_idx
  on public.contacts (user_id, created_at desc);
