do $$
declare
  p record;
  v_sql text;
  v_names text[] := array[
    'attachments_create',
    'bots_create_owner','bots_update_owner',
    'call_participants_add_self','calls_create_member','call_signals_send',
    'members_add','conversations_create','conversations_update_owner',
    'down_bot_messages_owner_insert','down_bots_owner_insert','down_bots_owner_update',
    'messages_edit_own','reactions_add_self',
    'shorts_insert_own','shorts_update_own','shorts_comments_insert_own',
    'shorts_follows_insert_own','shorts_likes_insert_own','shorts_reposts_insert_own','shorts_shares_insert_own',
    'sticker_packs_create_self','sticker_packs_update_self','stickers_create_self'
  ];
begin
  for p in
    select * from pg_policies
    where schemaname='public' and policyname = any(v_names)
  loop
    v_sql := format('alter policy %I on %I.%I',p.policyname,p.schemaname,p.tablename);
    if p.qual is not null then
      v_sql := v_sql || format(' using (private.can_use_app() and (%s))',p.qual);
    end if;
    if p.with_check is not null then
      v_sql := v_sql || format(' with check (private.can_use_app() and (%s))',p.with_check);
    end if;
    execute v_sql;
  end loop;
end;
$$;
