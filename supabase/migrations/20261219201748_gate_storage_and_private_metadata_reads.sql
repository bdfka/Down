do $$
declare p record; v_sql text;
begin
  for p in
    select * from pg_policies
    where schemaname='storage'
      and tablename='objects'
      and cmd in ('INSERT','UPDATE')
      and roles::text ilike '%authenticated%'
      and position('private.can_use_app()' in coalesce(qual,'')||coalesce(with_check,''))=0
  loop
    v_sql:=format('alter policy %I on storage.objects',p.policyname);
    if p.qual is not null then
      v_sql:=v_sql||format(' using (private.can_use_app() and (%s))',p.qual);
    end if;
    if p.with_check is not null then
      v_sql:=v_sql||format(' with check (private.can_use_app() and (%s))',p.with_check);
    end if;
    execute v_sql;
  end loop;
end;
$$;

alter policy down_files_read on storage.objects
using (
  private.can_use_app()
  and bucket_id='down-files'
  and (
    (storage.foldername(name))[1]=auth.uid()::text
    or private.can_access_attachment(name)
  )
);

alter policy attachments_read on public.attachments
using (
  private.can_use_app()
  and (
    owner_id=auth.uid()
    or (conversation_id is not null and private.is_conversation_member(conversation_id))
  )
);

alter policy members_read on public.conversation_members
using (
  private.can_use_app()
  and (
    user_id=auth.uid()
    or private.is_conversation_member(conversation_id)
    or private.is_conversation_owner(conversation_id)
  )
);
