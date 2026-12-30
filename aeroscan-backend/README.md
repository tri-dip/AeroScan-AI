# Passport scan API

`POST /api/scan/` accepts multipart `file` and `selfie` images (JPEG or PNG, up to 10 MiB each). Omitting `document_type` selects passport and returns null for that field. An explicit passport value is trimmed and lowercased for lookup only. The response echoes the original supported value and optional `station_id`. Explicit blank or unsupported types receive HTTP 422 with `{"detail":"Unsupported document type."}` after upload validation and before graph execution. `GET /health` checks process availability.

## Stage 2 architecture

One compiled LangGraph workflow processes each request without a checkpointer.

```mermaid
flowchart LR
    R[Router and registry] --> E[Extraction]
    E --> V[Validation]
    E --> B[Biometrics]
    B --> F[Forensics]
    V --> J[Explicit join]
    F --> J
    J --> S[Supervisor and passport policy]
    S --> A[Response adapter]
```

The router owns `input` with transient uploads and metadata. Extraction owns `document` and delegates async extraction and normalization to the registered handler. Only `PassportHandler` is registered. It supplies the passport prompt and Pydantic schema to the Gemini transport. Its printed fields remain independent of the typed raw payload and the decoded MRZ. The validation node delegates to the same handler, which runs the TD3 services and returns `validation`.

The biometrics node owns `biometrics`. It compares the two faces and tries document-only detection once if comparison supplies no box. The forensics node owns `forensics`. It reuses that box or continues with general image analysis alone. Validation and biometrics run in the same superstep. The supervisor waits on a single multi-source edge from validation and forensics, then writes `assessment` using the pure `assess_risk` function in `app/graph/assessment.py`. The policy is passport-only. Every node returns only its section and new contributions to additive flags, errors and trace.

`app/evidence.py` maps PASS and FAIL to true and false. INCONCLUSIVE, ERROR, NOT_APPLICABLE and NOT_RUN have null boolean outcomes. A measured ELA score establishes availability only. Anomaly evidence is separate. A skipped portrait check can coexist with a general measurement. No score represents proof of identity, fraud or authorization for action.

`app/schemas/response_adapter.py` projects the six sections onto the legacy 24 fields plus passport_validation. The internal trace includes biometrics. The public trace retains four stages, grouping biometric work under forensics. Never log state or enable payload tracing on sensitive scans. No templates or scans are stored by the application. OCR sends the document to Gemini in live use.

## Stage 2.6 passport findings

Use `passport_validation.comparison_status` for the review summary. Its `fields` object covers last_name, first_name, document_number, nationality, dob, sex, expiry and personal_number. Every field carries a status and a safe code. MATCHED requires agreement of all applicable fields. MISMATCHED takes precedence over incomplete data. INCONCLUSIVE indicates insufficient evidence. NOT_APPLICABLE excludes an absent optional number. NOT_RUN covers skipped work when MRZ decoding fails.

The same object exposes mrz_structure, date_checks, reference_date, birth_date, issue_date, expiry_date and expiration. Full dates are ISO strings or null. Only independently printed full years can establish absolute dates. The server uses its local date unless `PassportHandler.validate(..., reference_date=...)` receives a test date. Expiration is EXPIRED after the expiry day, NOT_EXPIRED through that day and INCONCLUSIVE without a reliable full date. These checks run even when MRZ processing fails. Printed nationality and personal_number are added to viz_data. Existing upload and health contracts are unchanged.

## Legacy scoring compatibility

- A completed request can return HTTP 200 with incomplete checks. Read `flags`, `errors` and `risk_brief`. An unavailable checksum, incomplete four-field comparison, unavailable face match or unavailable ELA produces `MANUAL_REVIEW` with null `risk_score` and `risk_level`. Completed findings remain available.
- `field_cross_check_results` contains `document_number`, `dob`, `expiry` and `sex`. Each value is true for agreement, false for disagreement or null for unavailable. The entire map is null when the MRZ cannot be decoded. The legacy map intentionally omits the additional review fields.
- `field_cross_check_passed` is false for any observed disagreement, even when another comparison is unavailable. Otherwise it is true for four matches and null for incomplete data. Mismatch strings identify fields without embedding extracted values.
- Missing or malformed TD3 data leaves readable printed fields available. Skipped checksums return null. An incorrect check digit on a structurally valid MRZ returns false. The legacy `mrz_data` key returns null. Use `mrz_decoded` for parsed fields.
- Unavailable face measurements and unavailable tampering scores return null. A completed face mismatch returns false. The heatmap and document portrait coordinates can still be available when face comparison fails.
- Complete scans retain the original scoring policy. Risk bands start at 0, 20, 50 and 75. Use the server level and recommendation directly. Human review must consider the additional passport findings separately.

## Offline regression checks

Run `uv sync --frozen` and `uv run --frozen python -m unittest discover -s tests -v` here. The synthetic fixture in `tests/complete_scan.json` records the original scoring response and display, with raw MRZ text omitted. The tests generate synthetic check digits in memory and stub provider calls and face inference.

From `aeroscan-frontend`, run `node --test tests/scan.test.mjs` with Node 24 for the display transformations.
