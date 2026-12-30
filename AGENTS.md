# AGENTS.md — AeroScan AI

## 1. Purpose and scope

This is the repository-level handoff for coding agents (including Codex). It describes the uploaded AeroScan AI source snapshot reviewed on 2026-12-29. The source in the working checkout is authoritative if it changes. This file is context, not authorization to implement every item in the roadmap.

AeroScan AI (currently branded “Sentry Gate” in parts of the frontend) is a prototype AI-assisted identity-document screening and forensic review application. It combines document text extraction, machine-readable-zone (MRZ) integrity checks, document/selfie face comparison, image anomaly analysis and a rule-based risk recommendation for a human reviewer. It is not a validated border-control product or an authoritative identity or fraud determination system.

**Current owner request:** understand the existing architecture first. Do not implement additional features, change dependencies, refactor or deploy until a separate task is given. The owner has expressed future interest in biometric features, facial geometric/golden-ratio measurements, eye color, embedding persistence and retrieval-augmented generation (RAG). The details and priorities are not yet agreed.

## 2. Repository map

```text
AeroScan-AI/
├── AGENTS.md                         # this handoff (to be added at root)
├── aeroscan-backend/
│   ├── app/
│   │   ├── main.py                   # FastAPI setup, dotenv, CORS, health
│   │   ├── api/
│   │   │   └── scan_router.py        # multipart scan endpoint
│   │   ├── schemas/
│   │   │   └── api_models.py         # public Pydantic API contract
│   │   ├── graph/
│   │   │   ├── state.py              # shared typed state and list reducers
│   │   │   ├── workflow.py           # graph construction and compilation
│   │   │   └── nodes/
│   │   │       ├── __init__.py       # exports four node functions
│   │   │       ├── extraction_node.py
│   │   │       ├── validation_node.py
│   │   │       ├── forensics_node.py
│   │   │       └── supervisor_node.py
│   │   └── services/
│   │       ├── ocr_service.py        # Gemini structured image extraction
│   │       ├── mrz_service.py        # deterministic TD3 decoding/checks
│   │       ├── face_service.py       # SCRFD + ArcFace ONNX comparison
│   │       └── ela_services.py       # ELA, boundary and noise analysis
│   ├── pyproject.toml                # uv dependency definition, Python >=3.14
│   ├── uv.lock
│   ├── requirements.txt              # alternate, unpinned pip dependencies
│   ├── .python-version               # 3.14
│   ├── Dockerfile
│   ├── .dockerignore
│   └── README.md                     # currently empty
└── aeroscan-frontend/
    ├── app/
    │   ├── layout.tsx                # shared sidebar and app shell
    │   ├── globals.css
    │   ├── page.tsx                  # dashboard (mock data)
    │   ├── scan/page.tsx             # live API screening workflow
    │   ├── database/page.tsx         # mock records and search input
    │   └── settings/page.tsx         # static settings
    ├── components/
    │   ├── DocumentUpload.tsx
    │   ├── SelfieCapture.tsx
    │   ├── ScanningState.tsx
    │   ├── AIViewer.tsx
    │   ├── ExtractedData.tsx
    │   ├── RiskScorePanel.tsx
    │   ├── DecisionBanner.tsx
    │   ├── ScansTable.tsx
    │   ├── Sidebar.tsx
    │   ├── Topbar.tsx
    │   └── StatCard.tsx
    ├── lib/
    │   ├── api.ts                    # backend fetch client
    │   ├── types.ts                  # TS contracts/view models
    │   ├── scan-transform.ts         # response -> UI data
    │   ├── mock-data.ts              # fixtures, not stored cases
    │   └── utils.ts                  # display helpers, risk tiers
    ├── package.json / package-lock.json
    ├── next.config.mjs
    ├── tailwind.config.ts / postcss.config.js
    ├── tsconfig.json
    ├── .env.example
    └── README.md                     # stale frontend-only demo instructions
```

No application database, ORM, schema migrations, vector store, retrieval layer, authentication module, or first-party automated test suite was found in the source snapshot. Generated directories and dependency trees are not application source. The uploaded ZIP also contains `.git`, `.venv`, `node_modules`, build/cache files, and a backend `.env`; do not distribute these unnecessarily. Secret values were not inspected or copied into this file.

