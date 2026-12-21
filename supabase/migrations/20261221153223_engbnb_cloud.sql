-- Run after schema.sql, vocabulary.sql and v3_memory.sql.
begin;
create index if not exists eng_chronology on public.eng_events(owner,created,id);
create schema if not exists eng_private;
revoke all on schema eng_private from public, anon;
grant usage on schema eng_private to authenticated;
create table public.eng_usage (
 owner uuid not null references auth.users on delete cascade,
 day date not null, calls int not null check(calls between 1 and 50),
 primary key(owner,day)
);
alter table public.eng_usage enable row level security;
revoke all on public.eng_usage from public,anon,authenticated;
grant select on public.eng_usage to authenticated;
create policy my_usage on public.eng_usage for select to authenticated using ((select auth.uid())=owner);

create function eng_private.reserve_call() returns int language plpgsql security definer set search_path='' as $$
declare n int;
begin
 insert into public.eng_usage as u values(auth.uid(), (now() at time zone 'utc')::date, 1)
 on conflict(owner,day) do update set calls=u.calls+1 where u.calls<50
 returning calls into n;
 return coalesce(n,0);
end $$;
create function public.eng_reserve_call() returns int language sql security invoker set search_path=''
 as $$select eng_private.reserve_call()$$;

create function eng_private.remove_me() returns boolean language plpgsql security definer set search_path='' as $$
begin
 delete from auth.users where id=auth.uid();
 return found;
end $$;
create function public.eng_remove_me() returns boolean language sql security invoker set search_path=''
 as $$select eng_private.remove_me()$$;

alter function public.forget_writing(text) set schema eng_private;
create function public.forget_writing(writing_id text) returns void language sql security invoker set search_path=''
 as $$select eng_private.forget_writing(writing_id)$$;
revoke all on function eng_private.reserve_call(),eng_private.remove_me(),eng_private.forget_writing(text),
 public.eng_reserve_call(),public.eng_remove_me(),public.forget_writing(text) from public,anon;
grant execute on function eng_private.reserve_call(),eng_private.remove_me(),eng_private.forget_writing(text),
 public.eng_reserve_call(),public.eng_remove_me(),public.forget_writing(text) to authenticated;
commit;
