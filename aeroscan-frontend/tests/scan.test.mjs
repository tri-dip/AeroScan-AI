import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { buildFieldComparisons, buildRiskFactors, buildTamperedRegions, fullDate, mapDecision } from "../lib/scan-transform.ts";

import { checkHealth, scanDocument } from "../lib/api.ts";
import { imageError } from "../lib/images.ts";

const fixture = new URL("../../aeroscan-backend/tests/complete_scan.json", import.meta.url);
const { response } = JSON.parse(readFileSync(fixture, "utf8"));
const complete = {
  ...response,
  field_cross_check_results: { document_number: true, dob: true, expiry: true, sex: true },
};

test("legacy response keeps its four results without claiming an expanded comparison", () => {
  const fields = buildFieldComparisons(complete);
  assert.equal(fields.filter((row) => row.status === "Matched").length, 4);
  assert.equal(fields.filter((row) => row.status === "Unexamined").length, 4);
  assert.equal(mapDecision(complete.final_decision), "approve");
  assert.deepEqual(buildRiskFactors(complete).map((factor) => factor.status), ["pass", "unavailable", "pass", "pass"]);
});

test("a server mismatch survives an unavailable comparison", () => {
  const fields = buildFieldComparisons({
    ...complete,
    field_cross_check_results: { ...complete.field_cross_check_results, dob: false, sex: null },
  });
  assert.equal(fields.find((row) => row.field === "Date of Birth").status, "Mismatched");
  assert.equal(fields.find((row) => row.field === "Sex").status, "Unavailable");
});

test("a face mismatch alone does not mark the portrait as tampered", () => {
  const result = { ...complete, flags: ["FACE_MATCH_FAILED"], face_match_verified: false };
  assert.deepEqual(buildTamperedRegions(result, { width: 200, height: 100 }), []);
  assert.equal(buildRiskFactors(result)[2].status, "fail");
});

test("incomplete checks have no numeric fallback or success text", () => {
  const result = {
    ...response,
    mrz_checksum_valid: null,
    field_cross_check_passed: null,
    face_match_score: null,
    face_match_verified: null,
    tampering_score: null,
    flags: ["ELA_ANALYSIS_ERROR"],
    final_decision: "MANUAL_REVIEW",
  };
  for (const factor of buildRiskFactors(result)) {
    assert.equal(factor.status, "unavailable");
    assert.equal(factor.score, null);
    assert.doesNotMatch(factor.detail, /agree|no .*anomalies/i);
  }
  assert.equal(mapDecision(result.final_decision), "inspect");
  assert.equal(buildFieldComparisons(result).filter((row) => row.status === "Unavailable").length, 4);
});

test("both inputs allow JPEG or PNG up to and including 10 MiB", () => {
  for (const type of ["image/jpeg", "image/jpg", "image/png"]) {
    assert.equal(imageError({ type, size: 10 * 1024 * 1024 }), null);
    assert.match(imageError({ type, size: 10 * 1024 * 1024 + 1 }), /10 MiB/);
    assert.match(imageError({ type, size: 0 }), /empty/);
  }
  assert.match(imageError({ type: "application/pdf", size: 10 }), /JPEG/);
});

test("health requires a successful response with status ok", async t => {
  const signal = new AbortController().signal;
  const fetch = t.mock.method(globalThis, "fetch", async (url, options) => {
    assert.match(url, /\/health$/);
    assert.equal(options.signal, signal);
    assert.equal(options.cache, "no-store");
    return Response.json({ status: "ok" });
  });
  assert.equal(await checkHealth(signal), true);
  fetch.mock.mockImplementation(async () => Response.json({ status: "error" }));
  assert.equal(await checkHealth(signal), false);
  fetch.mock.mockImplementation(async () => { throw new Error(); });
  assert.equal(await checkHealth(signal), false);
});

test("passport scan sends only the original multipart inputs and supports abort", async t => {
  const signal = new AbortController().signal;
  const image = new File(["stub"], "synthetic.png", { type: "image/png" });
  const capture = new Blob(["frame"], { type: "image/jpeg" });
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json(complete));
  assert.deepEqual(await scanDocument(image, capture, signal), complete);
  const [url, options] = fetch.mock.calls[0].arguments;
  assert.ok(url.endsWith("/api/scan/"));
  assert.equal(options.method, "POST");
  assert.equal(options.headers, undefined);
  assert.equal(options.signal, signal);
  assert.deepEqual([...options.body.keys()], ["file", "selfie"]);
  assert.equal(options.body.get("file").name, "synthetic.png");
  assert.equal(options.body.get("selfie").name, "selfie.jpg");
});

