do $$
declare p record; v_sql text;
begin
  select * into p from pg_policies
  where schemaname='public' and tablename='down_bot_threads' and policyname='down_bot_threads_owner_all';
  if found then
    v_sql:=format('alter policy %I on %I.%I',p.policyname,p.schemaname,p.tablename);
    if p.qual is not null then v_sql:=v_sql||format(' using (private.can_use_app() and (%s))',p.qual); end if;
    if p.with_check is not null then v_sql:=v_sql||format(' with check (private.can_use_app() and (%s))',p.with_check); end if;
    execute v_sql;
  end if;
end;
$$;