## 3. Architecture and boundaries

- Frontend: Next.js 14.2.35 App Router, React 18, TypeScript, Tailwind CSS, Lucide, Recharts and clsx. No separate frontend backend-for-frontend or Next API route exists in this snapshot.
- Backend: FastAPI, Pydantic, Python 3.14, LangGraph and LangChain Core. A modular monolith, not independent microservices.
- ML/CV: Google GenAI SDK for multimodal OCR; ONNX Runtime on CPU for face models; Pillow, NumPy and headless OpenCV for image processing.
- Orchestration: a fixed LangGraph state machine. The four nodes are called agents in source comments but do not independently plan or call tools autonomously. Only extraction uses an LLM; validation, forensics and supervisor use algorithms/rules.
- Storage: per-request Python state and browser React state. There is no application-level persistent store, graph checkpointer, scan history, or saved biometric template implementation.
- External boundaries: document images are sent to Gemini by OCR; face matching and image forensics run within the backend process. ONNX model artifacts are downloaded and cached locally if missing. Docker prefetches models at build time. Frontend calls FastAPI directly using a public base URL.

```mermaid
flowchart TD
    U["Browser: document + selfie"] --> F["Next.js /scan"]
    F -->|"multipart POST /api/scan/"| API["FastAPI scan_router"]
    API --> G["LangGraph extraction"]
    G --> OCR["Gemini structured OCR"]
    OCR --> G
    G --> V["Validation: MRZ + VIZ checks"]
    G --> X["Forensics"]
    X --> FM["SCRFD / ArcFace face comparison"]
    FM --> E["ELA / photo-boundary / noise analysis"]
    V --> S["Supervisor: deterministic risk recommendation"]
    E --> S
    S --> R["ScanResponse JSON"]
    R --> F
```

## 4. End-to-end workflow

1. `/scan` starts in `idle`. `DocumentUpload` selects or drops a document file.
2. `handleFileSelected` moves the client to `selfie`; `SelfieCapture` uses `getUserMedia`, canvas JPEG capture, or an uploaded image. No presentation-attack detection or liveness proof exists; an uploaded selfie is explicitly allowed.
3. `handleSelfieCaptured` sets `scanning` and calls `scanDocument(documentFile, selfie)` in `lib/api.ts`.
4. The client sends multipart keys `file` and `selfie` to `POST /api/scan/`. Both are required by the API. Optional `document_type` and `station_id` exist server-side but the current frontend does not submit them.
5. The router validates declared MIME and size, constructs `ScanState`, then awaits `scan_graph.ainvoke(initial_state)`.
6. `extraction` reads the document via Gemini, yielding separate visual inspection zone (VIZ) fields and two raw MRZ lines.
7. Graph fans out to `validation` and `forensics` in the same superstep. Neither branch may depend on outputs from the other.
8. Validation decodes MRZ, computes checks and compares selected fields. Forensics compares the document portrait and selfie; its own sequential follow-up runs ELA, with fallback document-face detection if comparison fails.
9. Both branches feed `supervisor`; it computes aggregate risk and a recommendation. The graph ends and returns final state.
10. The router removes document/selfie byte fields and constructs `ScanResponse`; frontend renders forensic viewer, extracted fields, risk panel and any processing errors.
11. The reviewer can click approve/secondary inspection/reject. Today this only changes local React state and shows a banner. No case is stored, notification sent, access control enforced, or external decision executed.
12. Reset clears the active client case. Browser object URLs are revoked on change/unmount.

The graph is compiled once in `app/graph/workflow.py` and reused. It currently uses two separate incoming edges into `supervisor` after the same-step fan-out. Preserve and regression-test this convergence when changing graph topology. If future branches have unequal depths, explicitly verify that the join waits for all required outputs and executes once.

## 5. Backend module responsibilities

### API (`app/main.py`, `app/api/scan_router.py`, `app/schemas/api_models.py`)

