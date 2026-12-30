from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class Status(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"
    ERROR = "ERROR"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    NOT_RUN = "NOT_RUN"


@dataclass(frozen=True)
class Evidence:
    check_id: str
    category: Literal["validation", "biometrics", "forensics"]
    status: Status
    source: str
    code: str
    measurement: float | None = None

    @property
    def outcome(self) -> bool | None:
        return {Status.PASS: True, Status.FAIL: False}.get(self.status)


def outcome_status(value: bool | None) -> Status:
    if value is None:
        return Status.INCONCLUSIVE
    return Status.PASS if value else Status.FAIL
