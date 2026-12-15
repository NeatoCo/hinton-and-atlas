# Hinton & Atlas — production and security workflow

## Source of truth
- `catalog/books.json` contains **planned** titles, not finished books. `catalog/schema.json` describes the normalized interchange format for incoming city/content data.
- Import content from the user's authoritative database after identifying exact records and rights; never replace the user's approved illustrations.
- `node scripts/validate-catalog.mjs` checks basic referential integrity and rejects any published edition missing a master file. For full JSON Schema checks use a validator supporting draft 2020-12.
- Do not infer completion from the existence of a title, concept cover, or empty illustration list.

## Required book gates
1. Verify all **50 distinct illustrations** and accompanying landmark or subject titles; verify factual text and source references.
2. Verify artwork provenance, publishing rights, and AI content disclosure as applicable to the platform.
3. Obtain editorial/art approval, attach the approved cover and final illustration assets, and confirm page sequence.
4. Digital: one artwork page per illustration, editorial text above artwork where appropriate, US Letter and A4, **no backing pages**. Keep artwork print-friendly.
5. Amazon paperback: 50 right-hand artwork pages, matching left-hand backing pages, front matter; verify total pages, printer margins, trim/bleed, PDF embedded fonts, barcode and cover spine using KDP's live requirements. Do not assume 104 pages until generated.
6. Hardcover: separate cover/spine/trim, binding and page layout review; do not simply relabel the paperback PDF.
7. Validate exported files visually; inspect multiple spreads, including the first, middle and last artwork. Verify text and bleed on both sizes.
8. Only after proofing and approval set edition status to `approved`. Do not submit to KDP or open live checkout without authorization and end-to-end verification.

## Private digital fulfillment architecture (code implemented; infrastructure inactive)
- Public catalog exposes only thumbnails, preview pages, price and availability; NEVER serve unlicensed, full-resolution masters.
- Stripe webhook verification is mandatory, and orders must be idempotent. Store orders/license IDs in a private server-side database. Don't trust client-provided payment success.
- Upon paid order, generate **a new personalized PDF for that license** using only the approved master; add a small bottom-margin line on every page: `HINTON & ATLAS © 2026 · PERSONAL USE ONLY · LICENSE HA-XXXXXXXX`.
- Do not include purchaser names in visible watermarks. Store license-to-order mapping privately. PDF metadata can provide secondary tracing, not primary security.
- Keep only independently approved unwatermarked masters in private storage; at download time generate a personalized PDF for the signed-in buyer. Issue **5-minute HMAC-signed download links** tied to the buyer and order. Purchase access remains permanent while the order is paid, with **no total download cap**. Enforce an anti-abuse limit of 30 redemptions per order per hour, automatically resetting, not a lifetime cap.
- Verify filename/path authorization against the logged-in purchaser; never trust a client-supplied storage key.
- Allow printing and don't promise that PDFs are copy-proof; licensed PDFs can still be redistributed or scanned.
- Protect payment/PII records under least-privilege service credentials, not browser-exposed keys.

## Launch pricing
- Digital (both Letter and A4 as **one purchase**): proposed $7.99.
- Amazon paperback: proposed $14.99, subject to actual print costs.
- Hardcover: unset until spine/printing/quality costs can be measured.
- Category or location does not determine completion or marketability.

## Current priority
1. St. Petersburg, FL — separate Adult and Junior
2. Buffalo, NY — separate Adult and Junior
3. Miami, FL — separate Adult and Junior; reconcile duplicated rows
4. Continue Denver, Seattle, Chicago, New Orleans, Nashville, Boston, San Diego in canonical sheet order

**The canonical source is the linked Google Sheet, not this document.** No approved final artwork/PDF masters have been verified for release. Use `docs/CITY-DATABASE-SOURCE.md` and the latest import QA before creating books, and do not enable checkout or KDP submission without verified approvals.
