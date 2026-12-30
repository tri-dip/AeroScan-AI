# AeroScan AI — Stage 2: Architecture and extensibility

**Implementation brief for Codex | Scope: passport-only refactor | 30 December 2026**

## 1. Objective and authority

Refactor the current, Stage 1-completed AeroScan AI repository into a modular, document-agnostic architecture while retaining the existing passport scan journey. This is an architectural refactor, not a feature expansion.

Read the repository's `AGENTS.md`, `AeroScan-Stage-1-Codex.md` (if present), Stage 1 implementation report (if present), and current source before editing. The working checkout after Stage 1 is the implementation baseline. The original uploaded archive and earlier architecture documentation describe an older snapshot; do not restore them over Stage 1. This brief authorizes Stage 2 only and supersedes earlier *task scope* restrictions on refactoring, not privacy/security restrictions. If source details differ from this brief, document the difference and preserve the verified Stage 1 behavior unless an explicit Stage 2 requirement below changes it. Do not revert unrelated work.

**Definition of success:** existing synthetic passport scans retain their Stage 1 outputs and UI semantics, but the graph no longer contains passport-specific extraction/validation rules, the biometric and image-forensic responsibilities are independent, and internal state is typed and organized by ownership. A future document type can be added primarily through its handler and typed schema, without duplicating the shared graph. No other document type is implemented now.

## 2. Baseline to preserve

The Stage 1 implementation report records 14 backend tests, 4 frontend tests, 13 synthetic browser scenarios, a successful production build, and 24 matching public response fields. These are reported baseline results, not evidence that the present checkout has been independently verified. Re-run the baseline before refactoring.

Preserve:

- FastAPI, LangGraph, Next.js, the existing Python 3.14 environment, model configurations, dependency manifests/lockfiles and Docker configuration.
- Existing Gemini extraction, TD3 MRZ algorithms, SCRFD/ArcFace two-image comparison and ELA/noise/portrait anomaly algorithms. Do not change model weights, thresholds, preprocessing, or forensic weights as part of this refactor.
- Partial extraction: retain readable printed fields even when MRZ is missing; unavailable measurements are `null`, not successful checks, zeros, or fabricated anomalies.
- Exactly the existing four backend VIZ/MRZ comparisons: document number, DOB, expiry and sex. Names, nationality and personal number remain display-only. Preserve each field's tri-state result and the Stage 1 aggregate rules. Observed disagreement remains visible even if another field is unavailable.
- The separately testable Stage 1 `assess_risk()` policy, its complete-evidence output compatibility, and the incomplete-evidence `MANUAL_REVIEW` result with null aggregate score/level. Preserve legacy recommendation values only for prototype compatibility and synthetic regression testing. They are uncalibrated review aids, not authorization to take real-world decisions. Do not add new scoring signals or any automated approval/rejection actions.
- The existing frontend design, upload/selfie journey, camera repair, backend-sourced thresholds, honest unavailable/error states, distinct face mismatch and portrait anomaly displays, and local-only reviewer selections.
- The current distinction between mock dashboard/database screens and real scan results.

Do not broaden the system's operational scope. Use synthetic documents and mocked model/provider outputs for testing, and retain human-review framing. No population-scale biometric search, watchlists, external record matching, tracking, biometric enrollment or decisions affecting rights, entry or movement.

## 3. Target architecture

Keep a modular monolith and one compiled LangGraph workflow. Use document handlers for document-specific behavior; keep reusable algorithms in services. Nodes orchestrate operations and return state updates. Do not duplicate the workflow per document type.

```mermaid
flowchart TD
    A[Existing FastAPI scan request] --> B[Resolve registered document type]
    B --> C[Extraction node]
    C --> D[Validation node]
    C --> E[Biometrics node]
    E --> F[Forensics node]
    D --> J[Explicit join]
    F --> J
    J --> G[Supervisor / evidence aggregation]
    G --> H[Existing assessment policy]
    H --> I[Public response adapter]
    I --> K[Existing Next.js frontend]
```

The diagram deliberately preserves the existing dependency of portrait-region forensics on document-face detection. Validation runs independently of the biometric/forensic chain. Do not force all three nodes into parallel execution if ELA needs a bounding box produced by face comparison. If a genuinely shared prerequisite is already available without extra inference or changed behavior, three-way fan-out is acceptable, with an explicit join of all three branches. Document the chosen topology and test the join. Never add duplicate face inference solely to create parallel branches.

## 4. Work package A — Document handler and registry

Introduce a small common handler contract and registry under `app/documents/`. Prefer an ABC or Protocol consistent with repository conventions; no dynamic discovery, plugin framework, factory hierarchy or dependency-injection framework is needed.