- `GET /health`: returns `{"status":"ok"}`; not dependency readiness.
- `POST /api/scan/`: required `file` and `selfie` multipart parts; optional `document_type`, `station_id` string fields, echoed only. No JSON upload alternative.
- Accepted declared MIME types: `image/jpeg`, `image/jpg`, `image/png`. Limit is 10 MiB per image. Empty upload -> 400; unsupported MIME -> 415; oversize -> 413; missing required part normally -> framework 422. Uncaught graph failures return 500.
- Expected node failures usually return structured flags/errors within a successful response; HTTP 200 does not imply all checks succeeded.
- CORS reads comma-separated `ALLOWED_ORIGINS` (default `http://localhost:3000`). CORS is not authentication.
- `ScanResponse` ignores unknown state keys. Never treat internal graph state as the public schema.
- Source removes original raw images from the response; extracted identity data and a derived ELA heatmap still leave the backend. No app-level image persistence is coded, but this does not guarantee no framework temporary files, external provider retention or infrastructure logs.

### State (`app/graph/state.py`)

`ScanState` is a `TypedDict(total=False)`; stages progressively fill keys. `flags`, `errors` and `node_trace` use `Annotated[List[str], operator.add]` so parallel branches can contribute lists without overwriting. Other keys are ordinary state values and should have one writer per graph superstep. Do not return cumulative lists from a node; return that node's new contributions.

| Owner | State fields |
|---|---|
| Router | `file_name`, `image_bytes`, `selfie_image_bytes`, `document_type`, `station_id`, initial empty lists |
| Extraction | `viz_data`, `mrz_data` |
| Validation | `mrz_decoded`, `mrz_checksum_valid`, `mrz_checksum_results`, `cross_check_mismatches`, `field_cross_check_passed` |
| Forensics | `tampering_score`, `ela_heatmap_base64`, `face_match_score`, `face_match_similarity`, `face_match_verified`, `face_match_bbox` |
| Supervisor | `risk_level`, `risk_score`, `risk_brief`, `final_decision` |
| All nodes | `flags`, `errors`, `node_trace` (append-only contributions) |

The public Pydantic and frontend TypeScript contracts mirror the non-byte state keys. Do not assume trace ordering among parallel nodes is a timing measurement.

### Extraction (`extraction_node.py`, `ocr_service.py`)

- `extract_document_data(image_bytes)` calls Gemini via `client.aio.models.generate_content`.
- Model configured as `gemini-3.5-flash`, temperature 0, 30-second timeout, JSON structured response with Pydantic `DocumentExtraction`. This identifier is a source observation, not a verified service availability claim.
- `GEMINI_API_KEY` must be present in the environment. The service guesses image MIME from signature and uses a JPEG fallback.
- The prompt directs the model to independently transcribe printed VIZ and MRZ, including preserving disagreements rather than reconciling them. This is one model call, so independence is requested but not guaranteed.
- VIZ output: `first_name`, `last_name`, `document_number`, `dob`, `expiry`, `sex`. Dates requested as `YYMMDD`. Raw MRZ output: `mrz_line1`, `mrz_line2`.
- Both lines must be 44 characters. Extraction is presently TD3 passport-specific despite broader labels in the UI.
- `OCRExtractionError` yields `EXTRACTION_FAILED`, an error message, null VIZ/MRZ and trace. Other stages still run.

### Validation (`validation_node.py`, `mrz_service.py`)

- `decode_mrz(line1, line2)` parses TD3 fields including country, names, document number, nationality, DOB, sex, expiry and personal number.
- `validate_mrz_checksums(line2)` validates document number, DOB, expiry and composite check digits with the MRZ character-value and cyclic-weight algorithm.
- `cross_verify_viz_and_mrz(viz_data, decoded)` currently checks document number, DOB, expiry and sex; strips whitespace/hyphens and uppercases. It skips absent/empty pairs. Names are not part of the backend cross-check today.
- Missing/malformed MRZ yields flags and failed checks rather than a fully successful result.
- Checksum consistency only establishes mathematical consistency, not document authenticity, issuance, ownership, validity dates or revocation status.
- `document_type` does not route to another parser. TD1/TD2, visas and different document layouts are not implemented.

### Forensics (`forensics_node.py`, `face_service.py`, `ela_services.py`)

