from dataclasses import dataclass
from datetime import datetime

from pydantic import BaseModel, Field, model_validator


class DetectionConfig(BaseModel):
    seed: int = Field(42, ge=0, le=2**32 - 1)
    contamination: float = Field(0.05, gt=0, le=0.25)
    medium_threshold: int = Field(30, ge=1, le=99)
    high_threshold: int = Field(70, ge=2, le=100)
    ml_weight: float = Field(0.45, ge=0, le=1)
    graph_weight: float = Field(0.68, ge=0, le=1)
    rule_weight: float = Field(0.58, ge=0, le=1)
    burst_count: int = Field(6, ge=3, le=100)
    burst_minutes: int = Field(15, ge=1, le=1440)
    repetition_count: int = Field(3, ge=3, le=20)
    repetition_tolerance: float = Field(0.10, gt=0, le=0.5)
    repetition_hours: int = Field(24, ge=1, le=168)
    rapid_minutes: int = Field(60, ge=1, le=1440)
    rapid_amount_tolerance: float = Field(0.25, gt=0, le=0.75)
    cycle_hours: int = Field(48, ge=1, le=168)
    connectivity_minimum: int = Field(8, ge=3, le=1000)
    unusual_z: float = Field(3.0, ge=2, le=10)

    @model_validator(mode="after")
    def verify_thresholds(self):
        if self.medium_threshold >= self.high_threshold:
            raise ValueError("Medium threshold must be below high threshold.")
        if not any((self.ml_weight, self.graph_weight, self.rule_weight)):
            raise ValueError("Enable at least one detection weight.")
        return self


@dataclass(frozen=True, slots=True)
class Transfer:
    id: int
    source_row: int
    reference: str | None
    when: datetime
    sender: str
    receiver: str
    amount_units: int
    amount: str
    currency: str | None
    label: bool | None


@dataclass(frozen=True, slots=True)
class Evidence:
    code: str
    method: str
    family: str
    strength: float
    accounts: tuple[str, ...]
    transaction_ids: tuple[int, ...]
    start: str
    end: str
    explanation: str


def evidence(code, method, family, strength, transfers, explanation, accounts=None):
    if accounts is None:
        accounts = tuple(dict.fromkeys(account for tx in transfers for account in (tx.sender, tx.receiver)))
    return Evidence(
        code, method, family, strength, accounts, tuple(tx.id for tx in transfers),
        transfers[0].when.isoformat(), transfers[-1].when.isoformat(), explanation,
    )