The common contract must define:

- Document type identifier and the operations `extract`, `normalize`, and `validate` (or equivalent clearly separated operations).
- Typed inputs and outputs; handlers return domain results, not arbitrary graph state updates or HTTP responses. Extraction retains the existing asynchronous service boundary. Validation can remain synchronous where appropriate.
- A common normalized document envelope plus typed document-specific payload. Include only common fields currently available or required, such as name, birth date, document identifier, issuing authority/country where known, and expiry where applicable. Do not invent missing fields or change the existing date/name normalization semantics. Preserve printed and decoded observations independently, including disagreements; do not silently merge them into a single supposedly verified identity.
- A way to express which checks apply, without assuming every document has an MRZ, portrait, expiry or identical field requirements. Keep this minimal; passport is the only implemented type.

Implement `PassportHandler` as the sole registered handler. It wraps/reuses the existing Gemini OCR and TD3 MRZ services. Move passport-specific extraction instructions, response schema choices, normalization and validation policy behind this boundary as needed. Avoid duplicating the service algorithms. The Gemini client/transport should be reusable without assuming TD3; preserve the existing passport prompt and structured extraction behavior when extracting that configuration. Keep existing import compatibility where required by callers/tests.

The extraction and validation nodes resolve the handler using the same normalized document type and delegate to it. Neither node should branch on individual document names or import TD3-specific validation functions directly after the migration. Do not keep handler objects, clients, or model sessions in graph state.

Registry behavior:

- Omitted `document_type` continues to select passport for the current frontend.
- Explicit `passport` selects the existing handler. Normalize casing/outer whitespace consistently if needed.
- Explicit unsupported types must be rejected before OCR/model calls, with a sanitized, documented HTTP 422 response. This is an intentional change from accepting and echoing unsupported types; retain all other upload-validation behavior. Do not classify or silently reinterpret unknown types as passports. Do not register fake/empty handlers for other types.

Suggested structure (adapt filenames to existing conventions, avoid unnecessary file splitting):

```text
app/documents/
  base.py
  registry.py
  passport/
    handler.py
    schema.py
```

## 5. Work package B — Modular, typed LangGraph state

Retain a top-level `TypedDict(total=False)` or equivalent supported by the installed LangGraph version. Use typed nested domain result models (prefer existing Pydantic conventions). Keep sections absent until produced, or initialize them explicitly as appropriate. Do not require a completed state to construct an input-only state.

| Top-level section | Writer | Contents |
|---|---|---|
| `input` | Router | Existing request metadata, document type and transient input images |
| `document` | Extraction | Normalized common fields, typed passport-specific extraction payload, extraction findings/status |
| `validation` | Validation | Decoded MRZ, checksum outcomes, per-field comparison and aggregate result |
| `biometrics` | Biometrics | Existing comparison measurements, result/status, document face bbox if available |
| `forensics` | Forensics | ELA measurement, heatmap, existing image anomaly flags, portrait-analysis status |
| `assessment` | Supervisor | Existing prototype assessment result and evidence summary |

This table is a target ownership model, not a mandate to introduce every suggested property. Define fields from the verified Stage 1 state. If a shared portrait prerequisite is introduced, give it its own single-writer section. Store neither future empty sections nor raw embeddings.

State rules:

1. Each node reads input and only the prerequisites it needs; returns only its owned section and new diagnostic contributions. No in-place mutation of nested shared state, no returning a complete cumulative state, and no multiple concurrent writers to the same non-reduced key.
2. Keep the existing append-only `flags`, `errors`, `node_trace` reducers if needed for compatibility, or collect section-local diagnostics and flatten once in the adapter. Choose one clear mechanism per diagnostic. Avoid duplicated contributions and do not rely on parallel trace ordering. Preserve public diagnostic meanings.
3. Use nullable typed measurements and explicit status rather than coercion. Make required vs optional fields explicit. Ensure mutable defaults are per request, not shared across invocations.
4. Separate raw extraction observations from validated or normalized values. MRZ lines may be required internally for current algorithms but remain absent from serialized public output (`mrz_data: null` per Stage 1). No full MRZ, image bytes, face vectors, or sensitive diagnostics in logs, trace output or error messages. Do not persist or checkpoint state. Input images and temporary model data remain transient.
5. Keep graph orchestration separate from API schemas and persistence concerns. No database models, ORM or RAG objects in this state.

## 6. Work package C — Split biometric comparison from image forensics

Introduce `biometrics_node.py` around the current face service, moving the existing comparison-related work out of `forensics_node.py`. Keep the existing one-to-one document/selfie comparison unchanged and do not expose or persist its embeddings. Keep model/session lifecycle, asynchronous CPU offloading and failure behavior intact.

