create table public.eng_events (
 owner uuid default auth.uid() references auth.users on delete cascade not null,
 id text not null,
 created timestamptz default now() not null,
 payload jsonb not null,
 primary key(owner,id)
);
alter table public.eng_events enable row level security;
revoke all on public.eng_events from anon, authenticated;
grant select,insert on public.eng_events to authenticated;
create policy own_read on public.eng_events for select to authenticated using (auth.uid()=owner);
create policy own_add on public.eng_events for insert to authenticated with check (auth.uid()=owner);
