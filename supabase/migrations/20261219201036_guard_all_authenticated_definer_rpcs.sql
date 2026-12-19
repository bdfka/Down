do $$
declare frec record; v_def text; v_pos integer;
begin
  for frec in
    select p.oid,n.nspname,p.proname
    from pg_proc p
    join pg_namespace n on n.oid=p.pronamespace
    join pg_language l on l.oid=p.prolang
    where n.nspname='public'
      and p.prosecdef
      and l.lanname='plpgsql'
      and has_function_privilege('authenticated',p.oid,'execute')
      and p.proname<>'justus_get_runtime_status'
      and position('private.can_use_app()' in pg_get_functiondef(p.oid))=0
  loop
    v_def:=pg_get_functiondef(frec.oid);
    v_pos:=strpos(upper(v_def),'BEGIN');
    if v_pos=0 then
      raise exception 'Could not locate body for public.%',frec.proname;
    end if;
    v_def:=overlay(
      v_def placing E'BEGIN\n  if not private.can_use_app() then raise exception ''Доступ к приложению ограничен''; end if;'
      from v_pos for 5
    );
    execute v_def;
  end loop;
end;
$$;