Face service:
- `compare_faces(document_image_bytes, live_image_bytes)` is the existing two-image, one-to-one comparison interface. `detect_primary_face_bbox(image_bytes)` provides document face location when the full comparison cannot be completed.
- Uses InsightFace buffalo_l artifacts `det_10g.onnx` (SCRFD detector) and `w600k_r50.onnx` (ArcFace recognizer). Raw ONNX inference, not the InsightFace Python package.
- Detects the largest face, uses five landmarks and similarity alignment, computes normalized 512-dimensional face embeddings in memory and compares by cosine similarity.
- `FaceMatchResult` contains display score, verified boolean, raw cosine similarity and document bounding box. Embeddings themselves are not returned, persisted or exposed via API.
- The display score is a linear mapping of cosine similarity to a 0–100 range; it is not a calibrated probability or confidence. The current decision threshold is a prototype setting, not a validated operating point for real people or checkpoints.
- Model sessions are lazy singleton-like class members with thread locks. Default cache: `~/.cache/aeroscan-ai/models/buffalo_l`; `FACE_MODEL_CACHE_DIR` overrides the parent location. CPU execution provider. Heavy inference is offloaded with `asyncio.to_thread`.

ELA service:
- `analyze_tampering(image_bytes, face_bbox=None)` runs OpenCV/NumPy work off the event loop.
- Uses JPEG recompression error, robust block-level outliers, face-region boundary/variance indicators when a bbox is available, and high-frequency noise residual consistency.
- Returns composite `tampering_score`, `tampering_flags`, a PNG heatmap data URI, and metrics. Current node forwards the score, heatmap and flags, but drops the detailed metrics.
- Relevant flags include `ELA_ANOMALY_DETECTED`, `SUSPICIOUS_PHOTO_SEAM`, `PHOTO_ELA_MISMATCH`, `LOCALIZED_NOISE_ANOMALY`, `PHOTO_SPLICE_CHECK_SKIPPED`.
- The comments explicitly describe these heuristic thresholds as uncalibrated hackathon defaults. Anomaly evidence is not proof of fraud, and an absence of flags is not proof of authenticity.

Forensics node:
- Face mismatch -> `FACE_MATCH_FAILED`; expected service failure -> `FACE_MATCH_ERROR`; missing selfie -> `SELFIE_UNAVAILABLE` (normally prevented by the API).
- It attempts document-only face detection when full matching cannot provide a box; ELA remains independent of successful matching.
- Expected ELA failure -> `ELA_ANALYSIS_ERROR` with a conservative fallback score and no heatmap. Unexpected exceptions may still propagate.

### Supervisor (`supervisor_node.py`)

A synchronous, deterministic aggregator, not a Gemini/LLM call. Current code combines checksum failure, cross-check failure, face verification failure, tampering score and specific image flags into a bounded risk score. Maps that score to `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` and `APPROVE`, `MANUAL_REVIEW`, `REJECT`. Generates `risk_brief` from observed signals and defaults.

The prototype combines unavailable evidence and observed failures in its aggregate. The output names are legacy API values, not permission to automate admission or denial. Treat the score as an uncalibrated review aid; prioritize explicit unknown/error states and meaningful human review before any real use. Do not introduce additional appearance-based or demographic signals into this risk policy.

## 6. Frontend architecture and contract

`app/scan/page.tsx` is a client component and the current controller. Workflow union: `idle | selfie | scanning | results | error`. It keeps uploaded files, result, error, submission time, image dimensions and operator selection in React state. No global store, persistence, cancellation of in-flight scan requests, or streamed progress protocol is implemented.

`lib/api.ts` uses `NEXT_PUBLIC_API_BASE_URL` or `http://localhost:8000`. It removes one trailing slash, sends `FormData` directly, wraps connection/HTTP failures as `ScanApiError` and parses JSON. Do not manually set multipart Content-Type (browser adds boundary). `document_type` and `station_id` are not sent at present.

