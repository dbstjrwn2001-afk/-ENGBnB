-- Optional, only for explicit removal of a learner's own writing memory.
-- Execute as migration owner. No data is deleted by applying this file.
begin;
create or replace function public.forget_writing(writing_id text)
returns void language plpgsql security definer set search_path = ''
as $$
declare learner uuid := auth.uid();
begin
  if learner is null or not exists (
    select 1 from public.eng_events where owner=learner and id=writing_id
      and payload->>'kind'='영작 분석'
  ) then raise exception 'Unknown memory'; end if;
  with cards as (
    select id from public.eng_events where owner=learner and payload->>'kind'='개인 코치'
      and (payload->'refs' ? writing_id or payload->>'event_id'=writing_id)
  )
  delete from public.eng_events e where e.owner=learner and (
    e.id=writing_id or e.id in (select id from cards)
    or (e.payload->>'kind'='판단 접수' and e.id in (select 'claim-'||id from cards))
    or (e.payload->>'kind' in ('평가 제외','평가 복원','추천 수락','맞춤 복습','분석 보류','추천 거절','나중에')
      and (e.payload->>'ref'=writing_id or e.payload->>'ref' in (select id from cards)
        or e.payload->>'recommendation' in (select id from cards)))
  );
end;
$$;
revoke all on function public.forget_writing(text) from public,anon;
grant execute on function public.forget_writing(text) to authenticated;
commit;
