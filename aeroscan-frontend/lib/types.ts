export interface TamperedRegion {
  id: string;
  label: string;
  detail: string;
  left: number;
  top: number;
  width: number;
  height: number;
}

export type PassportField = "last_name" | "first_name" | "document_number" | "nationality"
  | "dob" | "sex" | "expiry" | "personal_number";

export type ComparisonStatus = "MATCHED" | "MISMATCHED" | "INCONCLUSIVE" | "NOT_APPLICABLE" | "NOT_RUN";

export interface ValidationFinding {
  status: "PASS" | "FAIL" | "INCONCLUSIVE" | "NOT_RUN";
  code: string;
}

export interface PassportValidation {
  fields: Record<PassportField, { status: ComparisonStatus; code: string }>;
  comparison_status: ComparisonStatus;
  mrz_structure: ValidationFinding;
  expiration: "EXPIRED" | "NOT_EXPIRED" | "INCONCLUSIVE";
  reference_date: string;
  birth_date: string | null;
  issue_date: string | null;
  expiry_date: string | null;
  date_checks: Record<string, ValidationFinding>;
}

export interface FieldComparison {
  field: string;
  viz: string;
  mrz: string;
  status: "Matched" | "Mismatched" | "Inconclusive" | "Not applicable" | "Not run" | "Unavailable" | "Unexamined";
  detail?: string;
}

export interface RiskFactor {
  statusLabel?: string;
  label: string;
  detail: string;
  score: number | null;
  status: "pass" | "warn" | "fail" | "unavailable";
}

// Mirrors aeroscan-backend's app.schemas.api_models.ScanResponse.
export interface ScanApiResponse {
  file_name: string;
  document_type: string | null;
  station_id: string | null;

  viz_data: Record<string, string | null> | null;
  mrz_data: Record<string, string | null> | null;
  mrz_decoded: Record<string, string | null> | null;

  mrz_checksum_valid: boolean | null;
  mrz_checksum_results: Record<string, boolean> | null;
  cross_check_mismatches: string[] | null;
  field_cross_check_results?: Record<"document_number" | "dob" | "expiry" | "sex", boolean | null> | null;
  field_cross_check_passed: boolean | null;
  passport_validation?: PassportValidation | null;

  tampering_score: number | null;
  ela_heatmap_base64: string | null;
  face_match_score: number | null;
  face_match_similarity: number | null;
  face_match_verified: boolean | null;
  face_match_bbox: [number, number, number, number] | null;

  risk_level: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL" | null;
  risk_score: number | null;
  risk_brief: string | null;
  final_decision: string | null;

  flags: string[];
  errors: string[];
  node_trace: string[];
}