`lib/types.ts` defines `ScanApiResponse`, `WorkflowState`, `FieldComparison`, `RiskFactor`, `TamperedRegion`, `ScanRecord`, and legacy mock `DocumentCase`. `lib/scan-transform.ts` derives display models:
- `buildFieldComparisons`: surname, given names, document number, nationality, DOB, sex, expiry, personal number.
- `buildRiskFactors`: MRZ, cross-check, face comparison and forensics.
- `buildTamperedRegions`: uses document face bbox and selected flags to generate percentage-based overlay; not a general-purpose tamper segmentation model.
- `mapDecision`: maps backend `APPROVE`/`MANUAL_REVIEW`/`REJECT` to `approve`/`inspect`/`reject`.

`AIViewer` shows original document object URL, optional heatmap overlay, selfie thumbnail and flagged face-region annotation. `ExtractedData` shows text comparisons. `RiskScorePanel` renders a radial chart, factor statuses, recommendation and local action buttons. `DecisionBanner` reflects that local action only. `ScanningState` is an animation with static steps, not live graph events.

**API change checklist:** if adding a public field, review all of `graph/state.py`, producing node/service, `schemas/api_models.py`, `lib/types.ts`, `lib/scan-transform.ts`, relevant UI components, and contract tests. Preserve optional/null semantics. Internal-only fields must remain out of public response. Avoid sending image bytes or embeddings to the browser.

## 7. Current completion status

| Capability | State in snapshot |
|---|---|
| Document upload and selfie capture/upload | Implemented |
| Real API connection on `/scan` | Implemented in source; not runtime-tested by this review |
| Structured VIZ and MRZ OCR | Implemented, external service required |
| TD3 checksum and selected field validation | Implemented |
| One-to-one document/selfie biometric comparison | Implemented, not independently calibrated |
| ELA/forensic heuristics and heatmap | Implemented, experimental |
| Risk recommendation | Implemented, uncalibrated deterministic prototype |
| Dashboard and database pages | Mock/static |
| Search over stored cases | Not implemented |
| Officer actions, notifications, audit persistence | Not implemented |
| Watchlist check | Static UI wording only; not implemented |
| Authentication/authorization | Not implemented |
| Liveness/PAD | Not implemented |
| Real settings/config management UI | Not implemented |
| Durable biometric embedding storage | Not implemented |
| Golden-ratio/other face geometry, eye color | Not implemented |
| RAG, text embeddings, vector storage | Not implemented |
| Production readiness / model validation | Not established |

## 8. Configuration, running locally and deployment

Use a clean checkout, not copied virtual environments or node_modules. Commands are inferred from manifests and source; they were not executed in this review. Run backend and frontend in separate terminals.

Backend (preferred uv route):
```bash
cd aeroscan-backend
uv sync --frozen
uv run uvicorn app.main:app --reload --port 8000
```

Set server environment variables through a local ignored `.env` or shell environment:
```dotenv
GEMINI_API_KEY=your_local_secret_here
ALLOWED_ORIGINS=http://localhost:3000
# FACE_MODEL_CACHE_DIR=/your/writable/model/cache
```

Alternative: use Python 3.14 in a fresh venv and `python -m pip install -r requirements.txt`; note this file is unpinned and may resolve differently from `uv.lock`. Do not automatically switch Python versions or add TensorFlow/DeepFace/InsightFace package dependencies without verifying compatibility.

Frontend:
```bash
cd aeroscan-frontend
npm ci
npm run dev
```
For local dev create `.env.local`:
```dotenv
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```
The checked-in frontend `.env.example` points to an AWS API Gateway-style HTTPS URL, not localhost. Its existence is not proof the remote service is active. Do not contact or deploy to it automatically. Browser camera access normally requires localhost or HTTPS.

Local health check:
```bash
curl http://localhost:8000/health
```
OpenAPI docs: `http://localhost:8000/docs`. For authorized synthetic fixtures only, the scan route can be smoke-tested locally by supplying both required multipart image parts via the Swagger UI.

Docker: `aeroscan-backend/Dockerfile` is multi-stage (`python:3.14-slim-bookworm`), uses uv frozen sync, prefetches model artifacts in `/opt/aeroscan-models`, copies the venv and models to a non-root runtime, exposes 8000, checks `/health`, runs Uvicorn with `${PORT:-8000}`. The Docker build needs access to dependency/model sources. Review model licensing, checksums and distribution permissions before real deployment. Do not bundle credentials. No infrastructure-as-code or deployment workflow was found.

