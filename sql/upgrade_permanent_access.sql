-- OPTIONAL UPGRADE: only if the OLD five-download / 72-hour schema
-- was already installed in a dedicated Hinton & Atlas project.
-- Do not apply to any unrelated Supabase project.
begin;
alter table public.ha_store_orders
    drop constraint if exists ha_store_orders_downloads_check;
alter table public.ha_store_orders
    alter column downloads type bigint;
alter table public.ha_store_orders
    add constraint ha_store_orders_downloads_nonnegative check (downloads >= 0);
alter table public.ha_store_orders
    drop column if exists expires_at;
alter table public.ha_store_orders
    add column if not exists rate_window_started timestamptz not null default now();
alter table public.ha_store_orders
    add column if not exists rate_window_downloads integer not null default 0;
alter table public.ha_store_orders
    add constraint ha_store_orders_rate_window_downloads_check
        check (rate_window_downloads between 0 and 30);
commit;
-- Purchased access now survives indefinitely while status='paid'.
-- The total downloads counter is informational; rate_window_downloads is
-- throttled and resets per hour on a successful download.
