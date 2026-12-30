# AeroScan AI Stage 2 implementation report

30 December 2026

## Result

Stage 2 is complete for passport scans. The synthetic matching case still returns score 3, level LOW and legacy recommendation APPROVE. Required evidence gaps still produce MANUAL_REVIEW with null score and level. Local reviewer selections have no external effect. All scores are uncalibrated prototype aids for human review.

The starting checkout already had the Stage 1 repairs and 20 backend tests. The brief quoted 14. No separate Stage 1 implementation report or browser harness was in the checkout. The supplied Stage 2 brief was already untracked and was left untouched.

## Architecture and rationale

Stage 1 used flat state. Extraction built VIZ and MRZ dictionaries, validation called TD3 functions, and one forensics node compared faces before running ELA. Two separate edges fed the supervisor. The router removed private keys before constructing the response.

Stage 2 keeps one compiled workflow. The router resolves a stateless handler. A generic protocol defines the type identifier, applicable checks, async extraction, normalization and validation. Only PassportHandler is registered. It supplies the original prompt and extraction schema to reusable Gemini transport, retains the printed observations and typed raw payload separately, and applies the existing TD3 services. Issuing country stays with decoded observations. No field is reconciled across sources.

```text
router -> extraction -> validation ------------------+
                     -> biometrics -> forensics -----+-> supervisor -> adapter
```

| Owner | Section | Result |
| --- | --- | --- |
| Router | input | Transient uploads, canonical type and original metadata |
| Extraction | document | Printed fields, typed passport payload and extraction status |
| Validation | validation | Decoded MRZ, check digits, field evidence and aggregate checks |
| Biometrics | biometrics | Comparison status, display score, similarity and optional document box |
| Forensics | forensics | ELA availability, measured score, heatmap, portrait status and anomaly evidence |
| Supervisor | assessment | Legacy policy output and brief |

Sections are optional until written. Each has one writer. Only flags, errors and node_trace use append reducers. No checkpointer, clients, model sessions or embeddings are stored in state. The biometrics node tries document-only detection once if comparison supplies no box. ELA continues without a box after expected failures. A face disagreement alone creates no image finding. Validation and biometrics can finish in either order within their superstep. Forensics follows that superstep. A single multi-source edge waits for validation and forensics before invoking the supervisor once. Unexpected failures retain the sanitized HTTP 500 path.

## Evidence and compatibility

Each check carries an ID, category, status, source, safe code and optional measurement. PASS and FAIL yield true and false. INCONCLUSIVE covers insufficient observations, ERROR covers processing failures, NOT_APPLICABLE covers unsupported checks and NOT_RUN covers skipped work. These four yield null. ELA availability describes whether a measurement exists. Only service findings supply anomaly evidence. There is no new ELA threshold.

The supervisor projects the typed observations and diagnostics into the unchanged passport policy. Document number, DOB, expiry and sex are compared. An observed mismatch remains false even alongside an unavailable field. The incomplete flag still prevents scoring. Complete tiers begin at 0, 20, 50 and 75.

The adapter explicitly maps the 24 Stage 1 keys. Raw MRZ remains internal and mrz_data stays null. Internal traces record five nodes. Public traces preserve the four legacy stages, with face work grouped under forensics. No frontend source changes were needed.

GET /health and multipart POST /api/scan/ retain their paths, file and selfie requirements, accepted JPEG/PNG formats, 10 MiB per-image limit and station_id echo. Omitted document_type selects passport and echoes null. Supported values use trimmed, case-insensitive lookup and echo the original input. The only intentional input change is HTTP 422 with detail "Unsupported document type." for explicitly unsupported or blank values after upload validation and before the graph.

## File inventory

Backend paths are relative to aeroscan-backend.