## 9. Observed gaps and review findings

These are static-review findings or hypotheses, not reproduced production incidents. Address only when the owner opens a relevant task.

| Area | Observation / concern |
|---|---|
| Frontend camera | `SelfieCapture` conditionally mounts `<video>` only when ready, but attempts assigning `srcObject` before setting ready; the ref can be null and preview/capture may fail. Verify in browser. |
| API/UI consistency | Backend and frontend use different risk tier boundaries (`lib/utils.ts`); the UI can show a tier inconsistent with the backend. |
| Missing evidence | Backend cross-check skips empty fields; frontend treats missing-side values as matches. Missing data should not display as a successful comparison. |
| Names | Frontend compares names; backend does not include them in its cross-check, so disagreement between displayed rows and aggregate can occur. |
| Error semantics | Several failures become false or extreme fallback values; distinguish unavailable, failed, and passed checks. UI can describe missing evidence as no anomaly. |
| Score interpretation | ArcFace mapped score, ELA score and supervisor risk are not calibrated probabilities. UI confidence labels and settings are misleading. |
| Bounding boxes | `object-contain` can letterbox the image; overlay percentages are based on image coordinates and may not account for rendered image offset/scale. Detector selects face bbox, not necessarily entire printed portrait. |
| Image robustness | Declared MIME is trusted before reading all bytes; no central pixel/dimension limits or robust preflight decode. ELA block calculations may fail for very small images; invalid/empty regions need guards. |
| Resource limits | No explicit worker/concurrency limits, client timeout, cancellation or end-to-end deadline. First model load/download can be expensive. |
| OCR | One LLM response may misread or normalize text despite instructions. Date semantics, unsupported documents, prompt injection embedded in images and extraction uncertainty need handling. |
| MRZ | TD3 only; no separate personal-number check, calendar/expiry validation or authoritative document verification. |
| Data/privacy | Document image goes to a third-party API; identity fields, file names and mismatch/error text may contain sensitive data; no auth, access control or retention policy. |
| UI honesty | Static watchlist step, static terminal/officer/settings, and banners claiming actions or logging that never occur. |
| Persistence | No IDs tied to stored cases, migrations, decision history, audit or real database search. |
| Dependencies | `requirements.txt` is unpinned and explicitly lists python-dotenv; pyproject does not directly declare it although `main.py` imports it. Verify lockfile/direct dependency and 3.14 support before any change. |
| Supply chain | First-use model fetching has no explicit cryptographic artifact verification in service code; confirm license/provenance. |
| Tests/docs | No project tests found; backend README empty and frontend README describes an older mock-only demo. |

## 10. Future scope (owner's stated interests, NOT implementation instructions)

The following are ideas to discuss in later conversations. No database, specific embedding framework, model, schema, storage provider, feature sequence, or deployment architecture has been selected by the owner.

- **Biometrics:** clarify whether future features concern voluntary, narrowly scoped one-to-one verification, capture quality, or an unrelated personal-analysis module. Existing two-image face comparison is already biometric processing. Do not treat it as consent for additional collection or reuse.
- **Facial geometry / golden ratio:** possible separate opt-in descriptive or research feature using appropriately authorized images; geometric proportions are not a scientific measure of identity legitimacy, trustworthiness, criminality, fitness for entry, or fraud. Never add such measurements or aesthetic scores to screening decisions.
- **Eye color:** possible descriptive feature if user explicitly scopes it and image quality permits; allow uncertain/unknown. Lighting, lenses, color balance and image compression affect appearance. Do not use it as a risk signal or infer protected attributes.
- **Embedding persistence:** clarify which embeddings and why. Current ArcFace vectors are biometric templates generated transiently, whereas RAG text embeddings are semantic representations. Keep these data domains separate. No permanent biometric store, gallery, watchlist, cross-person search, or enrollment workflow is authorized by this handoff. Any narrowly scoped future biometric persistence requires purpose limitation, informed authorization, security and deletion design, model versioning and a separate review.
- **RAG:** discuss a separate knowledge assistant over approved non-personal references (e.g., documentation, public document-format guidance and operator training materials), with source attribution and uncertainty. It is not a substitute for authoritative verification or human judgment. Do not index traveler records, raw documents, selfies, biometric vectors or secrets in the knowledge base by default.
- **Other possible product work:** honest UI states, secure case handling, synthetic test fixtures, authenticated review, error handling, observability, and documentation. These are analyst suggestions, not confirmed owner priorities.