The forensics node owns ELA, noise/portrait-region anomaly analysis and heatmap outputs. It must run even when the biometric result is unavailable or a comparison fails. Reuse the document bounding box if available; preserve the Stage 1 document-only fallback detection and behavior when no usable bbox can be obtained. The fallback may live in the biometric/prerequisite node or forensics, but must be attempted at most once per scan under the same conditions as Stage 1. Do not confuse a face mismatch with a portrait tampering flag. Preserve partial independent results when one service fails.

Use explicit graph fan-in appropriate to the chosen topology. If forensics depends on biometrics, join validation and forensics (biometrics has completed transitively). If three independent branches are used, join all three. The supervisor must execute once, after every required branch has produced a result or explicit unavailable/error state, including expected failures. Keep unexpected-exception handling consistent with Stage 1. Preserve event-loop offloading for CPU-intensive operations.

## 7. Work package D — Standard evidence and assessment boundary

Define a small typed evidence/check contract shared by document validation, biometrics and forensics, with a stable check ID, category, status, optional measurement, source, and safe explanation/diagnostic code. Model version or timestamp may be optional when already known or cheaply available; do not invent versions or introduce telemetry infrastructure. Preserve richer typed service-specific results alongside evidence where needed; no untyped global dictionary of arbitrary metrics.

| Status | Meaning |
|---|---|
| `PASS` | An applicable check completed and its criterion was met |
| `FAIL` | An applicable check completed with an observed disagreement or failed criterion |
| `INCONCLUSIVE` | Insufficient/unreadable data to reach a check result |
| `ERROR` | Service or processing failure |
| `NOT_APPLICABLE` | The selected document does not support/require the check |
| `NOT_RUN` | An applicable check was not performed |

Do not infer PASS from absence of flags, FAIL from missing values, or authenticity from a checksum. For heuristic continuous measurements, use the existing observed measurement and criterion where present; do not invent a pass/fail threshold for ELA. Explicitly distinguish measurement availability from anomaly findings. Preserve Stage 1 tri-state fields and diagnostic meaning via a single, testable mapping. Avoid two independently maintained sources of truth for the same check.

Keep the Stage 1 assessment policy as a separate pure/testable boundary, not embedded in a handler, service or frontend. Adapt its inputs to the typed state/evidence while preserving existing passport-only synthetic regression outputs. Maintain the Stage 1 completeness gate: an observed disagreement may coexist with an incomplete scan, and incomplete required evidence must result in a null aggregate and manual review. Do not generalize passport scoring to other documents. The supervisor aggregates evidence and invokes the existing prototype policy; it does not perform OCR, model inference, database calls or LLM reasoning.

## 8. Work package E — API response adapter and frontend compatibility

Introduce one explicit adapter from internal state/domain results to the existing public `ScanResponse`. Prefer explicit field mapping/allowlisting; never serialize the entire nested state or rely only on ignoring extra keys. Retain existing public schema and TypeScript contract, including `field_cross_check_results`, null handling, diagnostics, model measurements and derived heatmap. Preserve the Stage 1 legacy `mrz_data: null` behavior. Do not expose internal objects, image bytes, biometric embeddings, secret values or new personal data.

Preserve `GET /health` and `POST /api/scan/`, required multipart parts `file` and `selfie`, optional `document_type` and `station_id`, supported image formats, 10 MiB per-image limit, and existing validation status codes. The only authorized input behavior change is explicit rejection of unsupported document types. Retain the frontend's current default passport flow. No new endpoints or public response keys are required. Avoid frontend edits unless strictly necessary to preserve compatibility; document any such edits.

Suggested file for adapter: `app/schemas/response_adapter.py` (or a nearby module following the existing layering). Keep internal state types separate from public models.

## 9. Implementation sequence

1. Inspect Git status, source, current instructions and Stage 1 test fixtures. Capture baseline public responses and execute the existing tests before modifying them. Report any pre-existing failure separately.
2. Add typed handler/result contracts and passport registry. Move existing behavior behind the handler and test dispatch. Do not change algorithms.
3. Migrate state to typed sections and introduce the explicit response adapter. Keep changes coherent across producers, consumers and tests.
4. Split biometric and forensic nodes, preserve their dependencies and update graph topology. Verify execution order, error paths and single convergence.
5. Integrate standardized evidence and map it into the existing assessment policy and public contract. Run all regressions. Update relevant architecture documentation only after verifying the implementation.

