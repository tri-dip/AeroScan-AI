import type { FieldComparison, RiskFactor, ScanApiResponse, TamperedRegion } from "./types";

function display(value: string | null | undefined): string {
  return value?.trim() || "—";
}

function outcome(value: boolean | null | undefined): FieldComparison["status"] {
  if (value == null) return "Unavailable";
  return value ? "Matched" : "Mismatched";
}

export function buildFieldComparisons(res: ScanApiResponse): FieldComparison[] {
  const viz = res.viz_data ?? {};
  const mrz = res.mrz_decoded ?? {};
  const checks = res.field_cross_check_results;
  if (!res.viz_data && !res.mrz_decoded) return [];

  return [
    { field: "Surname", viz: display(viz.last_name), mrz: display(mrz.surname), status: "Unexamined" },
    { field: "Given Names", viz: display(viz.first_name), mrz: display(mrz.given_names), status: "Unexamined" },
    {
      field: "Document No.", viz: display(viz.document_number), mrz: display(mrz.document_number),
      status: outcome(checks?.document_number),
    },
    { field: "Nationality", viz: "—", mrz: display(mrz.nationality), status: "Unexamined" },
    { field: "Date of Birth", viz: display(viz.dob), mrz: display(mrz.date_of_birth), status: outcome(checks?.dob) },
    { field: "Sex", viz: display(viz.sex), mrz: display(mrz.sex), status: outcome(checks?.sex) },
    { field: "Date of Expiry", viz: display(viz.expiry), mrz: display(mrz.date_of_expiry), status: outcome(checks?.expiry) },
    { field: "Personal No.", viz: "—", mrz: display(mrz.personal_number), status: "Unexamined" },
  ];
}

export function checkStatus(passed: boolean | null | undefined): RiskFactor["status"] {
  if (passed == null) return "unavailable";
  return passed ? "pass" : "fail";
}

export function buildRiskFactors(res: ScanApiResponse): RiskFactor[] {
  const mismatchCount = res.cross_check_mismatches?.length ?? 0;
  const checksum = res.mrz_checksum_valid;
  const agreement = res.field_cross_check_passed;
  let comparison = "Field comparison incomplete";
  if (agreement === true) comparison = "All four checked fields agree";
  if (agreement === false) {
    comparison = mismatchCount
      ? `${mismatchCount} field mismatch${mismatchCount === 1 ? "" : "es"} detected`
      : "Field mismatch detected";
  }

  return [
    {
      label: "MRZ checksums",
      detail: checksum == null ? "Checksum verification unavailable" : "Document number, DOB, expiry and composite",
      score: null,
      status: checkStatus(checksum),
    },
    {
      label: "Printed and MRZ fields",
      detail: comparison,
      score: null,
      status: checkStatus(agreement),
    },
    {
      label: "Face comparison",
      detail: res.face_match_verified == null ? "Face comparison unavailable" : "Document and selfie similarity",
      score: res.face_match_score,
      status: checkStatus(res.face_match_verified),
    },
    buildForensicsFactor(res),
  ];
}

export function buildForensicsFactor(res: ScanApiResponse): RiskFactor {
  const tampering = res.tampering_score;
  let analysisStatus: RiskFactor["status"] = "unavailable";
  if (tampering != null) {
    const flagged = res.flags.some((flag) => flag in FORENSICS_FLAG_TEXT);
    const partial = res.flags.includes("PHOTO_SPLICE_CHECK_SKIPPED");
    analysisStatus = flagged || partial ? "warn" : "pass";
  }
  return {
    label: "Image forensics",
    detail: tampering == null ? "Image analysis unavailable" : describeForensicsFlags(res.flags),
    score: tampering,
    status: analysisStatus,
    statusLabel: analysisStatus === "pass" ? "Measured" : undefined,
  };
}

const FORENSICS_FLAG_TEXT: Record<string, string> = {
  ELA_ANOMALY_DETECTED: "compression-error hotspots",
  SUSPICIOUS_PHOTO_SEAM: "sharp edge around the portrait boundary",
  PHOTO_ELA_MISMATCH: "compression mismatch on the portrait",
  LOCALIZED_NOISE_ANOMALY: "irregular sensor-noise pattern",
};

function describeForensicsFlags(flags: string[]): string {
  const hits = flags.map((f) => FORENSICS_FLAG_TEXT[f]).filter(Boolean);
  if (flags.includes("PHOTO_SPLICE_CHECK_SKIPPED")) {
    return ["Portrait check skipped.", ...hits].join(" ");
  }
  return hits.length > 0
    ? `Error-level analysis detected: ${hits.join(", ")}.`
    : "No compression or noise flags reported.";
}

const FACE_REGION_FLAGS: Record<string, string> = {
  SUSPICIOUS_PHOTO_SEAM: "sharp edge discontinuity around the portrait boundary",
  PHOTO_ELA_MISMATCH: "compression-history mismatch between the portrait and the surrounding document",
};

export function buildTamperedRegions(
  res: ScanApiResponse,
  imageSize: { width: number; height: number }
): TamperedRegion[] {
  const bbox = res.face_match_bbox;
  if (res.tampering_score == null || !bbox || bbox.length !== 4 || !imageSize.width || !imageSize.height) return [];

  const hitFlags = res.flags.filter((f) => f in FACE_REGION_FLAGS);
  if (hitFlags.length === 0) return [];

  const [x1, y1, x2, y2] = bbox;
  if (x1 < 0 || y1 < 0 || x2 <= x1 || y2 <= y1 || x2 > imageSize.width || y2 > imageSize.height) return [];

  return [
    {
      id: "face-region",
      label: "Portrait Region Anomaly",
      detail: `Detected: ${hitFlags.map((f) => FACE_REGION_FLAGS[f]).join("; ")}.`,
      left: (x1 / imageSize.width) * 100,
      top: (y1 / imageSize.height) * 100,
      width: ((x2 - x1) / imageSize.width) * 100,
      height: ((y2 - y1) / imageSize.height) * 100,
    },
  ];
}

export function mapDecision(
  finalDecision: string | null
): "approve" | "inspect" | "reject" | null {
  switch (finalDecision) {
    case "APPROVE":
      return "approve";
    case "REJECT":
      return "reject";
    case "MANUAL_REVIEW":
      return "inspect";
    default:
      return null;
  }
}
