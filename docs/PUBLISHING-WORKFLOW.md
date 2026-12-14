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

## Private digital fulfillment architecture (not implemented yet)
- Public catalog exposes only thumbnails, preview pages, price and availability; NEVER serve unlicensed, full-resolution masters.
- Stripe webhook verification is mandatory, and orders must be idempotent. Store orders/license IDs in a private server-side database. Don't trust client-provided payment success.
- Upon paid order, generate **a new personalized PDF for that license** using only the approved master; add a small bottom-margin line on every page: `HINTON & ATLAS © 2026 · PERSONAL USE ONLY · LICENSE HA-XXXXXXXX`.
- Do not include purchaser names in visible watermarks. Store license-to-order mapping privately. PDF metadata can provide secondary tracing, not primary security.
- Store personalized PDFs in private object storage, return short-lived signed links (72-hour customer access window; ideally much shorter individual storage URL TTL), and enforce five downloads server-side with optional support reset.
- Verify filename/path authorization against the logged-in purchaser; never trust a client-supplied storage key.
- Allow printing and don't promise that PDFs are copy-proof; licensed PDFs can still be redistributed or scanned.
- Protect payment/PII records under least-privilege service credentials, not browser-exposed keys.

## Launch pricing
- Digital (both Letter and A4 as **one purchase**): proposed $7.99.
- Amazon paperback: proposed $14.99, subject to actual print costs.
- Hardcover: unset until spine/printing/quality costs can be measured.
- Category or location does not determine completion or marketability.

## Current priority
1. St. Petersburg, FL
2. Buffalo, NY
3. Tampa, FL
4. Sarasota, FL

**As of this seed catalog, all four lack verified artwork/database content and are not ready to sell.** Subsequent runs must reconcile this status against actual approved source material instead of assuming it remains unavailable.
