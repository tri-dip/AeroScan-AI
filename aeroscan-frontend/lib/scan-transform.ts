import type { ComparisonStatus, PassportField, FieldComparison, RiskFactor, ScanApiResponse, TamperedRegion } from "./types";

function display(value: string | null | undefined): string {
  return value?.trim() || "—";
}

const labels: Record<ComparisonStatus, FieldComparison["status"]> = {
  MATCHED: "Matched", MISMATCHED: "Mismatched", INCONCLUSIVE: "Inconclusive",
  NOT_APPLICABLE: "Not applicable", NOT_RUN: "Not run",
};

const details: Record<string, string> = {
  POSSIBLE_TRUNCATION: "The MRZ may have shortened this name.",
  UNSUPPORTED_NAME: "The name cannot be normalized reliably.",
  TRANSLITERATION_UNCERTAIN: "Transliteration is uncertain.",
  MISSING_NAME: "Name missing on one or both sides.",
  MISSING_NATIONALITY: "Nationality missing on one or both sides.",
  UNKNOWN_NATIONALITY: "Nationality is unspecified.",
  UNSUPPORTED_NATIONALITY: "Unsupported nationality label or code.",
  MISSING_PERSONAL_NUMBER: "Number missing on one side.",
  UNSUPPORTED_PERSONAL_NUMBER: "Number format cannot be compared.",
  PRINTED_DATES_CONFLICT: "Printed date readings conflict.",
};

const dateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
});

export function fullDate(iso?: string | null) {
  return iso ? dateFormat.format(new Date(iso)) : undefined;
}

export function comparisonBadge(status?: ComparisonStatus): Pick<RiskFactor, "status" | "statusLabel"> {
  return {
    status: status === "MATCHED" ? "pass" : status === "MISMATCHED" ? "fail" : "unavailable",
    statusLabel: status ? labels[status] : "Unavailable",
  };
}

function outcome(value: boolean | null | undefined): FieldComparison["status"] {
  if (value == null) return "Unavailable";
  return value ? "Matched" : "Mismatched";
}

export function buildFieldComparisons(res: ScanApiResponse): FieldComparison[] {
  const viz = res.viz_data ?? {};
  const mrz = res.mrz_decoded ?? {};
  const checks = res.field_cross_check_results;
  const review = res.passport_validation;
  if (!review && !res.viz_data && !res.mrz_decoded) return [];

  function row(field: string, key: PassportField, decoded: string, formatted?: string): FieldComparison {
    const finding = review?.fields[key];
    const legacy = key === "document_number" || key === "dob" || key === "expiry" || key === "sex"
      ? outcome(checks?.[key]) : "Unexamined";
    return {
      field, viz: formatted ?? display(viz[key]), mrz: display(mrz[decoded]),
      status: finding ? labels[finding.status] : review ? "Unavailable" : legacy,
      detail: finding && details[finding.code],
    };
  }

  return [
    row("Surname", "last_name", "surname"),
    row("Given Names", "first_name", "given_names"),
    row("Document No.", "document_number", "document_number"),
    row("Nationality", "nationality", "nationality"),
    row("Date of Birth", "dob", "date_of_birth", fullDate(review?.birth_date)),
    row("Sex", "sex", "sex"),
    row("Date of Expiry", "expiry", "date_of_expiry", fullDate(review?.expiry_date)),
    row("Personal No.", "personal_number", "personal_number"),
  ];
}

export function checkStatus(passed: boolean | null | undefined): RiskFactor["status"] {
  if (passed == null) return "unavailable";
  return passed ? "pass" : "fail";
}

export function buildRiskFactors(res: ScanApiResponse): RiskFactor[] {
  const summary = res.passport_validation?.comparison_status;
  const checksum = res.mrz_checksum_valid;
  const comparison = summary === "MATCHED" ? "All applicable fields agree"
    : summary === "MISMATCHED" ? "Review differences in Document validation"
    : summary === "NOT_RUN" ? "Field comparisons were not run"
    : summary ? "Field comparison incomplete" : "Expanded comparison unavailable";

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
      ...comparisonBadge(summary),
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
