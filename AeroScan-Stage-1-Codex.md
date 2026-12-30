# AeroScan AI | Stage 1 implementation brief for Codex

**Implement Stage 1 in the current repository.** Stabilize the existing passport scan from upload to results, fix the defects below, and make the existing code easier to change. Run the checks, review the diff, and report the results. Stop after Stage 1.

## Scope

Keep FastAPI, LangGraph, Gemini extraction, the current face comparison and document forensics services, and the Next.js interface. Preserve the existing scan journey and visual design. Make small changes with a testable purpose.

Exclude new biometrics, document types, models, external data sources, internal record matching, databases, vector storage, RAG, authentication, new endpoints, dashboard features, infrastructure and UI redesigns. Leave mock pages separate from the real scan. Skip speculative interfaces, placeholder modules and broad dependency upgrades.

## 1. Establish the baseline

- Read applicable repository instructions, inspect Git status and preserve unrelated work. Check the current source and tests before editing. Record pre-existing failures.
- The uploaded ZIP contains a scoring supervisor. Earlier foundation notes describe a later review-only version. Inspect the checked-out supervisor, response schema, tests and UI together. Reuse fixes already present. Do not apply an earlier patch wholesale or overwrite repository instructions.
- Save a synthetic example of a complete scan as a regression fixture. Record the route, response fields, decision behavior and displayed result. Use deterministic service doubles for external calls and model inference.
- Keep `GET /health` and multipart `POST /api/scan/` compatible. Preserve required `file` and `selfie`, optional `document_type` and `station_id`, existing validation limits, response names and supported formats. Never return the uploaded image bytes in JSON.

## 2. Repair the existing scan

Paths below are relative to `aeroscan-backend/` or `aeroscan-frontend/`. Follow equivalent modules if the checkout has moved them.

### Printed fields and machine-readable zone (MRZ)

Inspect `app/services/ocr_service.py`, `app/services/mrz_service.py` and `app/graph/nodes/validation_node.py`.

- Preserve readable printed fields when MRZ transcription is incomplete. Validate the TD3 structure before running checksums. Distinguish unreadable input from a completed checksum that fails.
- Keep the current comparison set of document number, birth date, expiry date and sex. Normalize and compare once on the backend. Blank or missing values on either side make that comparison unavailable. Require all four comparisons to succeed for an overall pass.
- Preserve any observed mismatch even if another field is missing. Return a failed comparison for an observed mismatch, an inconclusive result for incomplete data with no mismatch, and a pass only for complete agreement. Keep names and other display-only fields outside this rule.
- Reuse existing evidence fields when available. Otherwise use the existing nullable result fields and flags, adding only the minimal optional per-field status data needed to prevent duplicate logic in the client. Keep the Python schema and TypeScript types aligned.

### Face comparison and document forensics

Inspect `app/graph/nodes/forensics_node.py` and the existing face and error level analysis (ELA) services.

- A service error, missing face or unusable capture must remain distinguishable from a completed comparison that found a mismatch. Leave unavailable measurements null and provide a concise reason.
- An ELA error must never become a measured tampering score of 100 or 0. Preserve valid results from other checks. Keep the existing portrait bounding-box fallback and heatmap behavior when available.
- Keep the underlying algorithms, model configuration and similarity thresholds unchanged. A face mismatch alone does not establish image tampering.

### Supervisor and response

Inspect `app/graph/nodes/supervisor_node.py`, `app/graph/state.py` and `app/schemas/api_models.py`.

- Keep decision rules in one testable backend function or the existing evidence service. The supervisor should gather results and delegate. Remove fallback values that turn processing errors into evidence.
- **For a scoring checkout**, preserve existing weights, thresholds and decisions on complete scans. For the uploaded version, the risk bands begin at 0, 20, 50 and 75. Use the backend result directly for display.
- **For a review-only checkout**, retain null aggregate scores and manual review. Do not restore automatic decisions or their controls.
- **For an incomplete required check**, use `MANUAL_REVIEW` with the reason and null aggregate score and level. Preserve completed findings. Keep request validation errors and unexpected execution failures on their existing HTTP error paths. Document the changed incomplete-scan behavior.