Use small logical changes. Prefer minimal readable code to speculative abstractions. Do not modify tests to hide regressions; test fixture changes may reflect internal shape or the explicitly approved unsupported-type rejection, while preserving previous assertions about public behavior.

## 10. Acceptance and verification

All tests must use synthetic inputs or mocks; real identity documents, real external provider requests and live biometric experiments are outside this task. No new dependencies are authorized just to run tests.

| Required check | Acceptance criterion |
|---|---|
| Stage 1 baseline and regression suite | Existing 14 backend and 4 frontend scenarios still pass (test count can grow); preserve all applicable assertions |
| Registry | Default and explicit passport route to the same handler; unsupported types return 422 and call no processing services |
| Handler delegation | Extraction/validation nodes depend on contract/registry; existing algorithms reused; no passport-specific branches in generic nodes |
| State ownership | Concurrent branch updates do not conflict or duplicate diagnostics; successive/concurrent requests do not share mutable results |
| Join | Supervisor executes exactly once after required branches for different completion orders and expected service failures |
| Partial evidence | Blank/malformed MRZ, partial OCR, mismatch plus missing fields, model failures and unavailable results keep Stage 1 semantics |
| Forensics independence | ELA runs after failed/unavailable comparison; bbox reused; fallback tested; mismatch alone does not create portrait anomaly |
| Evidence semantics | Distinguish pass, fail, inconclusive, error, not applicable and not run; no fabricated measurements; no extra scoring factors |
| Prototype compatibility | Complete synthetic baseline score/level/recommendation and existing boundaries unchanged; incomplete score/level null |
| API adapter | Compare actual serialized output with Stage 1 fixtures; preserve 24 public field names and types, nulls, and `mrz_data: null`; exclude sensitive/internal fields |
| HTTP/API | Existing route, multipart and validation tests pass; unsupported type case added |
| UI | Existing scan workflow, camera simulation, heatmaps, incomplete evidence, backend tiers and reset/retry remain consistent; no watchlist or persistence claims |
| Scope | No additional document handlers, new models, database, RAG, new API, infrastructure or dependency changes |

Use existing repository tooling. From backend root, where environment is available:

```sh
uv sync --frozen
uv run --frozen python -m unittest discover -s tests -v
```

From frontend root:

```sh
npm ci
npx tsc --noEmit
node --test tests/scan.test.mjs
npm run build
```

Use `.cmd` variants on Windows if needed. Re-run existing ESLint and synthetic browser verification using the Stage 1 approach where available. Verify Python/TypeScript response alignment and `git diff --check`. If any check cannot run, state the exact reason; do not claim equivalent verification. Do not add tooling or change lockfiles just to satisfy the checklist.

## 11. Explicitly out of scope

- Visa, Aadhaar, driving licence, voter ID, TD1/TD2/MRV formats, automatic classification, multi-page or multi-document capture.
- Additional biometric modalities, liveness, facial geometry/golden-ratio analysis, eye colour estimation, enrollment, persistent biometric templates or vector matching across people.
- PostgreSQL, pgvector, database schema/migrations, case persistence, authentication implementation, external issuer or partner verification, RAG, new LLM reasoning stages.
- Model/threshold changes, scoring recalibration, automatic decision execution, new deployment infrastructure, UI redesign, new endpoints, framework migrations, and speculative placeholder modules for future phases.

Security, authorization, retention, model validation and calibration remain prerequisites for any real-world use. This refactor is not a production-readiness sign-off.

## 12. Deliverables and stopping point

Implement Stage 2 in the current repository, retain and extend tests, and update the backend README/architecture documentation and stale architecture facts in `AGENTS.md` without removing its scope/privacy instructions. Keep this brief as the task specification. Do not commit, push, deploy or start Stage 3 unless separately requested.

Produce a root `AeroScan-Stage-2-Report.md` containing:

- Actual baseline and final architecture (including graph topology, handler contract and state ownership).
- Modified/new files with purpose, API compatibility and any deviations from this brief.
- Before/after regression results, exact commands, test counts and what was not tested.
- Evidence/status mapping, portrait prerequisite/fallback design, and any unresolved issues or assumptions.
- Scope compliance and confirmation that no new document types, biometrics, persistence or RAG were implemented.

Stop when the passport-only refactor and verification are complete. Report failures or blockers transparently; do not expand scope to solve unrelated issues.

---

**Provenance:** This brief is based on the Stage 1 implementation report supplied by the owner, the original repository-level architecture handoff, and the agreed Stage 2 discussion. The updated Stage 1 working source has not been independently inspected here. Codex must verify actual names, paths and behavior in the checkout before editing. The exact internal filenames and dependency-aware graph layout are proposed design choices; the functional scope and acceptance criteria above are the requirements.
