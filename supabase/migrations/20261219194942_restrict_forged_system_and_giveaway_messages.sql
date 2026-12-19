drop policy if exists messages_send_member on public.messages;
create policy messages_send_member
on public.messages
for insert
to authenticated
with check (
  sender_id = (select auth.uid())
  and body not like 'JUSTUS_CARD_GIFT:%'
  and private.can_post_to_conversation(conversation_id)
  and (
    kind in ('text','image','file','sticker','voice')
    or (
      kind = 'system'
      and (
        private.is_conversation_owner(conversation_id)
        or (
          body ~ '^(📞|📴|➕)'
          and exists (
            select 1 from public.conversations c
            where c.id = messages.conversation_id and c.type = 'group'
          )
        )
      )
    )
  )
);

drop policy if exists messages_edit_own on public.messages;
create policy messages_edit_own
on public.messages
for update
to authenticated
using (
  sender_id = (select auth.uid())
  and body not like 'JUSTUS_CARD_GIFT:%'
  and (
    kind in ('text','image','file','sticker','voice')
    or (
      kind = 'system'
      and (
        private.is_conversation_owner(conversation_id)
        or (
          body ~ '^(📞|📴|➕)'
          and exists (
            select 1 from public.conversations c
            where c.id = messages.conversation_id and c.type = 'group'
          )
        )
      )
    )
  )
)
with check (
  sender_id = (select auth.uid())
  and body not like 'JUSTUS_CARD_GIFT:%'
  and (
    kind in ('text','image','file','sticker','voice')
    or (
      kind = 'system'
      and (
        private.is_conversation_owner(conversation_id)
        or (
          body ~ '^(📞|📴|➕)'
          and exists (
            select 1 from public.conversations c
            where c.id = messages.conversation_id and c.type = 'group'
          )
        )
      )
    )
  )
);
