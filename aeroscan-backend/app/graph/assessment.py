from app.graph.state import Assessment


def assess_risk(
    *,
    mrz_checksum_valid: bool | None,
    field_cross_check_passed: bool | None,
    face_match_verified: bool | None,
    face_match_score: float | None,
    tampering_score: float | None,
    flags: list[str],
) -> Assessment:
    """Apply the original scoring policy only when required evidence is complete."""
    missing = []
    if mrz_checksum_valid is None:
        missing.append("MRZ checksums")
    if field_cross_check_passed is None or "FIELD_CROSS_CHECK_INCOMPLETE" in flags:
        missing.append("printed field comparisons")
    if face_match_verified is None or face_match_score is None:
        missing.append("face comparison")
    if tampering_score is None:
        missing.append("document forensics")
    if missing:
        return {
            "risk_score": None,
            "risk_level": None,
            "final_decision": "MANUAL_REVIEW",
            "risk_brief": "Incomplete checks: " + ", ".join(missing) + ".",
        }

    photo_tamper_flags = {"SUSPICIOUS_PHOTO_SEAM", "PHOTO_ELA_MISMATCH"}
    photo_splice_detected = bool(photo_tamper_flags.intersection(flags))

    risk_score = 0.0
    if not mrz_checksum_valid:
        risk_score += 20
    if not field_cross_check_passed:
        risk_score += 20
    if not face_match_verified:
        risk_score += 50
    risk_score += min(tampering_score, 100) * 0.30
    if photo_splice_detected:
        risk_score += 40
    risk_score = min(risk_score, 100.0)

    if risk_score < 20:
        risk_level, decision = "LOW", "APPROVE"
    elif risk_score < 50:
        risk_level, decision = "MEDIUM", "MANUAL_REVIEW"
    elif risk_score < 75:
        risk_level, decision = "HIGH", "MANUAL_REVIEW"
    else:
        risk_level, decision = "CRITICAL", "REJECT"

    brief = (
        f"MRZ checksum validity={mrz_checksum_valid}, VIZ/MRZ cross-check passed={field_cross_check_passed}, "
        f"face match verified={face_match_verified} (score={face_match_score:.1f}%), "
        f"tampering score={tampering_score:.1f}/100"
        f"{', photo splice detected' if photo_splice_detected else ''}. "
        f"Aggregate risk={risk_score:.1f}/100 -> {risk_level}."
    )

    return {
        "risk_score": round(risk_score, 2),
        "risk_level": risk_level,
        "final_decision": decision,
        "risk_brief": brief,
    }
