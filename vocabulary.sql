create table public.vocab_events (
 owner uuid default auth.uid() references auth.users on delete cascade not null,
 id text not null,
 created timestamptz default now() not null,
 payload jsonb not null,
 primary key(owner,id)
);
alter table public.vocab_events enable row level security;
revoke all on public.vocab_events from anon, authenticated;
grant select,insert on public.vocab_events to authenticated;
create policy own_read on public.vocab_events for select to authenticated using (auth.uid()=owner);
create policy own_add on public.vocab_events for insert to authenticated with check (auth.uid()=owner);

create index vocab_chronology on public.vocab_events(owner,created,id);