| Change | Files | Purpose |
| --- | --- | --- |
| Added | app/documents/base.py, app/documents/registry.py | Domain contract, normalized envelope and lookup |
| Added | app/documents/passport/handler.py, app/documents/passport/schema.py | Passport behavior and structured OCR configuration |
| Added | app/evidence.py | Shared evidence and nullable outcome mapping |
| Added | app/graph/nodes/biometrics_node.py, app/graph/assessment.py | Isolate face orchestration and pure policy |
| Added | app/schemas/response_adapter.py | Public projection |
| Modified | app/api/scan_router.py, app/schemas/api_models.py | Resolve type, invoke adapter and correct schema documentation |
| Modified | app/services/ocr_service.py | Parameterize structured transport and retain original extraction entry point |
| Modified | app/graph/state.py, app/graph/workflow.py, app/graph/nodes/__init__.py | Typed ownership, exports and synchronization |
| Modified | app/graph/nodes/extraction_node.py, app/graph/nodes/validation_node.py | Delegate to registered handler |
| Modified | app/graph/nodes/forensics_node.py, app/graph/nodes/supervisor_node.py | Separate image work and aggregate evidence for assessment |
| Modified | tests/test_scan.py | Update mock locations and concurrent branch test, add six regression tests |
| Modified | README.md, root AGENTS.md | API guidance, architecture and verification |
| Added | root AeroScan-Stage-2-Report.md | This report |

## Verification

| Check | Before changes | After changes |
| --- | --- | --- |
| Offline backend unittest suite | 20 passed | 26 passed |
| Node scan transformations | 4 passed | 4 passed |
| TypeScript and Next production build | Passed, 7 static pages | Passed, 7 static pages |
| Headless Edge synthetic scan iterations | 13 passed | 13 passed |
| Public contract | Stage 1 fixture plus four-field comparison map | Same fixture, 24 matching keys, 3 serialized samples type-checked |
| ESLint, Python compilation and diff whitespace | No separate baseline run | Passed |

Backend commands from aeroscan-backend

```powershell
uv sync --frozen
uv run --frozen python -m unittest discover -s tests -v
.venv/Scripts/python.exe -m compileall -q app
```

The sandbox initially denied access to the uv cache. The authorized rerun recreated the local environment from the frozen lock with Python 3.14.6. Tests use in-process ASGI, the compiled graph, synthetic TD3 fields, stubbed Gemini and face inference, and synthetic pixels for decoder and ELA checks. Coverage includes both concurrent completion orders, failure convergence, isolated concurrent requests, dispatch and pre-processing rejection, fallback count, nullable outcomes, score boundaries, upload errors and exclusion of private data. The original fixture was unchanged.

Frontend commands from aeroscan-frontend, except the clean install in a temporary directory containing copies of both npm manifests

```powershell
npm.cmd ci --offline --no-audit --no-fund
node --test tests/scan.test.mjs
npx.cmd --no-install tsc --noEmit
npx.cmd --no-install eslint --no-eslintrc --config "$check/lint.json" app components lib --ext .ts,.tsx
npm.cmd run build
npx.cmd --no-install tsc --strict --skipLibCheck --noEmit "$check/responses.ts"
```

Here `$check` denotes the temporary install directory. The isolated install preserved the existing project dependency tree used by the builds. No checked-in ESLint configuration was present. The temporary lint.json extended next/core-web-vitals. A temporary responses.ts combined lib/types.ts with three typed assignments of actual mocked ASGI JSON for complete, mixed missing/mismatched and combined outage cases. Node emitted a module-type warning and npm reported existing package deprecations. No manifest or lockfile changed.

Browser verification used a temporary Node harness running `node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3197` and headless Edge through a debugging pipe. It intercepted scan fetches and simulated camera capture with a canvas stream and permission failure with upload fallback. The first baseline harness attempt stalled on a static canvas. Repeated frame drawing fixed the simulation. Both runs covered a complete scan and heatmap, six tier boundaries, four incomplete cases, HTTP error and retry, with reset between cases. Final checks also asserted unavailable messages and the local secondary inspection banner. This was a replacement harness, with no claim of exact equivalence to the unavailable Stage 1 script. Root verification used `git status --short`, `git diff` and `git diff --check`.

## Limits and stopping point

No functional scope deviations were required. Frozen dataclasses and TypedDict sections complement the existing Pydantic OCR and API schemas. The branch-order test now controls validation and biometrics because LangGraph finishes the superstep before starting forensics. Future document types would require explicit typed results, adapter and policy review. Passport scoring does not apply by default to another type.

Live Gemini, real camera hardware, face models, external services, Docker and deployment were not exercised. Browser and backend verification were separate. No production readiness, model quality, liveness or authoritative verification is established. Authentication, privacy controls, retention, licensing and calibration remain unresolved for real use. Dashboard and database screens remain mock views.

No new document types, biometric capabilities, model changes, database, embedding persistence, RAG, verification integrations or automated actions were introduced. No Stage 3 work, commit, push or deployment was performed.