### Scan interface

Inspect `lib/scan-transform.ts`, `lib/utils.ts`, `lib/types.ts`, `app/scan/page.tsx`, `ExtractedData.tsx`, `RiskScorePanel.tsx` and `DecisionBanner.tsx` under the relevant frontend directories.

- Render server-provided field outcomes, risk level and recommendation. Remove the scan screen's independent 35/70 thresholds. Rounding is for display only. Preserve unrelated mock-page behavior.
- Distinguish unavailable, unexamined, matched and mismatched fields. Avoid success text for skipped checks, a zero score for missing results, and a clean-forensics message after an error.
- Keep local actions separate from backend recommendations. Remove claims of saved cases, notifications or completed clearance where no such operation exists. Clear stale results and errors on reset or retry.

## 3. Keep the architecture small

Keep the current graph order. Extraction feeds parallel validation and forensics, then the supervisor runs once after both finish. Preserve additive flags, errors and trace entries. Keep face comparison and ELA coordinated where the latter uses portrait coordinates.

| Area | Responsibility |
|---|---|
| FastAPI router | Validate uploads, invoke the workflow and serialize the public response |
| LangGraph nodes | Coordinate work and return partial state updates |
| Existing services | Perform extraction, comparison and image analysis |
| Backend policy | Interpret completed and unavailable checks consistently |
| Next.js | Capture input and present backend findings |

Prefer extracting a small function over reorganizing folders. Consolidate duplicated settings only where touched. Replace ad hoc prints in changed paths with appropriate logging. Keep raw images, extracted values, filenames, credentials and provider error bodies out of logs. Sanitize client-facing exceptions. Avoid storing scans or changing model providers.

## 4. Verify before handoff

Use synthetic data only. Run offline tests through the real graph and API with external service calls stubbed. Check both the API response and the rendered result where applicable.

| Regression case | Expected result |
|---|---|
| Complete matching passport and selfie | Existing complete-scan policy and response preserved |
| All four printed comparison fields blank | Inconclusive, manual review, no claim of agreement |
| One mismatch plus one missing field | Actual mismatch retained, missing field marked unavailable, manual review |
| Missing or malformed MRZ | Printed data retained, skipped checks clearly identified |
| Valid structure with incorrect checksum | Completed checksum failure recorded separately from extraction errors |
| OCR timeout, face error or ELA error, individually and together | No synthetic scores or mismatches, surviving results preserved |
| Graph branches finish in either order | Both updates retained, supervisor runs once, no state leaks between scans |
| Scoring checkout at 19.99, 20, 49.99, 50, 74.99 and 75 | UI reflects backend tiers, including critical, regardless of rounding |
| Review-only checkout or null score | No fabricated zero, risk tier or automated clearance |
| Empty, unsupported, oversized or missing upload | Existing HTTP validation behavior preserved, graph skipped |
| Scan, reset, retry after error | No previous findings remain on screen |

Use the checkout's lockfiles and existing tools. In `aeroscan-backend/`, run `uv sync --frozen` and `uv run --frozen python -m unittest discover -s tests -v` when using unittest. Use the repository's runner if different. In `aeroscan-frontend/`, run `npm ci`, `npx tsc --noEmit`, configured noninteractive lint and tests, then `npm run build`. Confirm the scan page with a synthetic response in a browser where available. Run `git diff --check` from the root.

**Completion report** — Summarize fixes by file, which baseline was present, any response semantics changed, commands and outcomes, and remaining blockers. Distinguish mocked integration tests from live provider or camera verification. Report skipped checks explicitly. Keep later-stage ideas out of the implementation.