test("HTTP errors and malformed results cannot look like completed scans", async t => {
  const image = new Blob(["stub"]);
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({ detail: "Try again" }, { status: 500 }));
  await assert.rejects(scanDocument(image, image), /Try again/);
  fetch.mock.mockImplementation(async () => Response.json({}));
  await assert.rejects(scanDocument(image, image), /incomplete response/);
});

test("portrait findings use image coordinates and never infer confidence", () => {
  const result = { ...complete, flags: ["PHOTO_ELA_MISMATCH"], face_match_bbox: [10, 20, 30, 40] };
  const size = { width: 200, height: 100 };
  const [region] = buildTamperedRegions(result, size);
  assert.deepEqual([region.left, region.top, region.width, region.height], [5, 20, 10, 20]);
  assert.equal("confidence" in region, false);
  assert.deepEqual(buildTamperedRegions({ ...result, tampering_score: null }, size), []);
  assert.deepEqual(buildTamperedRegions({ ...result, face_match_bbox: [20, 10, 0, 10] }, size), []);
  const skipped = buildRiskFactors({ ...complete, flags: ["PHOTO_SPLICE_CHECK_SKIPPED"] })[3];
  assert.equal(skipped.status, "warn");
  assert.match(skipped.detail, /skipped/);
});


test("expanded rows show each server status even when visible strings agree", () => {
  const fields = {
    last_name: { status: "MISMATCHED" },
    first_name: { status: "INCONCLUSIVE", code: "POSSIBLE_TRUNCATION" },
    document_number: { status: "MATCHED" },
    nationality: { status: "MATCHED" },
    dob: { status: "MATCHED" },
    sex: { status: "NOT_RUN" },
    expiry: { status: "MATCHED" },
    personal_number: { status: "NOT_APPLICABLE" },
  };
  const result = {
    ...complete, viz_data: { ...complete.viz_data, nationality: "INDIAN" },
    passport_validation: { fields, comparison_status: "MISMATCHED", birth_date: "2000-01-01" },
  };
  const rows = buildFieldComparisons(result);
  assert.deepEqual(rows.map(row => row.status), ["Mismatched", "Inconclusive", "Matched", "Matched",
    "Matched", "Not run", "Matched", "Not applicable"]);
  assert.match(rows[1].detail, /shortened/);
  assert.equal(rows[3].viz, "INDIAN");
  assert.equal(rows[4].viz, "1 Jan 2000");
  assert.equal(rows[4].mrz, "000101");
  assert.equal(rows[6].viz, complete.viz_data.expiry);
  assert.equal(buildRiskFactors(result)[1].status, "fail");
});

test("expanded summary supersedes the legacy pass and never resolves dates in the browser", () => {
  for (const [comparison_status, expected] of [["MATCHED", "pass"], ["MISMATCHED", "fail"],
    ["NOT_RUN", "unavailable"], ["INCONCLUSIVE", "unavailable"], ["NOT_APPLICABLE", "unavailable"]]) {
    const result = { ...complete, passport_validation: { comparison_status } };
    const summary = buildRiskFactors(result)[1];
    assert.equal(summary.status, expected);
    assert.equal(summary.statusLabel.toUpperCase().replaceAll(" ", "_"), comparison_status);
  }
  assert.equal(fullDate(null), undefined);
  assert.equal(fullDate("2024-02-29"), "29 Feb 2024");
});

test("unreadable MRZ retains printed nationality and personal number without a match", () => {
  const result = {
    ...complete, mrz_decoded: null, viz_data: { nationality: "INDIAN", personal_number: "TEST" },
    passport_validation: { fields: { nationality: {status: "NOT_RUN"}, personal_number: {status: "NOT_RUN"} } },
  };
  const rows = buildFieldComparisons(result);
  assert.equal(rows[7].viz, "TEST");
  assert.equal(rows[7].status, "Not run");
  assert.equal(rows[3].mrz, "—");
  assert.equal(rows[3].status, "Not run");
});
