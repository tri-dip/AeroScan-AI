# AeroScan AI Stage 2.5 frontend report

30 December 2026 · Branch `stage-2` · Baseline `8dcc63f`

## Outcome

AeroScan AI now has two routes. Overview describes the passport checks, inputs, privacy boundary and limitations. New Scan guides a reviewer from document selection to analysis. The backend and its 24-field response contract are unchanged. The working tree includes no new backend functionality or persistent client storage.

Before editing, I reviewed AGENTS.md, both implementation briefs, the available Stage 2 report, the frontend source, the FastAPI route and health handler, the public schema and the response adapter. No standalone Stage 1 report was present. All four existing frontend tests passed.

## Design and interaction

- Navy navigation, a light slate canvas, white panels and cyan actions separate navigation from evidence. Status text and icons accompany color. The desktop sidebar collapses and becomes a two-link row on small screens. A skip link, visible keyboard focus and step headings support keyboard navigation.
- Overview shows one supported type, TD3 passport. The process indicator checks `GET /health` on mount and manual refresh with a six-second timeout. It does not test dependencies or continuously monitor the server.
- New Scan uses a local TypeScript union for selection, upload, selfie, preview, processing, error and results. The preview is part of the selfie step. Users can inspect both images before submitting. The camera stops on leaving capture. Temporary object URLs are revoked on change or unmount.
- JPEG and PNG inputs must be nonempty and at most 10 MiB each. Only `file` and `selfie` are sent to `POST /api/scan/`. The existing server default selects passport. The browser supplies the multipart boundary. There are no controls for unsupported types.
- Processing shows an indeterminate wait. Retry resubmits the selected pair, while replacing images starts a fresh upload. Reset discards the current state and aborts the fetch. A late response cannot repopulate the workspace.
- Results replace the fixed three-column layout with four selectable sections. Overview shows the server score, level, recommendation and check outcomes. Document validation separates printed and decoded fields, individual checksums and the four server comparisons. Biometrics shows the submitted images, match outcome, display score and cosine similarity. Document forensics includes the ELA overlay, zoom and portrait findings. The outline uses the displayed image as its coordinate frame and requires an explicit portrait flag and usable box.
- Processing errors remain visible across sections. Technical details preserve the backend brief, flags, trace, optional metadata and portrait coordinates. Missing measurements stay unavailable. Display-only fields remain unexamined. The UI calculates no risk tiers, confidence estimates or identity decisions.

## Cleanup

Removed the analytics dashboard, invented trends, sample cases, history, database and settings pages, synthetic personnel, static online status, notifications, airport branding, watchlist language and scripted analysis progress. Removed local approve, inspect and reject controls and their banner. The original choices had no operational effect. The API recommendation remains visible for human review.

The retired radial chart was the sole Recharts consumer. Removed that dependency and its unneeded lockfile entries with `npm.cmd uninstall recharts --package-lock-only --offline --no-audit --no-fund`. No packages were added. Removed the unused external image host configuration. The example public API URL now uses localhost to prevent accidental contact with a remote example. Existing environment overrides still work.

## Files

Paths below are relative to `aeroscan-frontend/` except where indicated.

| Change | Files |
| --- | --- |
| Added shared UI | `components/Shell.tsx`, `components/PassportArt.tsx` |
| Added results | `components/results/Results.tsx`, `Analysis.tsx`, `DocumentChecks.tsx`, `ImageViewer.tsx`, `Status.tsx` in the same directory |
| Added helpers and lint config | `lib/images.ts`, `.eslintrc.json` |
| Updated pages and theme | `app/layout.tsx`, `app/globals.css`, `app/page.tsx`, `app/scan/page.tsx`, `tailwind.config.ts` |
| Updated inputs and contracts | `components/DocumentUpload.tsx`, `components/SelfieCapture.tsx`, `lib/api.ts`, `lib/types.ts`, `lib/scan-transform.ts` |
| Updated configuration, tests and docs | `.env.example`, `next.config.mjs`, `package.json`, `package-lock.json`, `tests/scan.test.mjs`, `README.md` |
| Removed pages and libraries | `app/database/page.tsx`, `app/settings/page.tsx`, `lib/mock-data.ts`, `lib/utils.ts` |
| Removed components under `components/` | `AIViewer.tsx`, `DecisionBanner.tsx`, `ExtractedData.tsx`, `RiskScorePanel.tsx`, `ScanningState.tsx`, `ScansTable.tsx`, `Sidebar.tsx`, `StatCard.tsx`, `Topbar.tsx` |
| Root documentation | Updated `AGENTS.md`. Added this report and 16 PNG captures under `docs/stage-2.5/` |

