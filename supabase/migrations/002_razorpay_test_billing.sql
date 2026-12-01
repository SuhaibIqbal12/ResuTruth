begin;
-- Entitlements remain separate from provider lifecycle. No raw card/customer payloads.
alter table public.subscriptions add column billing_source text not null default 'manual';
alter table public.subscriptions add column provider_subscription_id text;
create table public.billing_intents (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
 request_id uuid not null, mode text not null default 'test' check(mode='test'),
 provider_key_id text not null check(provider_key_id like 'rzp_test_%'),
 provider_plan_id text not null, provider_subscription_id text unique,
 amount integer not null check(amount>0), currency text not null check(currency='INR'), cycles integer not null check(cycles between 1 and 120),
 state text not null default 'creating' check(state in('creating','ready','failed')),
 provider_status text not null default 'created' check(provider_status in('created','authenticated','active','pending','halted','paused','resumed','cancelled','completed','expired')),
 provider_period_start timestamptz, provider_period_end timestamptz,
 cancel_state text not null default 'none' check(cancel_state in('none','requesting','scheduled','confirmed')),
 sync_version bigint not null default 0, applied_version bigint not null default 0,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 unique(user_id,request_id)
);
create table public.billing_payments (
 provider_payment_id text primary key, intent_id uuid not null references public.billing_intents(id) on delete cascade,
 provider_invoice_id text not null unique, amount integer not null, currency text not null,
 period_start timestamptz not null, period_end timestamptz not null check(period_end>period_start),
 status text not null check(status in('verified','revoked')),
 verified_at timestamptz not null default now()
);
create table public.billing_revocations (
 provider_payment_id text primary key, intent_id uuid not null references public.billing_intents(id) on delete cascade,
 recorded_at timestamptz not null default now()
);
create table public.billing_events (
 event_id text primary key, body_hash text not null unique, event_type text not null,
 subscription_id text, payment_id text, occurred_at bigint not null,
 state text not null default 'pending' check(state in('pending','processing','done','ignored','dead')),
 attempts integer not null default 0, next_attempt_at timestamptz not null default now(),
 lease uuid, locked_until timestamptz, created_at timestamptz not null default now()
);
create index billing_event_queue on public.billing_events(state,next_attempt_at);
alter table public.billing_intents enable row level security;
alter table public.billing_payments enable row level security;
alter table public.billing_events enable row level security;
alter table public.billing_revocations enable row level security;
revoke all on public.billing_intents,public.billing_payments,public.billing_events,public.billing_revocations from public,anon,authenticated;
grant all on public.billing_intents,public.billing_payments,public.billing_events,public.billing_revocations to service_role;

create function public.billing_begin(p_user uuid,p_key uuid,p_plan text,p_key_id text,p_amount integer,p_currency text,p_cycles integer)
returns jsonb language plpgsql security definer set search_path='' as $$
declare v public.billing_intents%rowtype;
begin
 perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
 if exists(select 1 from public.subscriptions where user_id=p_user and status='active' and plan='plus' and period_start<=now() and period_end>now()) then
  return jsonb_build_object('action','already_plus');
 end if;
 select * into v from public.billing_intents where user_id=p_user and
  (request_id=p_key or provider_status not in('cancelled','completed','expired')) order by created_at desc limit 1;
 if found then
  if v.state='failed' and v.provider_subscription_id is null then
   update public.billing_intents set state='creating',updated_at=now() where id=v.id returning * into v;
   return jsonb_build_object('action','create','intent',to_jsonb(v));
  end if;
  return jsonb_build_object('action','reuse','intent',to_jsonb(v));
 end if;
 insert into public.billing_intents(user_id,request_id,provider_plan_id,provider_key_id,amount,currency,cycles)
 values(p_user,p_key,p_plan,p_key_id,p_amount,p_currency,p_cycles) returning * into v;
 return jsonb_build_object('action','create','intent',to_jsonb(v));
