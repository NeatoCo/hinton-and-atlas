-- Hinton & Atlas store schema: run ONLY in a dedicated Hinton & Atlas Supabase project.
-- Never run in the existing Bookzui/Here/MyDoorArt/Chris projects.
create extension if not exists pgcrypto;

create table if not exists public.ha_store_products (
 sku text primary key,
 title text not null,
 price_cents integer not null check (price_cents > 0),
 currency text not null default 'usd' check (currency = 'usd'),
 sale_enabled boolean not null default false,
 approved_letter_path text,
 approved_letter_sha256 text,
 approved_a4_path text,
 approved_a4_sha256 text,
 approval_evidence_ref text,
 approved_at timestamptz,
 updated_at timestamptz not null default now(),
 constraint approved_products_complete check (
   not sale_enabled or (
    approved_at is not null and approval_evidence_ref is not null
    and approved_letter_path is not null and approved_a4_path is not null
    and approved_letter_sha256 ~ '^[a-f0-9]{64}$'
    and approved_a4_sha256 ~ '^[a-f0-9]{64}$'
   )
 )
);

create table if not exists public.ha_store_orders (
 id uuid primary key default gen_random_uuid(),
 stripe_session_id text not null unique,
 stripe_payment_intent_id text,
 buyer_id uuid not null references auth.users(id),
 sku text not null references public.ha_store_products(sku),
 license_id text not null unique check (license_id ~ '^HA-[A-F0-9]{24}$'),
 paid_amount_cents integer not null check (paid_amount_cents > 0),
 currency text not null default 'usd' check (currency='usd'),
 status text not null default 'paid' check (status in ('paid','refunded','revoked')),
 letter_path text not null,
 letter_sha256 text not null check (letter_sha256 ~ '^[a-f0-9]{64}$'),
 a4_path text not null,
 a4_sha256 text not null check (a4_sha256 ~ '^[a-f0-9]{64}$'),
 approval_evidence_ref text not null,
 paid_at timestamptz not null default now(),
 -- Purchased access does not expire; refunded/revoked orders lose access.
 downloads bigint not null default 0 check (downloads >= 0),
 -- Abuse control is an hourly rate window, not a lifetime download allowance.
 rate_window_started timestamptz not null default now(),
 rate_window_downloads integer not null default 0 check (rate_window_downloads between 0 and 30)
);
create index if not exists ha_store_orders_customer_idx
 on public.ha_store_orders(buyer_id,sku,paid_at desc);
create index if not exists ha_store_orders_payment_intent_idx
 on public.ha_store_orders(stripe_payment_intent_id);

-- Database and storage deny direct browser API access; only server-side
-- service credentials may process payments and personalized books.
alter table public.ha_store_products enable row level security;
alter table public.ha_store_orders enable row level security;
revoke all on public.ha_store_products from public, anon, authenticated;
revoke all on public.ha_store_orders from public, anon, authenticated;
grant select, insert, update on public.ha_store_products to service_role;
grant select, insert, update on public.ha_store_orders to service_role;

insert into storage.buckets (id,name,public)
values ('ha-approved-masters','ha-approved-masters',false)
on conflict (id) do update set public=false;
-- Do not create storage.objects policies permitting anon/authenticated access.
-- Upload approved masters to this private bucket using a restricted backoffice
-- process, not from the browser. Never put masters in Git or Vercel /public.
