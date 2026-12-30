# AeroScan AI Stage 2.6 passport validation

30 December 2026 · Branch `stage-2` · Baseline `b6472d8`

## Result and assessment boundary

The passport handler now reports eight printed-to-MRZ comparisons, TD3 structure, calendar and chronological findings, and expiration. The Stage 2 graph, evidence model, service boundaries, biometric and forensic algorithms, Gemini transport and Stage 2.5 navigation remain in place.

**Use `passport_validation.comparison_status` for the review summary.** The original four-field booleans, mismatch list, flags, score and recommendation keep their existing meanings for compatibility. A legacy pass or low score can coexist with a different name, unsupported nationality, date inconsistency or expired passport. The UI presents these findings separately. The policy has no new weights. No result establishes identity, authenticity, fraud or authorization for action.

The baseline review covered the repository handoff, both previous implementation briefs, the Stage 2 and 2.5 reports, current handlers, services, state, evidence, assessment, adapter, frontend and fixtures. No separate Stage 1 report was present.

## Extraction and comparison

The passport prompt and structured schema request each printed observation independently. They now include nationality, an optional personal number, the issue date and independently readable full years for birth and expiry. Blank values become null. The original nonblank printed strings survive unchanged. Comparison forms exist only for the calculation. No printed field is filled from the MRZ. No normalized name, full MRZ line or new sensitive diagnostic is emitted.

