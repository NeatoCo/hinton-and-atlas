# Canonical city catalog source — Google Sheets

**Workbook:** https://docs.google.com/spreadsheets/d/1m5fhwTrJActfx2A6zuPZ9h5gACo_m-37Asyr9j5mwDM/edit
**Source account:** Primary Google Drive connection (not Neato Company Drive).

## Tabs
- `Cities_Catalog` (sheetId `0`): **one SKU for each Adult or Junior edition**, with `SKU_ID`, `Vol_Num`, `City`, `State`, `Edition`, `Series_Name`, `Amazon_Title`, `Amazon_Subtitle`, `Cover_Headline`, `Cover_Subhead`, `Target_PB_Price`, `Target_HC_Price`, `Upload_Week`, `Places_Target`, `Places_Populated`, `Production_Status`.
- `Places_Database` (sheetId `1232322649`): **one row per coloring-page concept**, keyed by `Place_ID` and referencing `SKU_ID`. Fields include `Place_Num`, `Chapter_Num`, `Chapter_Title`, `Place_Name`, `Neighborhood_Area`, coordinates, `Blurb_2_Sentence`, `Kid_Challenge_Or_Fact`, `Image_Prompt_Notes`, `Wikimedia_Query`, `Art_Status`, and `QA_Status`.

## Observed catalog snapshot (2026-12-14)
20 SKU rows spanning **10 cities**, each with Adult and Junior editions. Volumes 01–10 in source order: St. Petersburg FL, Buffalo NY, Miami FL, Denver CO, Seattle WA, Chicago IL, New Orleans LA, Nashville TN, Boston MA, San Diego CA. This **supersedes** the manually invented placeholder ordering in `catalog/books.json`; Tampa and Sarasota may be future candidates but **not** part of this sheet's current release schedule.

Adult and Junior are separate products, each needing distinct illustration sets, artwork approvals and print masters. A source-row status such as `Places Sourced` or `QA_Status=Verified` indicates **content/places sourcing only**: it does not mean art exists or publication is ready. The St. Petersburg Adult sample showed `Art_Status=Queued` and Junior showed `Art_Status=Pending`.

## Import contract
1. Read metadata and exact tab headers each run. Work on bounded ranges and paginate within actual populated rows. Do not change the sheet unless specifically instructed.
2. Key each book by **source `SKU_ID`**, not city name. Preserve separate Adult and Junior products, `Vol_Num`, all titles/subtitles, target Amazon paperback/hardcover prices, and uploaded production status.
3. Link `Places_Database.SKU_ID` to `Cities_Catalog.SKU_ID`; preserve `Place_ID`, row/order, chapter, source text, coordinates, prompt notes and QA status.
4. Validate row counts per SKU, duplicates, gaps in `Place_Num`, mismatch between `Places_Populated` and actual row counts, and `Edition` mismatches. **Miami Adult shows Places_Populated=100 against Places_Target=50** in the catalog; investigate before production.
5. Treat content as provisional factual sourcing pending editorial verification. Source facts and local history must be checked before publishing.
6. Cross-check artwork asset references in the approved project files; never substitute a speculative/generated image for an approved original. Absence of an asset means blocked art production, not a completed page.
7. Keep original Google Sheet read-only and implement a repeatable validated transformation into version-controlled storefront data. Log source read time and exceptions.
8. Keep planned digital $7.99 as a working proposal; actual source sheet specifies Amazon paperback $9.99 and hardcover $16.99–$17.99 by SKU. These disagree with an earlier $14.99 paperback recommendation; **preserve source prices, flag the difference for commercial approval, and do not silently override either**.
9. Keep checkout and KDP publication disabled until actual book files pass QA and user approval.

## Immediate priorities
1. Reconcile `catalog/books.json` to this sheet, including 20 Adult/Junior SKUs.
2. Resolve St. Petersburg Adult and Junior separately, then Buffalo Adult and Junior, followed by the sheet's release schedule.
3. Implement a deterministic importer + tests; do not paste or publish confidential workbook content unnecessarily.