Important boundaries for this high-stakes prototype: no covert collection, population-scale identification, biometric watchlist matching, tracking, or automated decisions affecting access, rights or movement. Keep work in authorized development environments with synthetic or explicitly permitted data. Treat new modules as separate from the decision-making system unless a safe, legitimate and validated scope has been independently established.

## 11. Instructions for future Codex work

- Read this file as orientation; inspect the current files relevant to the user's specific task. If this snapshot disagrees with current code, call out the discrepancy and follow the verified source.
- Keep implementation scoped to the requested feature. Avoid speculative rewrites, unrequested schema migrations, new integrations or dependency changes.
- Preserve the router -> graph -> nodes -> services layering and the frontend API/transform/component separation. Place algorithms and external service calls in `services`, orchestration in nodes/workflow, public shapes in schemas. Keep async request handlers nonblocking.
- Keep graph state and public API distinct, use typed contracts, append node-specific lists through reducers, avoid parallel write collisions, and test convergence after topology changes.
- Preserve existing public route paths, multipart names and response compatibility unless the owner explicitly requests a breaking change. Record migration implications.
- Never expose `.env`, API keys, identity images, full MRZ, or biometric templates in logs, sample code, tests, API responses or git commits. Never put secrets in `NEXT_PUBLIC_*`.
- Do not send real identity data to external services as part of testing. Use synthetic fixtures, mock external providers, and report any external test not run. Verify authorization and privacy before adding new data collection.
- Distinguish observed evidence, missing evidence and model error; do not claim validated confidence, liveness, official clearance or actual database actions without evidence. Do not expand biometric identification or use appearance traits in high-stakes decisions.
- Follow local formatting and naming. Avoid modifying `.venv`, `node_modules`, `.next`, downloaded weights or generated build artifacts. Update lockfiles intentionally when dependencies change.
- Inspect `git status` before edits; do not revert unrelated user changes. For each task report modified files, rationale, checks run/results, unresolved issues and assumptions.

## 12. Verification guidance

No first-party tests currently exist in the snapshot. Do not claim tests passed just because source is present. Where applicable:
- Backend syntax: `uv run python -m compileall -q app`.
- Backend smoke: import `app.main` in correctly provisioned local environment and check `/health`; this does not establish model readiness.
- Backend unit tests (to add when authorized): synthetic MRZ decode/invalid inputs/missing fields, structured OCR mock and timeout, graph state/reducer/join behavior, image validation/failure handling, public response exclusion of private fields. Use deterministic fixtures; mock external calls.
- Frontend: `npm run build`, `npx tsc --noEmit`; `npm run lint` exists but may need ESLint setup (do not auto-install/configure without task scope). Browser-check upload, camera permission/fallback, error UI and reset.
- Cross-layer: mock API fixtures should cover successful, partial and unavailable checks; ensure client types match Pydantic response and no UI claims unsupported backend actions.
- Use `git diff --check` and review the actual diff. State commands not run and why.

## 13. Review provenance and limitations

This handoff was prepared by static inspection of the user's uploaded `AeroScan-AI.zip`. The archive contains 33,256 entries; filtering dependencies, git internals, caches and build folders left 55 first-party/config paths (including environment files and lockfiles). Fourteen backend `.py` files passed Python AST syntax parsing. No source file was changed. No project dependencies were installed, server started, frontend built, external API called, real identity image analyzed, or Docker image built. Runtime behavior, external services, actual deployment, licenses and model quality remain unverified.

The choice of a root `AGENTS.md` is a handoff convention, not a requirement to adopt new tooling. Codex guidance: https://developers.openai.com/cookbook/examples/codex/codex_prompting_guide . Keep this file current when the implementation or confirmed project goals change.