- **Names.** Compare the decoded surname and given names separately, preserving component order. Unicode NFC, uppercase Latin letters, collapsed whitespace and filler boundaries remove formatting differences. Hyphens and component commas separate words. Apostrophes and other punctuation are dropped. Supported Latin letters include decomposable accents, ligatures and explicit variants such as Ü to UE, U or UXX. The matcher tracks exact positions in the decoded string, without similarity thresholds. Unsupported scripts and uncertain transliterations are inconclusive. See [ICAO Doc 9303 Part 3, name conventions](https://www.icao.int/publications/documents/9303_p3_cons_en.pdf#page=26) and [the Latin transliteration tables](https://www.icao.int/publications/Documents/9303_p3_cons_en.pdf#page=32).
- **Truncation.** A letter at the end of the 39-position TD3 name field can signal truncation. Exact agreement still counts when the name just fits. When the observed component is shorter than a possible printed representation in a full field, the handler reports possible truncation instead of accepting a prefix or asserting a mismatch. See [ICAO Doc 9303 Part 4, section 4.2.3](https://www.icao.int/publications/documents/9303_p4_cons_en.pdf#page=30).
- **Nationality.** Compare a supported printed code or explicit label mapping, including INDIAN to IND, to the nationality on line two. The issuer on line one is never a substitute. German D with filler padding is supported. Missing, unspecified and unsupported codes have distinct diagnostic codes and remain inconclusive, even for identical unsupported values. See [ICAO Doc 9303 Part 3, country codes](https://www.icao.int/publications/documents/9303_p3_cons_en.pdf#page=29) and [special codes](https://www.icao.int/publications/Documents/9303_p3_cons_en.pdf#page=30).
- **Personal number.** Both absent means NOT_APPLICABLE. A single missing side or unsupported printed format means INCONCLUSIVE. When both are present, compare uppercase alphanumerics without printed whitespace or hyphens, retaining leading zeros. No new optional-data check digit is scored. See [ICAO Doc 9303 Part 4, optional personal number](https://www.icao.int/publications/documents/9303_p4_cons_en.pdf#page=28).
- **Document number, date of birth, sex and expiry.** Reuse the existing service. The expanded review can compare a full printed date reduced to YYMMDD when a short reading is missing. Conflicting printed full and short readings are inconclusive. The legacy projection remains separate.
- **Aggregation.** A discrepancy takes precedence over unresolved fields. Every applicable comparison must match for MATCHED. A skipped optional value is excluded. Missing or malformed MRZ prevents field comparisons, which return NOT_RUN. Technical failures continue to use the errors and flags channels.

## Dates and structure

The handler uses the local server date by default. Tests supply `reference_date` to `PassportHandler.validate`. A reliable full printed expiry before the reference day is EXPIRED. The expiry day itself is included in NOT_EXPIRED. An unavailable, invalid or century-ambiguous expiry is INCONCLUSIVE. This is a prototype date comparison, independent of any travel or entry policy.

YYYY-MM-DD and YYYYMMDD are accepted as full calendar dates. A YYMMDD observation can support a month/day check without establishing an absolute year. The special case 000229 depends on the century and stays inconclusive. Short dates alone cannot establish chronology or expiration. No age, validity window or pivot year is assumed. The UI formats full ISO dates in UTC to avoid day shifts and retains the decoded short MRZ date.

Independent checks cover the printed birth, issue and expiry calendars, both MRZ date calendars, future birth or issue dates, issue before birth and expiry before issue. Missing prerequisites yield inconclusive or skipped checks. Printed dates still run if MRZ decoding fails. TD3 structure uses the existing parser. Missing transcription is inconclusive, malformed structure fails and skipped checksums remain null. A structurally readable MRZ can fail a checksum or contain an impossible date.

## API and frontend

The routes, multipart names, limits and all 24 previous response fields remain available. The new optional object adds one top-level field. `viz_data` also includes nullable `nationality` and `personal_number`. The legacy `mrz_data` remains null.

| Under passport_validation | Meaning |
| --- | --- |
| fields | Eight entries keyed by last_name, first_name, document_number, nationality, dob, sex, expiry and personal_number. Each has status and code |
| comparison_status | Expanded summary. Field vocabulary is MATCHED, MISMATCHED, INCONCLUSIVE, NOT_APPLICABLE and NOT_RUN |
| mrz_structure | Status and safe reason code, independent of mrz_checksum_valid and mrz_checksum_results |
| expiration | NOT_EXPIRED, EXPIRED or INCONCLUSIVE |
| reference_date, birth_date, issue_date, expiry_date | ISO dates. Unresolved document dates are null |
| date_checks | Named calendar and order findings with status and code |

The Overview and Document validation sections consume the expanded server summary without comparing values in the browser. An older response can display its four original results, but the expanded summary is unavailable. Technical details identify the legacy scoring brief. The validation section shows structure, checksums, field-level outcomes, expiration, reference date and date checks.

## File inventory

| Area | Modified files |
| --- | --- |
| Backend under aeroscan-backend/app | documents/base.py, documents/passport/schema.py, documents/passport/handler.py, services/mrz_service.py, schemas/api_models.py, schemas/response_adapter.py |
| New passport modules | aeroscan-backend/app/documents/passport/comparisons.py and dates.py |
| Frontend under aeroscan-frontend | app/page.tsx, lib/types.ts, lib/scan-transform.ts, components/results/Analysis.tsx, components/results/DocumentChecks.tsx, components/results/Results.tsx |
| New frontend component | aeroscan-frontend/components/results/DateChecks.tsx |
| Tests | aeroscan-backend/tests/test_scan.py, new aeroscan-backend/tests/test_passport.py, aeroscan-frontend/tests/scan.test.mjs |
| Documentation | AGENTS.md, aeroscan-backend/README.md, aeroscan-frontend/README.md and this new report |

## Verification

| Command or check | Result |
| --- | --- |
| Backend `.venv/Scripts/python.exe -B -m unittest discover -s tests` | 26 baseline, 41 final, all passed |
| Frontend `npm.cmd test` | 9 baseline, 12 final, all passed |
| FastAPI `app.openapi()` with dotenv mocked | Generated successfully with PassportValidation |
| Frontend `npx.cmd --no-install tsc --noEmit --incremental false` | Passed |
| Frontend `npm.cmd run lint` | Passed without ESLint warnings |
| Frontend `npm.cmd run build` | Passed |
| Headless Edge with production Next.js and synthetic ASGI JSON | Three scans passed. Checked all five row statuses, summary labels, dates and narrow layout |
| Root `git diff --check` | Passed |

Regression expectations were updated for the additive response, nullable printed keys and the older-client summary. The original score and four-field fixture checks remain. Tests exercise exact and differing names, punctuation, transliteration, truncation, nationality, optional numbers, missing OCR, expiry boundaries, leap years, calendar failures, chronology, absent MRZ and simultaneous failures. A temporary browser harness replayed actual JSON from the mocked in-process scan endpoint. It caught an initial generic summary badge. The final run verified the exact labels after correction. Node emitted its existing TypeScript module-type warning.

## Limits

- This is a supported subset of Doc 9303. The alias list is finite, transliteration is Latin-focused and truncation handling is conservative. Issuer-specific naming practices and alternative uses of optional data need human review.
- A single Gemini request cannot guarantee independent or accurate readings. A full date is usable only to the extent that extraction correctly read the printed year. No live provider, model, real passport or external authority was tested.
- The browser harness used synthetic uploads, mocked transport and a local production build. No data store, new handler, biometric feature, external verification, RAG, model, dependency or deployment was added. The Stage 2 brief remains untracked as originally found. No commit, push or Stage 3 work was performed.
