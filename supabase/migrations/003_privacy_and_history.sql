begin;
-- No raw PDF, resume text, JD, original finding prose or contact identifiers.
alter table public.analysis_usage add column history_deleted boolean not null default false;
create table public.analysis_history (
  user_id uuid not null references auth.users(id) on delete cascade,
  analysis_id uuid not null,
  created_at timestamptz not null default now(),
  counted boolean not null,
  plan text not null check (plan in ('free','plus')),
  summary jsonb not null check (jsonb_typeof(summary)='object' and octet_length(summary::text)<100000),
  primary key(user_id,analysis_id),
  foreign key(user_id,analysis_id) references public.analysis_usage(user_id,analysis_id) on delete cascade
);
create index history_recent_idx on public.analysis_history(user_id,created_at desc,analysis_id desc);
alter table public.analysis_history enable row level security;
create policy own_history on public.analysis_history for select to authenticated using ((select auth.uid())=user_id);
revoke all on public.analysis_history from public,anon,authenticated;
grant select on public.analysis_history to authenticated;
grant all on public.analysis_history to service_role;

-- Old cache entries may contain raw text. Purge on upgrading, without resetting quota.
delete from public.analysis_retry_cache;

create function public.resutruth_finish_with_history(p_user uuid,p_key uuid,p_lease uuid,p_success boolean,p_result jsonb,p_summary jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare v_result jsonb; v_row public.analysis_usage%rowtype; v_plan text := 'free';
begin
  perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
  select * into v_row from public.analysis_usage where user_id=p_user and analysis_id=p_key for update;
  -- A stale completion or delayed retry must not insert history or resurrect deletion.
  if not found or v_row.status<>'started' or v_row.lease is distinct from p_lease or v_row.lease_until<=now() then
    return jsonb_build_object('state',case when v_row.status='succeeded' then 'complete' else 'stale' end);
  end if;
  if p_summary is not null then
    if jsonb_typeof(p_summary) <> 'object' or
      (select count(*) from jsonb_object_keys(p_summary))<>9 or
      not (p_summary ?& array['version','target_role','experience_level','scores','assessed_weight','provisional','finding_summaries','ai_status','jd_provided']) or
      p_summary->>'version'<>'1' or jsonb_typeof(p_summary->'scores')<>'array' or
      jsonb_array_length(p_summary->'scores')>7 or
      jsonb_typeof(p_summary->'finding_summaries')<>'array' or jsonb_array_length(p_summary->'finding_summaries')>200
    then raise exception 'Invalid history summary'; end if;
    if exists(select 1 from public.subscriptions where user_id=p_user and plan='plus' and status='active' and period_start<=now() and period_end>now()) then v_plan:='plus'; end if;
  end if;
  v_result := public.resutruth_finish(p_user,p_key,p_lease,p_success,p_result);
  if p_summary is not null and not v_row.history_deleted and v_result->>'state' in ('complete','released') then
    insert into public.analysis_history(user_id,analysis_id,counted,plan,summary)
      values(p_user,p_key,p_success,v_plan,p_summary)
      on conflict(user_id,analysis_id) do update set counted=excluded.counted,plan=excluded.plan,summary=excluded.summary;
  end if;
  -- Deletion wins even if an explicitly retried released analysis completes later.
  if v_row.history_deleted then delete from public.analysis_retry_cache where usage_id=v_row.id; end if;
  return v_result;
end $$;

create function public.resutruth_history_list(p_user uuid,p_limit integer default 20,p_before uuid default null)
returns jsonb language sql security definer set search_path='' as $$
  select coalesce(jsonb_agg(to_jsonb(h)-'user_id' order by h.created_at desc,h.analysis_id desc),'[]'::jsonb)
  from (
    select * from public.analysis_history a where a.user_id=p_user and
      (p_before is null or (a.created_at,a.analysis_id) < (select b.created_at,b.analysis_id from public.analysis_history b where b.user_id=p_user and b.analysis_id=p_before))
    order by a.created_at desc,a.analysis_id desc limit greatest(1,least(p_limit,50))
  ) h;
$$;
create function public.resutruth_history_get(p_user uuid,p_key uuid)
returns jsonb language sql security definer set search_path='' as $$
  select to_jsonb(h)-'user_id' from public.analysis_history h where h.user_id=p_user and h.analysis_id=p_key;
$$;
create function public.resutruth_history_delete(p_user uuid,p_key uuid)
returns void language plpgsql security definer set search_path='' as $$
begin
  perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
  update public.analysis_usage set history_deleted=true where user_id=p_user and analysis_id=p_key;
  delete from public.analysis_retry_cache where usage_id in (select id from public.analysis_usage where user_id=p_user and analysis_id=p_key);
  delete from public.analysis_history where user_id=p_user and analysis_id=p_key;
end $$;
revoke all on function public.resutruth_finish_with_history(uuid,uuid,uuid,boolean,jsonb,jsonb) from public,anon,authenticated;
revoke all on function public.resutruth_history_list(uuid,integer,uuid) from public,anon,authenticated;
revoke all on function public.resutruth_history_get(uuid,uuid) from public,anon,authenticated;
revoke all on function public.resutruth_history_delete(uuid,uuid) from public,anon,authenticated;
grant execute on function public.resutruth_finish_with_history(uuid,uuid,uuid,boolean,jsonb,jsonb) to service_role;
grant execute on function public.resutruth_history_list(uuid,integer,uuid) to service_role;
grant execute on function public.resutruth_history_get(uuid,uuid) to service_role;
grant execute on function public.resutruth_history_delete(uuid,uuid) to service_role;
commit;
