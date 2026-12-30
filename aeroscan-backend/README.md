# Passport scan API

`POST /api/scan/` accepts multipart `file` and `selfie` images (JPEG or PNG, up to 10 MiB each). Optional `document_type` and `station_id` are echoed. `GET /health` checks process availability.

## Stage 1 response semantics

- A completed request can return HTTP 200 with incomplete checks. Read `flags`, `errors` and `risk_brief`. An unavailable checksum, incomplete four-field comparison, unavailable face match or unavailable ELA produces `MANUAL_REVIEW` with null `risk_score` and `risk_level`. Completed findings remain available.
- `field_cross_check_results` contains `document_number`, `dob`, `expiry` and `sex`. Each value is true for agreement, false for disagreement or null for unavailable. The entire map is null when the MRZ cannot be decoded. Names and other display fields are outside the comparison.
- `field_cross_check_passed` is false for any observed disagreement, even when another comparison is unavailable. Otherwise it is true for four matches and null for incomplete data. Mismatch strings identify fields without embedding extracted values.
- Missing or malformed TD3 data leaves readable printed fields available. Skipped checksums return null. An incorrect check digit on a structurally valid MRZ returns false. The legacy `mrz_data` key returns null. Use `mrz_decoded` for parsed fields.
- Unavailable face measurements and unavailable tampering scores return null. A completed face mismatch returns false. The heatmap and document portrait coordinates can still be available when face comparison fails.
- Complete scans retain the original scoring policy. Risk bands start at 0, 20, 50 and 75. Use the server level and recommendation directly. Reviewer selections exist only in the current browser view.

## Offline regression checks

Run `uv sync --frozen` and `uv run --frozen python -m unittest discover -s tests -v` here. The synthetic fixture in `tests/complete_scan.json` records the original scoring response and display, with raw MRZ text omitted. The tests generate synthetic check digits in memory and stub provider calls and face inference.

From `aeroscan-frontend`, run `node --test tests/scan.test.mjs` with Node 24 for the display transformations.
