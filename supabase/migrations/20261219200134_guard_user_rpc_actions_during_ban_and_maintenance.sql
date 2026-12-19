do $$
declare
  frec record;
  v_def text;
  v_pos integer;
  v_names text[] := array[
    'buy_card_listing','cancel_card_listing','claim_welcome_card','create_card_listing',
    'gift_collection_card','melt_collection_card','refresh_card_evolution',
    'casino_spin','transfer_diviki','werw_create_giveaway','werw_join_giveaway',
    'werw_get_giveaways','werw_customize_card','werw_process_due_giveaways',
    'justus_tree_event_claim_daily_activity','justus_tree_event_daily_activity',
    'justus_tree_event_hang_ornament','justus_tree_event_light_tree',
    'justus_tree_event_open_box','justus_tree_event_state','justus_tree_event_set_enabled',
    'admin_adjust_wallet','admin_set_profile_flag',
    'admin_live_stats','admin_update_bot','admin_update_system_bot','admin_list_all_bots'
  ];
begin
  for frec in
    select n.nspname,pr.oid,pr.proname
    from pg_proc pr join pg_namespace n on n.oid=pr.pronamespace
    join pg_language l on l.oid=pr.prolang
    where n.nspname in ('public','private')
      and pr.proname = any(v_names)
      and l.lanname='plpgsql'
      and pr.prokind='f'
  loop
    v_def := pg_get_functiondef(frec.oid);
    if position('private.can_use_app()' in v_def)=0 then
      v_pos := strpos(upper(v_def),'BEGIN');
      if v_pos=0 then
        raise exception 'Could not locate function body BEGIN for %.%',frec.nspname,frec.proname;
      end if;
      v_def := overlay(
        v_def placing E'BEGIN\n  if not private.can_use_app() then raise exception ''Доступ к приложению ограничен''; end if;'
        from v_pos for 5
      );
      execute v_def;
    end if;
  end loop;
end;
$$;
