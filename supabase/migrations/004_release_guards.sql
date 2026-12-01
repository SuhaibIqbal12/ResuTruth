begin;
-- A reservation crossing UTC calendar months must be retried against the new quota.
create or replace function public.resutruth_finish(p_user uuid,p_key uuid,p_lease uuid,p_success boolean,p_result jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare v_row public.analysis_usage%rowtype;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
  select * into v_row from public.analysis_usage where user_id=p_user and analysis_id=p_key for update;
  if not found then return jsonb_build_object('state','stale'); end if;
  if v_row.status='succeeded' then return jsonb_build_object('state','complete'); end if;
  if v_row.status<>'started' or v_row.lease is distinct from p_lease or v_row.lease_until<=now() then
    return jsonb_build_object('state','stale');
  end if;
  if p_success and v_row.billing_period<>date_trunc('month',now() at time zone 'UTC')::date then
    update public.analysis_usage set status='released',lease=null,lease_until=null where id=v_row.id;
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

-- Limit abusive failed/cancelled analyses separately from monthly successful credits.
alter table public.profiles add column request_window_start timestamptz;
alter table public.profiles add column request_window_count integer not null default 0 check(request_window_count>=0);
create or replace function public.resutruth_reserve(p_user uuid,p_key uuid,p_digest text,p_free_limit integer,p_plus_limit integer)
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

  update public.profiles set request_window_start=now(),request_window_count=0
    where id=p_user and (request_window_start is null or request_window_start<=now()-interval '10 minutes');
  if (select request_window_count from public.profiles where id=p_user)>=10 then
    return jsonb_build_object('state','rate_limit');
  end if;
  update public.profiles set request_window_count=request_window_count+1 where id=p_user;
  insert into public.analysis_usage(user_id,analysis_id,input_digest,status,billing_period,lease,lease_until)
    values(p_user,p_key,p_digest,'started',v_period,v_lease,now()+interval '10 minutes')
    on conflict(user_id,analysis_id) do update set status='started',billing_period=v_period,
      lease=v_lease,lease_until=now()+interval '10 minutes',completed_at=null;
  return jsonb_build_object('state','reserved','lease',v_lease);
end $$;

-- Hosted startup must refuse a database missing the release's quota guards.
create function public.resutruth_release_check() returns jsonb
language sql security definer set search_path='' as $$ select jsonb_build_object('schema_version',4); $$;
revoke all on function public.resutruth_release_check() from public,anon,authenticated;
grant execute on function public.resutruth_release_check() to service_role;
commit;
