from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import and_, or_, select

from app.database.models import Transaction, TransactionResult


BANDS = ("low", "medium", "high")
METHODS = ("rules", "isolation_forest", "graph", "hybrid")


class DateRange(BaseModel):
    from_date: date | None = None
    to_date: date | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValueError("The start date must be on or before the end date.")
        return self

    def conditions(self):
        result = []
        if self.from_date:
            result.append(Transaction.timestamp >= self.from_date.isoformat())
        if self.to_date:
            result.append(Transaction.timestamp <= self.to_date.isoformat() + "~")
        return result


class TransactionFilters(DateRange):
    query: str = Field(default="", max_length=255)
    account: str = Field(default="", max_length=255)
    transaction_type: str = Field(default="", max_length=255)
    risk_band: Literal["", "low", "medium", "high"] = ""
    state: Literal["", "flagged", "clear"] = ""
    min_amount: Decimal | None = Field(default=None, ge=0, lt=10**12, max_digits=18, decimal_places=6)
    max_amount: Decimal | None = Field(default=None, ge=0, lt=10**12, max_digits=18, decimal_places=6)
    sort: Literal["risk", "latest", "amount", "ai_priority"] = "risk"
    flagged: bool = False
    offset: int = Field(0, ge=0, le=50_000)
    limit: int = Field(10, ge=1, le=100)

    @model_validator(mode="after")
    def validate_amounts(self):
        if self.min_amount is not None and self.max_amount is not None and self.min_amount > self.max_amount:
            raise ValueError("The minimum amount must be at most the maximum.")
        return self

    def conditions(self):
        result = super().conditions()
        if query := self.query.strip():
            result.append(or_(*(
                column.icontains(query, autoescape=True)
                for column in (Transaction.transaction_id, Transaction.sender_account, Transaction.receiver_account)
            )))
        if self.account:
            result.append(or_(Transaction.sender_account == self.account, Transaction.receiver_account == self.account))
        if self.transaction_type:
            result.append(Transaction.transaction_type == self.transaction_type)
        if self.risk_band:
            result.append(TransactionResult.risk_band == self.risk_band)
        if self.flagged or self.state:
            result.append(TransactionResult.flagged.is_(self.flagged or self.state == "flagged"))
        if self.min_amount is not None:
            result.append(Transaction.amount_units >= int(self.min_amount * 1_000_000))
        if self.max_amount is not None:
            result.append(Transaction.amount_units <= int(self.max_amount * 1_000_000))
        return result

    def order(self):
        ordering = {
            "risk": (TransactionResult.risk_score.desc(), Transaction.source_row.asc()),
            "ai_priority": (TransactionResult.ai_priority.desc().nulls_last(), TransactionResult.risk_score.desc(), Transaction.source_row.asc()),
            "latest": (Transaction.timestamp.desc(), Transaction.source_row.desc()),
            "amount": (Transaction.amount_units.desc(), Transaction.source_row.asc()),
        }
        return ordering[self.sort]


def transaction_rows(dataset_id, run_id, filters, *, outer=False):
    return (
        select(Transaction, TransactionResult).join(
            TransactionResult,
            and_(TransactionResult.transaction_id == Transaction.id, TransactionResult.run_id == run_id),
            isouter=outer,
        ).where(Transaction.dataset_id == dataset_id, *filters.conditions())
    )


def transfer_view(row, result):
    return {
        "id": row.id, "source_row": row.source_row, "transaction_id": row.transaction_id,
        "timestamp": row.timestamp, "sender": row.sender_account, "receiver": row.receiver_account,
        "amount": row.amount, "currency": row.currency, "transaction_type": row.transaction_type,
        "risk_score": result.risk_score if result else None, "risk_band": result.risk_band if result else None,
        "ai_priority": result.ai_priority if result else None,
        "anomaly_score": result.anomaly_score if result else None,
        "flagged": result.flagged if result else False, "evidence": result.evidence if result else [],
        "components": result.components if result else {},
    }


def decimal_text(units: int, count: int = 1):
    value = Decimal(units) / (count * 1_000_000)
    return format(value.quantize(Decimal("0.000001")), "f").rstrip("0").rstrip(".") or "0"


def account_currency_totals(session, dataset_id, accounts):
    if not accounts:
        return {}
    records = session.execute(select(
        Transaction.sender_account, Transaction.receiver_account, Transaction.amount_units, Transaction.currency,
    ).where(Transaction.dataset_id == dataset_id, or_(
        Transaction.sender_account.in_(accounts), Transaction.receiver_account.in_(accounts),
    )))
    found = set(accounts)
    totals = defaultdict(lambda: defaultdict(Counter))
    for sender, receiver, units, currency in records:
        key = currency or "Unspecified"
        if sender in found:
            totals[sender][key].update({"outgoing": units})
        if receiver in found:
            totals[receiver][key].update({"incoming": units})
        for account in {sender, receiver} & found:
            totals[account][key].update({"amount": units, "count": 1})
    return {
        account: [
            {
                "currency": currency, "incoming": decimal_text(item["incoming"]),
                "outgoing": decimal_text(item["outgoing"]), "average": decimal_text(item["amount"], item["count"]),
            }
            for currency, item in sorted(currencies.items())
        ]
        for account, currencies in totals.items()
    }


def account_view(row, totals):
    return {
        "account_identifier": row.account_identifier, "score": row.score, "category": row.category,
        "transaction_count": row.transaction_count, "flagged_count": row.flagged_count,
        "volumes": totals.get(row.account_identifier, []),
    }


def require_completed(run):
    if run is None:
        raise HTTPException(409, "Run analysis for this dataset before using this feature.")
    return run