The existing untracked Stage 2 brief was left untouched.

## Screenshots

These captures use synthetic artwork, a simulated camera and mocked API responses. The connection state, heatmap and measurements shown are test inputs.

| Workspace | Views |
| --- | --- |
| Overview | [Desktop](docs/stage-2.5/overview.png) · [Mobile](docs/stage-2.5/mobile-overview.png) |
| Scan | [Type selection](docs/stage-2.5/new-scan.png) · [Upload preview](docs/stage-2.5/upload.png) · [Camera](docs/stage-2.5/camera.png) · [Review](docs/stage-2.5/review.png) · [Processing](docs/stage-2.5/processing.png) |
| Results | [Overview](docs/stage-2.5/results.png) · [Validation](docs/stage-2.5/validation.png) · [Biometrics](docs/stage-2.5/biometrics.png) · [Heatmap](docs/stage-2.5/forensics.png) |
| Smaller screens | [Mobile results](docs/stage-2.5/mobile-results.png) · [Partial evidence](docs/stage-2.5/mobile-partial.png) · [Retry](docs/stage-2.5/mobile-error.png) · [Zoom](docs/stage-2.5/mobile-zoom.png) · [Tablet portrait outline](docs/stage-2.5/tablet-forensics.png) |

## Verification

| Command or check | Result |
| --- | --- |
| Frontend `node --test tests/scan.test.mjs` before changes | 4 passed |
| Frontend `npm.cmd test` after changes | 9 passed, including all four original tests |
| `npm.cmd run build` | Passed with Next.js 14.2.35. Application routes are / and /scan |
| `npx.cmd --no-install tsc --noEmit --incremental false` | Passed |
| `npm.cmd run lint` | Passed with no warnings or errors |
| Backend `.venv/Scripts/python.exe -B -m unittest discover -s tests` | 26 passed using existing offline fixtures |
| Root `git diff --check` | Passed |
| Root `git diff --exit-code HEAD -- aeroscan-backend` and backend Git status | No changes |
| Headless Edge against the production build | 13 synthetic requests and 16 captures in the final run |

The five new tests cover image constraints, health outcomes, multipart transport and abort signal, HTTP and incomplete responses, and portrait overlay semantics. Node 24 printed its existing module-type warning for the TypeScript test imports. The checks used installed dependencies. No clean reinstall was performed.

A temporary Node harness launched `node node_modules/next/dist/bin/next start -H 127.0.0.1 -p 3197` and controlled headless Edge. It used a canvas camera stream, denied-camera fallback and synthetic files. It exercised manual health refresh, sidebar collapse, keyboard Tab and Enter, invalid format rejection, drag and drop, preview, retake, back navigation, track shutdown, loading, reset, error retry, all four result sections, ELA toggling and zoom. Cases covered missing MRZ with retained printed data, mismatch alongside missing fields, unavailable image and face checks, a portrait finding and six server tier boundaries. The harness checked page width at capture time and used viewports of 320, 390, 768, 1024 and 1440 pixels. Early harness runs needed keyboard event and selector corrections. The final run passed.

## Limits and extension points

- No real identity data, physical camera, live Gemini, biometric inference or remote API was used. Browser and backend tests ran separately. Keyboard checks were targeted. Other engines, screen readers and full accessibility conformance remain unverified.
- The browser check used a temporary harness. The nine frontend regression tests are retained in the repository. A reachable API can still have unavailable models. Stopping the browser request cannot guarantee cancellation on the server.
- A live submission sends both images to the backend and the document to Gemini. Client cleanup cannot establish provider retention guarantees. This prototype has no authentication, case storage, liveness proof or validated confidence estimates.
- Add future routes to the shell navigation only when implemented. Additional document choices need authorized backend handlers and explicit API support. Extend typed projections and result sections for future evidence. Authorized records, case handling, provider checks and sourced explanations would require independent data and access contracts. None were implemented here.

Stage 2.5 ends here. No commit, push, deployment or subsequent backend stage was performed.
