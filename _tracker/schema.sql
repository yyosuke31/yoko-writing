-- CFP学習トラッカーの保存先。SupabaseのSQL Editorに貼って1回実行する（再実行しても記録は消えない）。

create table if not exists public.tracker_docs (
  user_id uuid not null default auth.uid() references auth.users (id) on delete cascade,
  collection text not null check (collection in ('meta', 'books', 'problems', 'tasks', 'logs')),
  id text not null check (length(id) between 1 and 100),
  data jsonb not null check (jsonb_typeof(data) = 'object'),
  updated_at timestamptz not null default now(),
  primary key (user_id, collection, id)
);

-- ログインした本人の行だけを読み書きできるようにする
alter table public.tracker_docs enable row level security;
revoke all on public.tracker_docs from anon, authenticated;
grant select, insert, update, delete on public.tracker_docs to authenticated;

drop policy if exists "own rows" on public.tracker_docs;
create policy "own rows" on public.tracker_docs
  for all to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- 渡した項目だけを書き換える。スマホとPCで別の項目を変えても、互いに消さない
create or replace function public.tracker_merge(p_collection text, p_id text, p_patch jsonb)
returns void
language sql
security invoker
set search_path = ''
as $$
  insert into public.tracker_docs as t (collection, id, data)
  values (p_collection, p_id, p_patch)
  on conflict (user_id, collection, id)
  do update set data = t.data || excluded.data, updated_at = now();
$$;
revoke all on function public.tracker_merge(text, text, jsonb) from public, anon;
grant execute on function public.tracker_merge(text, text, jsonb) to authenticated;
