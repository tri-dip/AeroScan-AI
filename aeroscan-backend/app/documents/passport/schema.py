from pydantic import BaseModel, Field, field_validator


class DocumentExtraction(BaseModel):
    viz_first_name: str | None = Field(
        None,
        description="Given name(s) exactly as printed on the visual data page (NOT read from the MRZ).",
    )
    viz_last_name: str | None = Field(
        None,
        description="Surname exactly as printed on the visual data page (NOT read from the MRZ).",
    )
    viz_document_number: str | None = Field(
        None,
        description="Document/passport number exactly as printed on the visual data page (NOT read from the MRZ).",
    )
    viz_dob: str | None = Field(
        None,
        description="Date of birth as printed on the visual data page, converted to YYMMDD format. Read from the printed date, NOT from the MRZ.",
    )
    viz_expiry: str | None = Field(
        None,
        description="Expiry date as printed on the visual data page, converted to YYMMDD format. Read from the printed date, NOT from the MRZ.",
    )
    viz_sex: str | None = Field(
        None,
        description="Sex exactly as printed on the visual data page: 'M', 'F', or 'X'. NOT read from the MRZ.",
    )
    viz_nationality: str | None = Field(
        None, description="Holder's printed nationality verbatim, never the issuer or MRZ nationality."
    )
    viz_personal_number: str | None = Field(
        None, description="Printed personal number only if explicitly present. Never use the passport number."
    )
    viz_dob_full: str | None = Field(
        None, description="Printed birth date as YYYY-MM-DD only if all four year digits are visible."
    )
    viz_expiry_full: str | None = Field(
        None, description="Printed expiry as YYYY-MM-DD only if all four year digits are visible."
    )
    viz_issue_date: str | None = Field(
        None, description="Printed issue date as YYYY-MM-DD or YYMMDD when only two year digits are printed."
    )
    mrz_line1: str | None = Field(
        None,
        description="Exact first line of the Machine Readable Zone (MRZ), transcribed character-for-character including every '<' filler character. 44 characters for a TD3 (passport) document.",
    )
    mrz_line2: str | None = Field(
        None,
        description="Exact second line of the Machine Readable Zone (MRZ), transcribed character-for-character including every '<' filler character. 44 characters for a TD3 (passport) document.",
    )

    @field_validator("*")
    @classmethod
    def blank_is_missing(cls, value: str | None) -> str | None:
        # Keep nonblank observations verbatim, especially original printed names.
        return value if value and value.strip() else None


EXTRACTION_PROMPT = (
    "You are analyzing a scanned identity document (passport or national ID) for a "
    "border-security screening system. This system's core function is cross-checking "
    "the printed data page against the Machine Readable Zone (MRZ) to detect tampering "
    "- so you MUST read both zones INDEPENDENTLY AND FAITHFULLY, even if they appear to "
    "disagree with each other.\n\n"
    "1) VISUAL INSPECTION ZONE (VIZ): Read the printed, human-readable fields on the "
    "data page - given name(s), surname, document number, date of birth, expiry date, "
    "sex, nationality, optional personal number and issue date. Preserve name spelling, "
    "accents, punctuation and component order. Do not transliterate or abbreviate names. "
    "Never substitute the issuer for nationality or a document number for a personal number. "
    "Use YYMMDD for viz_dob and viz_expiry. Also transcribe viz_dob_full and viz_expiry_full "
    "as YYYY-MM-DD only when the full year is independently visible in print. Never guess a "
    "century. Leave absent, ambiguous or unreadable fields null. Read these values from the printed "
    "text itself - do NOT copy or infer them from the MRZ.\n\n"
    "2) MACHINE READABLE ZONE (MRZ): Transcribe the 2-line MRZ printed at the bottom of "
    "the document EXACTLY as printed, character for character, including every '<' "
    "filler character. Put each line in its own field without spaces or line breaks. "
    "For a TD3 passport, check both 44-character rows against the image, especially "
    "repeated '<' characters and final check digits. Never invent padding or digits. "
    "Do NOT correct, normalize, or reconcile it with the VIZ fields - "
    "transcribe exactly what is visually present, even if it looks like it contains an "
    "error.\n\n"
    "Return null for unreadable fields or missing lines. Keep all other readable fields.\n\n"
    "CRITICAL: If the VIZ and MRZ appear inconsistent with each other (different dates, "
    "different names, different numbers), transcribe BOTH exactly as printed anyway. Do "
    "NOT silently correct one zone to match the other. A disagreement between the two "
    "zones is exactly the kind of tampering this system exists to catch - 'fixing' it in "
    "your transcription would hide the fraud instead of surfacing it."
)
