import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { buildFieldComparisons, buildRiskFactors, buildTamperedRegions, mapDecision } from "../lib/scan-transform.ts";

const fixture = new URL("../../aeroscan-backend/tests/complete_scan.json", import.meta.url);
const { response } = JSON.parse(readFileSync(fixture, "utf8"));
const complete = {
  ...response,
  field_cross_check_results: { document_number: true, dob: true, expiry: true, sex: true },
};

test("complete scan uses server outcomes and leaves display-only rows unexamined", () => {
  const fields = buildFieldComparisons(complete);
  assert.equal(fields.filter((row) => row.status === "Matched").length, 4);
  assert.equal(fields.filter((row) => row.status === "Unexamined").length, 4);
  assert.equal(mapDecision(complete.final_decision), "approve");
  assert.deepEqual(buildRiskFactors(complete).map((factor) => factor.status), ["pass", "pass", "pass", "pass"]);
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
