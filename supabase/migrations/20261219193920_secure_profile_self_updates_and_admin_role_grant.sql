revoke update on table public.profiles from authenticated;
revoke update (id, username, is_verified, is_admin, is_premium, is_banned, is_mc_font, premium_until, is_scam, created_at, updated_at)
  on table public.profiles from authenticated;
grant update (
  display_name, bio, status_text, avatar_path, theme, font_size, message_radius,
  enter_to_send, last_seen_at, avatar_emoji, avatar_color, gender,
  featured_channel_id, profile_frame_item_id, profile_glow_item_id, profile_effect
) on table public.profiles to authenticated;

create or replace function public.admin_set_profile_flag(p_username text, p_flag text, p_value boolean)
returns void
language plpgsql
security definer
set search_path to 'public', 'pg_temp'
as $function$
declare
  v_target uuid;
begin
  if auth.uid() is null or not exists (
    select 1 from public.profiles where id = auth.uid() and is_admin = true
  ) then
    raise exception 'Недостаточно прав';
  end if;
  if p_flag not in ('admin','verified','premium','banned','mc_font') then
    raise exception 'Недопустимый флаг';
  end if;
  if p_flag = 'admin' and not public.justus_is_owner() then
    raise exception 'Назначать администраторов может только владелец';
  end if;
  select id into v_target from public.profiles where username = lower(p_username) limit 1;
  if v_target is null then raise exception 'Пользователь не найден'; end if;
  if p_flag = 'admin' then
    update public.profiles set is_admin = p_value, updated_at = now() where id = v_target;
  elsif p_flag = 'verified' then
    update public.profiles set is_verified = p_value, updated_at = now() where id = v_target;
  elsif p_flag = 'premium' then
    update public.profiles set is_premium = p_value, premium_until = null, updated_at = now() where id = v_target;
  elsif p_flag = 'mc_font' then
    update public.profiles set is_mc_font = p_value, updated_at = now() where id = v_target;
  else
    update public.profiles set is_banned = p_value, updated_at = now() where id = v_target;
  end if;
end;
$function$;
