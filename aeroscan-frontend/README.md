# AeroScan AI

Next.js 14 passport analysis workspace for human review. Overview (`/`) shows the supported format, input requirements and available checks. New Scan (`/scan`) accepts one TD3 passport photo page and one selfie. Both inputs require a nonempty JPEG or PNG up to 10 MiB each.

## Local development

Use Node 24 for the built-in TypeScript test runner. From this directory run

```sh
npm ci
npm run dev
```

Open http://localhost:3000. The browser calls http://localhost:8000 by default. For an authorized development API set `NEXT_PUBLIC_API_BASE_URL` in an ignored `.env.local` before starting or building. This URL is public. Keep secrets on the backend. See the root handoff for backend startup and allowed origins.

## Scan and review

1. Select Passport. Drop or select a photo page and check the preview.
2. Continue to the selfie step. Use a camera on localhost or HTTPS, or upload a selfie. Camera permission can be declined.
3. Review both images. Run analysis submits multipart `file` and `selfie` to `POST /api/scan/`. The API defaults to passport. The browser sets the multipart boundary.
4. The waiting indicator has no live progress data. Retry resubmits both images. Replace images or start over to discard them. Resetting aborts the browser request but server processing may continue.
5. Inspect the overview, document validation, biometrics and document forensics sections. Document validation displays eight server comparisons, MRZ structure, checksums, expiration, calendar and chronology findings. The browser formats reliable full dates and keeps short MRZ dates visible. Technical details show backend diagnostics. A successful HTTP response can contain missing evidence. Scores are uncalibrated. Recommendations have no automatic effect. The legacy score excludes the added passport checks. Use the passport_validation summary for overall field agreement. An older API can show its original four results but cannot establish agreement for all eight fields.

Use only synthetic or authorized images. The backend sends the document to Gemini for extraction. Files and results stay in transient React state on the client. Object URLs are revoked and camera tracks stopped on cleanup. There is no case history or browser persistence. This makes no guarantee about provider retention.

The header checks `GET /health` on mount or manual refresh. A successful response with status `ok` confirms only that the API process responded at that time. CORS or connectivity problems can prevent this check.

## Code and checks

- `components/Shell.tsx` owns navigation and connectivity. Add links only for implemented routes.
- `app/scan/page.tsx` owns the workflow and request lifecycle. `components/DocumentUpload.tsx` and `SelfieCapture.tsx` handle input. `lib/images.ts` shares file checks and preview cleanup.
- `lib/api.ts` handles transport. `lib/types.ts` mirrors the API. `lib/scan-transform.ts` projects server findings into the UI without recomputing checks or scores.
- `components/results/` contains section navigation, independent evidence views, status labels and the image viewer.

```sh
npm test
npm run build
npx tsc --noEmit --incremental false
npm run lint
```

Tests use the synthetic fixture from the adjacent backend checkout and stub fetch. See [the Stage 2.5 report](../AeroScan-Stage-2.5-Report.md) for browser coverage and screenshots.