end $$;
create function public.billing_create_failed(p_intent uuid) returns void
language sql security definer set search_path='' as $$
 update public.billing_intents set state='failed',updated_at=now() where id=p_intent and state='creating' and provider_subscription_id is null;
$$;
create function public.billing_lookup(p_user uuid,p_intent uuid,p_subscription text)
returns jsonb language sql security definer set search_path='' as $$
 select to_jsonb(b) from public.billing_intents b where (p_user is null or b.user_id=p_user)
 and (p_intent is null or b.id=p_intent) and (p_subscription is null or b.provider_subscription_id=p_subscription)
 order by b.created_at desc limit 1;
$$;
create function public.billing_bind(p_intent uuid,p_subscription text,p_plan text,p_key_id text)
returns jsonb language plpgsql security definer set search_path='' as $$
declare v public.billing_intents%rowtype;
begin
 select * into v from public.billing_intents where id=p_intent for update;
 if not found or v.provider_plan_id<>p_plan or v.provider_key_id<>p_key_id or
  (v.provider_subscription_id is not null and v.provider_subscription_id<>p_subscription) then raise exception 'Billing binding mismatch'; end if;
 update public.billing_intents set provider_subscription_id=p_subscription,state='ready',updated_at=now() where id=p_intent returning * into v;
 return to_jsonb(v);
end $$;
create function public.billing_sync_begin(p_intent uuid) returns bigint
language sql security definer set search_path='' as $$
 update public.billing_intents set sync_version=sync_version+1 where id=p_intent returning sync_version;
$$;
create function public.billing_recompute(p_user uuid) returns void
language plpgsql security definer set search_path='' as $$
declare v record;
begin
 select p.period_start,p.period_end,b.provider_subscription_id into v from public.billing_payments p
 join public.billing_intents b on b.id=p.intent_id where b.user_id=p_user and p.status='verified'
 and p.period_start<=now() and p.period_end>now() order by p.period_end desc limit 1;
 if found then
  insert into public.subscriptions(user_id,plan,status,period_start,period_end,billing_source,provider_subscription_id)
  values(p_user,'plus','active',v.period_start,v.period_end,'razorpay_test',v.provider_subscription_id)
  on conflict(user_id) do update set plan='plus',status='active',period_start=excluded.period_start,
   period_end=excluded.period_end,billing_source='razorpay_test',provider_subscription_id=excluded.provider_subscription_id;
 else
  update public.subscriptions set status='inactive' where user_id=p_user and billing_source='razorpay_test';
 end if;
end $$;
create function public.billing_apply(p_intent uuid,p_version bigint,p_status text,p_start timestamptz,p_end timestamptz,p_proofs jsonb,p_revoked jsonb)
returns jsonb language plpgsql security definer set search_path='' as $$
declare v public.billing_intents%rowtype; proof jsonb; pid text;
begin
 select * into v from public.billing_intents where id=p_intent;
 if not found then raise exception 'Unknown billing intent'; end if;
 perform pg_advisory_xact_lock(hashtextextended(v.user_id::text,0));
 select * into v from public.billing_intents where id=p_intent for update;
 if p_version>=v.applied_version then
  update public.billing_intents set provider_status=case when provider_status in('cancelled','completed','expired') then provider_status else p_status end,
   provider_period_start=p_start,provider_period_end=p_end,applied_version=p_version,
   cancel_state=case when p_status='cancelled' then 'confirmed' else cancel_state end,updated_at=now() where id=p_intent;
 end if;
 for proof in select * from jsonb_array_elements(p_proofs) loop
  if (proof->>'amount')::int<>v.amount or proof->>'currency'<>v.currency then raise exception 'Price mismatch'; end if;
  insert into public.billing_payments(provider_payment_id,intent_id,provider_invoice_id,amount,currency,period_start,period_end,status)
  values(proof->>'payment_id',p_intent,proof->>'invoice_id',v.amount,v.currency,(proof->>'start')::timestamptz,(proof->>'end')::timestamptz,case when exists(select 1 from public.billing_revocations where provider_payment_id=proof->>'payment_id') then 'revoked' else 'verified' end)
  on conflict(provider_payment_id) do nothing; -- A revoked payment can never be resurrected by delayed evidence.
 end loop;
 for pid in select jsonb_array_elements_text(p_revoked) loop
  insert into public.billing_revocations(provider_payment_id,intent_id) values(pid,p_intent) on conflict do nothing;
  update public.billing_payments set status='revoked' where intent_id=p_intent and provider_payment_id=pid;
 end loop;
 perform public.billing_recompute(v.user_id);
 return jsonb_build_object('state','applied');
