from dataclasses import dataclass, field
from typing import Literal, Protocol


@dataclass(frozen=True)
class PrintedFields:
    first_name: str | None
    last_name: str | None
    document_number: str | None
    dob: str | None
    expiry: str | None
    sex: str | None
    nationality: str | None = None
    personal_number: str | None = None


@dataclass(frozen=True)
class Document[T]:
    printed: PrintedFields | None = field(repr=False)
    payload: T | None = field(repr=False)
    status: Literal["extracted", "error"] = "extracted"


@dataclass(frozen=True)
class Validation[T]:
    details: T
    flags: list[str]
    errors: list[str]


class DocumentHandler[T, V](Protocol):
    document_type: str
    applicable_checks: frozenset[str]

    async def extract(self, image: bytes) -> T: ...
    def normalize(self, raw: T) -> Document[T]: ...
    def validate(self, document: Document[T]) -> Validation[V]: ...
