# Hinton & Atlas — Secure Digital Fulfillment (review branch)

## Current state
The API routes and database schema are implemented in code but **not provisioned or activated**. The Hinton & Atlas Supabase project does not exist in the connected project list (2026-12-14). **Do not attach this to existing Bookzui, Here, Chris or MyDoorArt databases.** There are no approved 54-page digital masters, so no title is for sale. The production website remains unchanged.

## Runtime endpoints
- POST /api/checkout — requires a verified Supabase Auth Bearer token, a confirmed email, allowed Origin, a single SKU, and an explicitly approved/sale-enabled book. Creates a Stripe-hosted card checkout using server-sourced price. Denied by default.
- POST /api/stripe_webhook — verifies Stripe's signed raw payload with a 5-minute tolerance; on paid Checkout sessions, it binds the license to the authenticated buyer from the session's server-supplied metadata, snapshots approved master paths/hash values and records the unique Stripe session id. Replays are idempotent. Charge refunds revoke orders by payment intent. Disputes are prepared for revocation where payment_intent is present; expand and verify dispute handling before accepting real payments.
- POST /api/download_ticket — requires a valid Supabase Auth session and a paid, non-refunded order. Returns a **5-minute HMAC-signed download URL** bound to the order, buyer, SKU, and paper format. No original PDF file path or publicly accessible master link is returned.
- GET /api/download?ticket=... — revalidates the buyer's Supabase Auth session **and** the signed ticket, confirms that the order is still paid (not refunded or revoked), verifies the approved master SHA-256 from private storage, increments a server-side renewable hourly abuse counter atomically, and adds the unique license footer to every PDF page. Does not cap lifetime downloads or expire ownership. Cache disabled; signed ticket alone is not enough without authentication.
- Existing scripts/render_proof.py remains the authoritative proof and digital license renderer; it **refuses** to license proof files, unknown pages, mismatched geometry, bad hashes, or masters lacking independent approval evidence.

## Dedicated infrastructure — not yet configured
1. Choose a dedicated Supabase organization/project for Hinton & Atlas; create it and confirm it is healthy. If the OLD schema was previously installed, review and apply `sql/upgrade_permanent_access.sql` once instead of resetting paid orders. Never run these SQL statements in another business's project.
2. Inspect, approve, then apply sql/fulfillment.sql in that project. Keep public.ha_store_orders and public.ha_store_products inaccessible to browser roles (RLS on, no direct anon/auth grants), and bucket ha-approved-masters private. Check database/storage security advisors.
3. Upload independently verified **final** unwatermarked US Letter/A4 masters only into the private bucket. Confirm precisely 54 pages, 300-DPI art, approved source aesthetics, clean footer, matching hashes and signed approval evidence. Do not upload placeholder proofs.
4. Insert an approved product into ha_store_products using its existing catalog SKU (e.g. HA-V01-ADL), agreed final digital price in cents, and exact private paths and SHA-256 hashes. Leave sale_enabled=false until complete customer-flow tests pass and release is authorized.
5. Configure Vercel encrypted server-only environment variables, scoped to intended environment:
   - HA_SITE_ORIGIN=https://hintonandatlas.com
   - HA_SUPABASE_URL (dedicated project URL)
   - HA_SUPABASE_PUBLIC_KEY (publishable, used only by Auth user verification)
   - HA_SUPABASE_SECRET_KEY (modern sb_secret_ server key; never browser-exposed or logged). Legacy HA_SUPABASE_SERVICE_KEY is supported only as a compatibility fallback.
   - HA_STRIPE_SECRET_KEY=sk_test_... initially
   - HA_STRIPE_WEBHOOK_SECRET=whsec_... for this endpoint
   - HA_DOWNLOAD_SIGNING_KEY (at least 32 random bytes, server-only; rotate with coordinated invalidation of active five-minute tickets)
   - HA_ENABLE_CHECKOUT=0 (default, **do not activate**)
   - HA_ENABLE_DOWNLOADS=0 (default, **do not activate**)
   - HA_ALLOW_LIVE_PAYMENTS=0 (default, **do not activate**)
6. Register Stripe webhook only for payment events actually handled. Use **test mode** first. Confirm the buyer's Supabase user is verified/confirmed before checkout. The customer login and download library UI are not yet implemented, so a full buying experience is not ready.
7. Before opening checkout, test a paid test session end-to-end (webhook verified, one license only after duplicate event delivery, Letter and A4 ownership verification, watermark on every page, unlimited lifetime re-downloads, 5-minute signed-link expiration, hourly burst throttling (30 per purchased order), concurrent requests, revoked/refunded access, unauthorized users, malformed PDF and mismatched hash rejection). Test lost or late webhook delivery and refund/dispute race recovery; monitor and alert on failures.

## Licensing and privacy
- Do **not** display purchaser name in the PDF. Print discreet footer: HINTON & ATLAS | PERSONAL USE ONLY | LICENSE HA-<24 HEX>.
- The license maps to an order in private server-only storage. License identifier does not itself grant access.
- Both digital sizes belong to one SKU purchase, with unlimited re-downloads while the paid purchase remains valid. A **renewable 30-downloads-per-hour throttle per order** mitigates bulk abuse; it is not a lifetime cap. Customer ownership does not expire.
- The signed link is valid for **five minutes**, requires the authenticated purchaser's Bearer token, and never points directly to private storage. The customer library will request a new link whenever needed; an expired link does not revoke ownership.
- A customer library/browser implementation must fetch the signed URL using the active Supabase access token, then save the PDF Blob. Pasting the link into another browser session alone will fail.
- PDF controls are deterrence, **not absolute copy prevention**.
- Avoid downloading masters to persistent disk; Vercel function uses an ephemeral private temp directory.
- Do not persist raw user JWTs, Stripe secret keys, raw webhook bodies or customer email addresses in GitHub.
- Avoid email delivery of direct file URLs; buyer must authenticate in the future customer library.
- If checkout succeeds but license issuance fails, do not claim fulfillment. Recover payment via reconciliation, retry webhook, or refund; do not silently leave a paid customer locked out.

## Tests and release gates
- Install pinned dependencies: pip install -r requirements.txt.
- Run: python -m unittest discover -s tests -v
- Run existing PDF fixture tests with a private temp directory and proof scripts in scripts/.
- Validate the complete frontend build: node scripts/test-import-cities.mjs && node scripts/validate-catalog.mjs && node scripts/test-plan-book.mjs && node scripts/build-storefront.mjs.
- Confirm a Vercel **preview** build first. Do not merge until real browser visual checks, serverless runtime verification and threat review pass.
- No changes to DNS, checkout state, source Google Sheets, live Stripe, production deployment, KDP or master artwork are authorized by this implementation.