end $$;
create function public.billing_cancel_begin(p_user uuid,p_intent uuid) returns jsonb
language plpgsql security definer set search_path='' as $$
declare v public.billing_intents%rowtype;
begin
 perform pg_advisory_xact_lock(hashtextextended(p_user::text,0));
 select * into v from public.billing_intents where id=p_intent and user_id=p_user for update;
 if not found then raise exception 'Unknown billing intent'; end if;
 if v.cancel_state<>'none' then return jsonb_build_object('action','existing','intent',to_jsonb(v)); end if;
 update public.billing_intents set cancel_state='requesting',updated_at=now() where id=v.id returning * into v;
 return jsonb_build_object('action','cancel','intent',to_jsonb(v));
end $$;
create function public.billing_cancel_state(p_user uuid,p_intent uuid,p_state text)
returns void language plpgsql security definer set search_path='' as $$
begin
 if p_state not in('none','requesting','scheduled') then raise exception 'Invalid cancellation state'; end if;
 update public.billing_intents set cancel_state=p_state,updated_at=now() where user_id=p_user and id=p_intent and cancel_state<>'confirmed';
end $$;
create function public.billing_enqueue(p_id text,p_hash text,p_type text,p_subscription text,p_payment text,p_occurred bigint)
returns jsonb language plpgsql security definer set search_path='' as $$
begin
 if exists(select 1 from public.billing_events where event_id=p_id and body_hash<>p_hash) then raise exception 'Webhook event hash mismatch'; end if;
 insert into public.billing_events(event_id,body_hash,event_type,subscription_id,payment_id,occurred_at)
 values(p_id,p_hash,p_type,p_subscription,p_payment,p_occurred) on conflict do nothing;
 return jsonb_build_object('state','accepted');
end $$;
create function public.billing_claim() returns jsonb
language plpgsql security definer set search_path='' as $$
declare v public.billing_events%rowtype;
begin
 update public.billing_events set state='dead',lease=null,locked_until=null where state='processing' and locked_until<=now() and attempts>=10;
 select * into v from public.billing_events where (state='pending' and next_attempt_at<=now()) or
  (state='processing' and locked_until<=now()) order by created_at limit 1 for update skip locked;
 if not found then return null; end if;
 update public.billing_events set state='processing',attempts=attempts+1,lease=gen_random_uuid(),locked_until=now()+interval '300 seconds'
 where event_id=v.event_id returning * into v;
 return to_jsonb(v);
end $$;
create function public.billing_event_finish(p_id text,p_lease uuid,p_state text) returns void
language plpgsql security definer set search_path='' as $$
begin
 if p_state not in('done','ignored','retry') then raise exception 'Invalid event completion'; end if;
 update public.billing_events set state=case when p_state='retry' then case when attempts>=10 then 'dead' else 'pending' end else p_state end,
  next_attempt_at=now()+make_interval(secs=>least(3600,(power(2,least(attempts,10))*5)::int)),lease=null,locked_until=null
 where event_id=p_id and lease=p_lease and state='processing';
end $$;
-- Every helper is service-only, including claim/recompute. No client may upgrade itself.
do $$ declare f record; begin
 for f in select oid::regprocedure as name from pg_proc where pronamespace='public'::regnamespace and proname like 'billing_%' loop
  execute 'revoke all on function '||f.name||' from public,anon,authenticated';
  execute 'grant execute on function '||f.name||' to service_role';
 end loop;
end $$;
commit;
