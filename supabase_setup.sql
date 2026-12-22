-- Chạy trong Supabase Dashboard > SQL Editor.
-- QUAN TRỌNG: Authentication > Providers > Email: TẮT "Confirm email"
-- (app dùng email giả username@users.n1app.local nên không xác thực qua mail được).

create table if not exists public.progress (
  user_id   uuid not null references auth.users(id) on delete cascade,
  item_id   text not null,
  book      text not null default '',
  correct   boolean not null default false,
  attempts  int not null default 0,
  last_seen timestamptz not null default now(),
  primary key (user_id, item_id)
);

alter table public.progress enable row level security;

drop policy if exists "own rows select" on public.progress;
drop policy if exists "own rows insert" on public.progress;
drop policy if exists "own rows update" on public.progress;
drop policy if exists "own rows delete" on public.progress;

create policy "own rows select" on public.progress
  for select using (auth.uid() = user_id);
create policy "own rows insert" on public.progress
  for insert with check (auth.uid() = user_id);
create policy "own rows update" on public.progress
  for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own rows delete" on public.progress
  for delete using (auth.uid() = user_id);
