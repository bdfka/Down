alter table public.down_bots add column if not exists bot_user_id uuid unique references auth.users(id) on delete set null;
alter table public.profiles add column if not exists is_bot boolean not null default false;
alter table public.profiles add column if not exists bot_owner_id uuid references auth.users(id) on delete set null;
alter table public.profiles add column if not exists bot_id uuid references public.down_bots(id) on delete set null;

create table if not exists public.justus_bot_api_tokens (
  id uuid primary key default gen_random_uuid(),
  bot_id uuid not null references public.down_bots(id) on delete cascade,
  token_hash text not null unique,
  created_at timestamptz not null default now(),
  last_used_at timestamptz,
  revoked_at timestamptz
);
create index if not exists justus_bot_api_tokens_active_idx on public.justus_bot_api_tokens(bot_id) where revoked_at is null;

create table if not exists public.justus_bot_api_settings (
  bot_id uuid primary key references public.down_bots(id) on delete cascade,
  webhook_url text,
  webhook_secret text,
  commands jsonb not null default '[]'::jsonb,
  updated_at timestamptz not null default now()
);

create table if not exists public.justus_bot_api_updates (
  update_id bigint generated always as identity primary key,
  bot_id uuid not null references public.down_bots(id) on delete cascade,
  chat_id uuid not null references public.conversations(id) on delete cascade,
  payload jsonb not null,
  created_at timestamptz not null default now(),
  acknowledged_at timestamptz
);
create index if not exists justus_bot_api_updates_pending_idx on public.justus_bot_api_updates(bot_id,update_id) where acknowledged_at is null;

create table if not exists public.justus_bot_api_rate_limits (
  bot_id uuid primary key references public.down_bots(id) on delete cascade,
  window_start timestamptz not null default now(),
  request_count integer not null default 0
);

alter table public.justus_bot_api_tokens enable row level security;
alter table public.justus_bot_api_tokens force row level security;
alter table public.justus_bot_api_settings enable row level security;
alter table public.justus_bot_api_settings force row level security;
alter table public.justus_bot_api_updates enable row level security;
alter table public.justus_bot_api_updates force row level security;
alter table public.justus_bot_api_rate_limits enable row level security;
alter table public.justus_bot_api_rate_limits force row level security;

revoke all on public.justus_bot_api_tokens,public.justus_bot_api_settings,public.justus_bot_api_updates,public.justus_bot_api_rate_limits from public,anon,authenticated;
grant all on public.justus_bot_api_tokens,public.justus_bot_api_settings,public.justus_bot_api_updates,public.justus_bot_api_rate_limits to service_role;
grant usage,select on sequence public.justus_bot_api_updates_update_id_seq to service_role;

create or replace function public.justus_bot_api_rate_limit(p_bot_id uuid,p_limit integer default 60,p_window_seconds integer default 60)
returns boolean language plpgsql security invoker set search_path=''
as $$
declare v_count integer;
begin
  insert into public.justus_bot_api_rate_limits(bot_id,window_start,request_count)
  values(p_bot_id,now(),1)
  on conflict(bot_id) do update set
    window_start=case when public.justus_bot_api_rate_limits.window_start < now()-make_interval(secs=>greatest(1,p_window_seconds)) then now() else public.justus_bot_api_rate_limits.window_start end,
    request_count=case when public.justus_bot_api_rate_limits.window_start < now()-make_interval(secs=>greatest(1,p_window_seconds)) then 1 else public.justus_bot_api_rate_limits.request_count+1 end
  returning request_count into v_count;
  return v_count<=greatest(1,p_limit);
end;
$$;
revoke all on function public.justus_bot_api_rate_limit(uuid,integer,integer) from public,anon,authenticated;
grant execute on function public.justus_bot_api_rate_limit(uuid,integer,integer) to service_role;

update storage.buckets
set allowed_mime_types=(
  select array_agg(distinct mime)
  from unnest(coalesce(allowed_mime_types,'{}'::text[])||array['video/mp4','video/webm','video/quicktime']) mime
)
where id='down-files';
