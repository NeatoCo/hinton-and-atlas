# Hinton & Atlas — Secure Digital Fulfillment (review branch)

## Current state
The API routes and database schema are implemented in code but **not provisioned or activated**. The Hinton & Atlas Supabase project does not exist in the connected project list (2026-12-14). **Do not attach this to existing Bookzui, Here, Chris or MyDoorArt databases.** There are no approved 54-page digital masters, so no title is for sale. The production website remains unchanged.

## Runtime endpoints
- POST /api/checkout — requires a verified Supabase Auth Bearer token, a confirmed email, allowed Origin, a single SKU, and an explicitly approved/sale-enabled book. Creates a Stripe-hosted card checkout using server-sourced price. Denied by default.
- POST /api/stripe_webhook — verifies Stripe's signed raw payload with a 5-minute tolerance; on paid Checkout sessions, it binds the license to the authenticated buyer from the session's server-supplied metadata, snapshots approved master paths/hash values and records the unique Stripe session id. Replays are idempotent. Charge refunds revoke orders by payment intent. Disputes are prepared for revocation where payment_intent is present; expand and verify dispute handling before accepting real payments.
- GET /api/download?sku=HA-V01-ADL&format=digital_letter (or digital_a4) — requires a freshly validated Supabase Auth JWT matching the paid buyer. Rejects expired, revoked or refunded orders, downloads the approved PDF only from a private bucket, checks SHA-256, stamps the license on **all 54 pages** using scripts/render_proof.py, then increments an atomic five-download counter via PostgREST compare-and-swap. Returns the individualized PDF, not the master. Cache disabled. Default disabled.
- Existing scripts/render_proof.py remains the authoritative proof and digital license renderer; it **refuses** to license proof files, unknown pages, mismatched geometry, bad hashes, or masters lacking independent approval evidence.

## Dedicated infrastructure — not yet configured
1. Choose a dedicated Supabase organization/project for Hinton & Atlas; create it and confirm it is healthy. Never run these SQL statements in another business's project.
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
   - HA_ENABLE_CHECKOUT=0 (default, **do not activate**)
   - HA_ENABLE_DOWNLOADS=0 (default, **do not activate**)
   - HA_ALLOW_LIVE_PAYMENTS=0 (default, **do not activate**)
6. Register Stripe webhook only for payment events actually handled. Use **test mode** first. Confirm the buyer's Supabase user is verified/confirmed before checkout. The customer login and download library UI are not yet implemented, so a full buying experience is not ready.
7. Before opening checkout, test a paid test session end-to-end (webhook verified, one license only after duplicate event delivery, Letter and A4 ownership verification, watermark on every page, 5-download cap including concurrent requests, 72-hour expiration, revoked/refunded access, unauthorized users, malformed PDF and mismatched hash rejection). Test lost or late webhook delivery and refund/dispute race recovery; monitor and alert on failures.

## Licensing and privacy
- Do **not** display purchaser name in the PDF. Print discreet footer: HINTON & ATLAS | PERSONAL USE ONLY | LICENSE HA-<24 HEX>.
- The license maps to an order in private server-only storage. License identifier does not itself grant access.
- Both digital sizes belong to one SKU purchase and share the five-download limit.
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
