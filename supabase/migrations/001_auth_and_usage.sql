begin;
-- Run once in Supabase SQL Editor. No secrets or resume PDFs are stored here.
create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text,
  created_at timestamptz not null default now()
);
create table public.subscriptions (
  user_id uuid primary key references auth.users(id) on delete cascade,
  plan text not null default 'free' check (plan in ('free','plus')),
  status text not null default 'inactive' check (status in ('inactive','active','cancelled')),
  period_start timestamptz,
  period_end timestamptz,
  check (period_end is null or period_start < period_end)
);
create table public.analysis_usage (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  analysis_id uuid not null,
  input_digest text not null check (length(input_digest)=64),
  status text not null check (status in ('started','succeeded','released')),
  created_at timestamptz not null default now(),
  completed_at timestamptz,
  billing_period date not null,
  lease uuid,
  lease_until timestamptz,
  unique(user_id, analysis_id)
);
create index usage_period_idx on public.analysis_usage(user_id,billing_period,status);
-- Private short-lived retry cache, NOT history. Only server-side RPCs can access it.
create table public.analysis_retry_cache (
  usage_id uuid primary key references public.analysis_usage(id) on delete cascade,
  result jsonb not null,
  expires_at timestamptz not null
);
alter table public.profiles enable row level security;
alter table public.subscriptions enable row level security;
alter table public.analysis_usage enable row level security;
alter table public.analysis_retry_cache enable row level security;
create policy own_profile on public.profiles for select to authenticated using ((select auth.uid())=id);
create policy own_subscription on public.subscriptions for select to authenticated using ((select auth.uid())=user_id);
create policy own_usage on public.analysis_usage for select to authenticated using ((select auth.uid())=user_id);
revoke all on public.profiles,public.subscriptions,public.analysis_usage,public.analysis_retry_cache from public,anon,authenticated;
grant select on public.profiles,public.subscriptions,public.analysis_usage to authenticated;
grant all on public.profiles,public.subscriptions,public.analysis_usage,public.analysis_retry_cache to service_role;

create function public.resutruth_purge_retry_cache() returns void
language sql security definer set search_path='' as $$
  delete from public.analysis_retry_cache where expires_at <= now();
$$;

create function public.resutruth_account(p_user uuid,p_email text,p_free_limit integer,p_plus_limit integer)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
  v_period date := date_trunc('month',now() at time zone 'UTC')::date;
  v_plan text := 'free'; v_limit integer; v_used integer; v_pending integer;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
  insert into public.profiles(id,email) values(p_user,p_email)
    on conflict(id) do update set email=coalesce(excluded.email,public.profiles.email);
  perform public.resutruth_purge_retry_cache();
  update public.analysis_usage set status='released',lease=null,lease_until=null
    where user_id=p_user and status='started' and lease_until<=now();
  if exists(select 1 from public.subscriptions where user_id=p_user and plan='plus'
    and status='active' and period_start<=now() and period_end>now()) then v_plan:='plus'; end if;
  v_limit := case when v_plan='plus' then p_plus_limit else p_free_limit end;
  select count(*) filter(where status='succeeded'),count(*) filter(where status='started')
    into v_used,v_pending from public.analysis_usage where user_id=p_user and billing_period=v_period;
  return jsonb_build_object('plan',v_plan,'used',v_used,'limit',v_limit,'in_progress',v_pending,
    'period_start',v_period,'period_end',(v_period+interval '1 month')::date,'timezone','UTC');
end $$;

create function public.resutruth_reserve(p_user uuid,p_key uuid,p_digest text,p_free_limit integer,p_plus_limit integer)
returns jsonb language plpgsql security definer set search_path='' as $$
declare
  v_account jsonb; v_row public.analysis_usage%rowtype; v_result jsonb;
  v_period date := date_trunc('month',now() at time zone 'UTC')::date;
  v_lease uuid := gen_random_uuid();
begin
  -- Same lock for snapshot/reserve/finish, across all workers and devices.
  perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
  v_account := public.resutruth_account(p_user,null,p_free_limit,p_plus_limit);
  select * into v_row from public.analysis_usage where user_id=p_user and analysis_id=p_key;
  if found then
    if v_row.input_digest<>p_digest then return jsonb_build_object('state','conflict'); end if;
    if v_row.status='succeeded' then
      select result into v_result from public.analysis_retry_cache where usage_id=v_row.id and expires_at>now();
      if v_result is not null then return jsonb_build_object('state','replay','result',v_result); end if;
      return jsonb_build_object('state','expired');
    end if;
    if v_row.status='started' then return jsonb_build_object('state','busy'); end if;
  end if;
  if (v_account->>'used')::int+(v_account->>'in_progress')::int >= (v_account->>'limit')::int then
    if (v_account->>'used')::int < (v_account->>'limit')::int then return jsonb_build_object('state','busy'); end if;
    return v_account || jsonb_build_object('state','limit');
  end if;
  insert into public.analysis_usage(user_id,analysis_id,input_digest,status,billing_period,lease,lease_until)
    values(p_user,p_key,p_digest,'started',v_period,v_lease,now()+interval '10 minutes')
    on conflict(user_id,analysis_id) do update set status='started',billing_period=v_period,
      lease=v_lease,lease_until=now()+interval '10 minutes',completed_at=null;
  return jsonb_build_object('state','reserved','lease',v_lease);
end $$;

create function public.resutruth_finish(p_user uuid,p_key uuid,p_lease uuid,p_success boolean,p_result jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare v_row public.analysis_usage%rowtype;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
  select * into v_row from public.analysis_usage where user_id=p_user and analysis_id=p_key for update;
  if not found then return jsonb_build_object('state','stale'); end if;
  if v_row.status='succeeded' then return jsonb_build_object('state','complete'); end if;
  if v_row.status<>'started' or v_row.lease<>p_lease or v_row.lease_until<=now() then
    return jsonb_build_object('state','stale');
  end if;
  update public.analysis_usage set status=case when p_success then 'succeeded' else 'released' end,
    completed_at=case when p_success then now() else null end,lease=null,lease_until=null where id=v_row.id;
  if p_success then
    if p_result is null then raise exception 'Successful completion needs a retry result'; end if;
    insert into public.analysis_retry_cache values(v_row.id,p_result,now()+interval '15 minutes')
      on conflict(usage_id) do nothing;
  end if;
  return jsonb_build_object('state',case when p_success then 'complete' else 'released' end);
end $$;

-- RPCs are backend-only. In particular, users cannot grant Plus, set a quota, or complete a usage row.
revoke all on function public.resutruth_account(uuid,text,integer,integer) from public,anon,authenticated;
revoke all on function public.resutruth_reserve(uuid,uuid,text,integer,integer) from public,anon,authenticated;
revoke all on function public.resutruth_finish(uuid,uuid,uuid,boolean,jsonb) from public,anon,authenticated;
revoke all on function public.resutruth_purge_retry_cache() from public,anon,authenticated;
grant execute on function public.resutruth_account(uuid,text,integer,integer) to service_role;
grant execute on function public.resutruth_reserve(uuid,uuid,text,integer,integer) to service_role;
grant execute on function public.resutruth_finish(uuid,uuid,uuid,boolean,jsonb) to service_role;
grant execute on function public.resutruth_purge_retry_cache() to service_role;

commit;
