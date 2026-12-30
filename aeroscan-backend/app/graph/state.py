import operator
from dataclasses import dataclass, field
from typing import Annotated, TypedDict

from app.documents.base import Document
from app.documents.passport.handler import PassportChecks
from app.documents.passport.schema import DocumentExtraction
from app.evidence import Evidence


@dataclass(frozen=True, repr=False)
class ScanInput:
    file_name: str
    image_bytes: bytes
    selfie_image_bytes: bytes
    document_type: str
    requested_type: str | None
    station_id: str | None


@dataclass(frozen=True)
class Biometrics:
    match: Evidence
    similarity: float | None
    bbox: list[int] | None


@dataclass(frozen=True)
class Forensics:
    ela: Evidence
    portrait: Evidence
    anomalies: tuple[Evidence, ...]
    heatmap: str | None = field(repr=False)


class Assessment(TypedDict):
    risk_level: str | None
    risk_score: float | None
    risk_brief: str
    final_decision: str


class ScanState(TypedDict, total=False):
    input: ScanInput
    document: Document[DocumentExtraction]
    validation: PassportChecks
    biometrics: Biometrics
    forensics: Forensics
    assessment: Assessment
    flags: Annotated[list[str], operator.add]
    errors: Annotated[list[str], operator.add]
    node_trace: Annotated[list[str], operator.add]
