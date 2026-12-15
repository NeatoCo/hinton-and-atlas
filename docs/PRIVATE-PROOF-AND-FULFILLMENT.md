# Private proof and digital fulfillment — development handoff

## Offline proof renderer

Install pinned test dependencies in a private Python environment: `python -m pip install -r requirements-proof.txt`. Use Python 3.10+.

Run the tested proof renderer against a private planner JSON, private assets directory, and a new private output file:

    python scripts/render_proof.py /private/book-plan.json paperback /private/assets /private/book-proof.pdf

Formats: paperback (106 pages), digital_letter (54), digital_a4 (54). Hardcover deliberately rejected. Each proof has a NOT FOR SALE footer; missing artwork is explicitly marked. Text overflow, unsupported geometry, asset traversal, hash mismatches, nonbinary artwork, and sub-300 effective DPI are rejected. All artwork stays in its planned safe rectangle, with the 27pt footer below it. Proof fonts are basic Helvetica; production requires separate embedded-font, glyph, line, coloring-region, image fidelity, print margin and cover checks. Verify the Junior art target independently. These proofs are not final masters.

## Tests

    mkdir -m 700 /tmp/ha-proof-tests
    python scripts/test_render_proof.py /tmp/ha-proof-tests
    python scripts/test_mock_fulfillment.py

Both tests passed locally against exact checked-in code on December 14, 2026. Synthetic fixtures only: three PDF formats, missing-art labeling, hash and approval refusal, all-page Letter license overlay and immutable source master. Independently raster-compared all 54 synthetic Letter pages; zero pixel differences outside the bottom 27pt. A4 proof passed, but A4 license overlay still requires a dedicated raster test. Mock ledger tests verify duplicate refusal, expiry, buyer/SKU matching and concurrent five-download limit. Vercel builds only the static storefront; no proof data, PDF outputs or ledger are served there.

## License overlay and fulfillment

`license_pdf` is an offline primitive requiring a format-specific trusted approval record with final PDF review, verified footer clearance, explicit release authorization, evidence and exact SHA-256. Never accept those flags from a browser or buyer. The proof renderer cannot generate a licensable master. Review the stamped copy for font embedding, metadata, PDF accessibility and print quality before launch. An opaque license ID goes in the footer of every page; no purchaser name or email appears. The mark is traceability, not DRM.

`MockLedger` accepts synthetic test orders/identities only; stores hashed random tokens, unique order and license IDs, expiration and an atomic redemption count. It returns an entitlement ID, not a public file URL. It is not a production endpoint, not connected to Stripe, not a durable serverless database, and not yet wired to personalized artifact generation. The five-redemption cap and 72-hour window are working policies to review. The direct PDF and mock ledger functions must remain private; never add them to the storefront output.

## Before launch

- For each SKU: independently resolve every place, source claim, artwork asset, rights, approval and cover; verify distinct Adult/Junior layouts and all 50 locked images. Source-row completion is not art completion. Obtain final editorial review and physical proof.
- KDP: verify current official trim, gutter, paper, page count, bleed, cover and binding requirements, embedded fonts, print preview, AI disclosure and rights. Calculate margins using actual print cost at the source-sheet paperback $9.99 and hardcover price; the prior $14.99 paperback is a proposed alternative only. Hardcover remains blocked. Do not upload or submit without authorization.
- Stripe test mode only: design server-side verified webhook with signature, replay protection, event/order idempotency and price/SKU validation. Use authenticated purchaser identity, durable private DB with access controls, private object storage and scoped short-lived download streaming/signed URLs. Bind master hash, SKU and format to order; verify both Letter and A4 entitlements; authorize before generation, and define atomic download consumption, retry/refund/revocation/support behavior. Do not accept client assertions of payment or approval.
- End-to-end tests required: duplicate and out-of-order webhooks, unpaid/refunded order denial, buyer isolation, signed URL expiry, unauthorized SKU/format, private storage ACLs, failed render/download retry, licensing correctness and recovery. No live payment configuration is authorized.
- Keep draft PR and preview only until visual parity and all release gates are met. No private sheet extracts, illustrations, orders, approved masters, generated proofs or tokens in Git or dist.

Current source audit: 20 SKUs, 850 rows; three Adult sequences have duplicates and six Junior SKUs have no rows. St. Petersburg Adult/Junior each have 50 source slots, but no locked approved final artwork. Private title-only layout proofs were generated for both across all three formats; all 100 art slots are marked missing. They are not products.
