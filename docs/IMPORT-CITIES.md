# City source importer

The city database, not the former four-city seed, defines the release sequence. Adult and Junior are separate SKUs. The public catalog includes marketing metadata and format price proposals, not the underlying page text, source notes, image prompts or assets.

## Import procedure
1. Read both sheets through authorized Google Drive access using current tab metadata and bounded ranges. Collect header rows and all populated records from the same workbook revision. Keep the complete workbook export private.
2. Save a JSON object outside this repository: `{"cities":[["SKU_ID", "..."], ...], "places":[["Place_ID", "..."], ...]}`. The actual complete header rows are required; no invented columns.
3. Run `node scripts/import-cities.mjs /private/input.json catalog/books.json /private/import-output`.
4. Review private `qa.json` and `private_source.json`, including source row IDs and sequence conflicts. The generated `catalog.json` is a minimized marketing projection; do not add private source/QA files to the public repository.
5. Run `node scripts/test-import-cities.mjs` and `node scripts/validate-catalog.mjs` after replacing the catalog projection. Never overwrite approved production work: the importer refuses automatic reconciliation if a matching SKU contains art or masters.
6. The catalog's `artwork_pending` status means the source rows passed structural checks only; factual verification, artwork approval and cover approval still need to happen. `content_pending` means a structural issue or missing content. Neither is publishable.

## Prices
Digital $7.99 (both page sizes included in one purchase) is a proposal. The current spreadsheet's paperback and hardcover target prices are retained exactly as provided; final prices require margin review. Do not change pricing or activate checkout here.

## Development state
The first import reconciled the public catalog projection to 20 city/audience SKUs and 80 format records, with no masters and no published editions. Changes are held on a review branch to avoid disturbing the working production site. Source row content and the detailed QA results remain private. Subsequent work should start from this branch or its reviewed merge, not regenerate the old placeholder catalog.

No live Google Sheets credential or source export should be committed. This is a deterministic local JSON transformation, not an authenticated API synchronization service.
