from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from typing import Annotated

import networkx as nx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.routes.analysis import latest
from app.api.routes.auth import current_user, database
from app.api.routes.datasets import DEMO_KEY, owned_dataset
from app.analysis.contracts import DetectionConfig, Evidence
from app.analysis.scoring import ACCOUNT_RISK_POLICY, account_risk_score
from app.database.models import AccountResult, Transaction, TransactionResult, User
from app.services.workspace_data import BANDS, METHODS, DateRange, decimal_text, require_completed, transaction_rows, transfer_view


router = APIRouter(tags=["workspace"])
# Fictional account jurisdictions belong only to the bundled synthetic dataset.
DEMO_COUNTRIES = {
    "SHOP-01": "United States", "SUPPLIER-02": "Canada", "PAYROLL-03": "United States",
    "REVIEW-04": "Brazil", "REPEAT-10": "Singapore", "RETAIL-11": "Singapore",
    "BURST-20": "United Kingdom", "CYCLE-31": "United States",
    "CYCLE-32": "United Kingdom", "CYCLE-33": "Singapore",
    **{f"STAFF-{index:02}": "United States" for index in range(7)},
    **{f"BURST-TO-{index}": "Australia" for index in range(6)},
}


class NetworkFilters(DateRange):
    min_amount: Decimal | None = Field(None, ge=0, lt=10**12, decimal_places=6)
    account: str = Field("", max_length=255)
    flagged_only: bool = False


@router.get("/network/{dataset_id}")
def network(
    dataset_id: str, filters: Annotated[NetworkFilters, Query()],
    user: User = Depends(current_user), session: Session = Depends(database),
):
    dataset = owned_dataset(dataset_id, user.id, session)
    if dataset.status != "ready":
        raise HTTPException(409, "Import the dataset before opening its network.")
    run = latest(session, dataset_id, "completed")
    if filters.flagged_only and run is None:
        return {"nodes": [], "edges": [], "truncated": False, "paths": []}
    statement = transaction_rows(dataset_id, run.id if run else None, filters, outer=True)
    if filters.min_amount is not None:
        statement = statement.where(Transaction.amount_units >= int(filters.min_amount * 1_000_000))
    if filters.account:
        statement = statement.where(or_(Transaction.sender_account == filters.account, Transaction.receiver_account == filters.account))
    if filters.flagged_only:
        statement = statement.where(TransactionResult.flagged.is_(True))
    selected = session.execute(statement.order_by(TransactionResult.risk_score.desc(), Transaction.id).limit(401)).all()
    edges = [transfer_view(row, analysis) for row, analysis in selected[:400]]
    ids = {edge["id"] for edge in edges}
    paths = {}
    for edge in edges:
        for signal in edge["evidence"]:
            if signal["code"] not in {"circular_flow", "rapid_movement"}:
                continue
            signature = tuple(signal["transaction_ids"])
            if signature in paths or not set(signature) <= ids:
                continue
            paths[signature] = {"code": signal["code"], "accounts": signal["accounts"], "transaction_ids": signature}
            if len(paths) >= 24:
                break
        if len(paths) >= 24:
            break
    account_ids = sorted({account for edge in edges for account in (edge["sender"], edge["receiver"])})
    risk_by_account = {}
    if run and account_ids:
        risk_by_account = {
            row.account_identifier: row for row in session.scalars(
                select(AccountResult).where(AccountResult.run_id == run.id, AccountResult.account_identifier.in_(account_ids))
            )
        }
    nodes = [{
        "id": name, "score": risk_by_account[name].score if name in risk_by_account else None,
        "band": risk_by_account[name].category if name in risk_by_account else None,
    } for name in account_ids]
    return {"nodes": nodes, "edges": edges, "truncated": len(selected) > 400, "paths": list(paths.values())}


@router.get("/analytics/{dataset_id}")
def analytics(
    dataset_id: str, filters: Annotated[DateRange, Query()],
    user: User = Depends(current_user), session: Session = Depends(database),
):
    dataset = owned_dataset(dataset_id, user.id, session)
    run = require_completed(latest(session, dataset_id, "completed"))
    results = session.execute(transaction_rows(dataset_id, run.id, filters).order_by(Transaction.timestamp)).all()
    span = (date.fromisoformat(results[-1][0].timestamp[:10]) - date.fromisoformat(results[0][0].timestamp[:10])).days if results else 0
    bucket_width = 10 if span <= 125 else 7 if span <= 5 * 365 else 4
    buckets = defaultdict(lambda: {"flagged": 0, "volume": Counter()})
    by_type, by_risk, by_method = Counter(), Counter(dict.fromkeys(BANDS, 0)), Counter(dict.fromkeys(METHODS, 0))
    currency_totals, account_risk, pattern_counts = Counter(), {}, Counter()
    graph = nx.DiGraph()
    demo_countries = DEMO_COUNTRIES if dataset.demo_key == DEMO_KEY else {}
    country_counts, country_flags, country_names = Counter(), Counter(), {}
    country_coverage = 0
    config = DetectionConfig.model_validate(run.config)
    specific_policy = run.summary.get("account_risk_policy") == ACCOUNT_RISK_POLICY
    for row, outcome in results:
        label = row.timestamp[:bucket_width]
        currency = row.currency or "Unspecified"
        bucket = buckets[label]
        bucket["volume"][currency] += row.amount_units
        bucket["flagged"] += int(outcome.flagged)
        currency_totals[currency] += row.amount_units
        by_type[row.transaction_type or "Unspecified"] += 1
        by_risk[outcome.risk_band] += 1
        by_method.update(key for key, flagged in outcome.method_flags.items() if flagged)
        pattern_counts.update(item["code"] for item in outcome.evidence if item["method"] != "ml")
        graph.add_edge(row.sender_account, row.receiver_account)
        countries = {
            country.casefold(): country
            for country in (
                row.sender_country or demo_countries.get(row.sender_account),
                row.receiver_country or demo_countries.get(row.receiver_account),
            )
            if country
        }
        country_coverage += bool(countries)
        for key, name in countries.items():
            country_names.setdefault(key, name.upper() if len(name) in (2, 3) and name.isascii() else name)
            country_counts[key] += 1
            country_flags[key] += int(outcome.flagged)
        signals = [Evidence(**item) for item in outcome.evidence] if specific_policy and outcome.risk_score >= config.high_threshold else []
        for account in {row.sender_account, row.receiver_account}:
            score = account_risk_score(account, outcome.risk_score, signals, config) if specific_policy else outcome.risk_score
            account_risk[account] = max(score, account_risk.get(account, 0))
    medium = run.config["medium_threshold"]
    high = run.config["high_threshold"]
    bands = Counter(dict.fromkeys(BANDS, 0))
    for score in account_risk.values():
        bands["high" if score >= high else "medium" if score >= medium else "low"] += 1
    top = sorted(account_risk.items(), key=lambda item: (-item[1], item[0]))[:8]
    return {
        "count": len(results), "risk": dict(by_risk), "methods": dict(by_method),
        "accounts": dict(bands), "patterns": dict(pattern_counts),
        "country_coverage": country_coverage,
        "countries": [
            {"country": country_names[key], "transfers": country_counts[key], "flagged": country_flags[key]}
            for key in sorted(country_counts, key=lambda key: (-country_flags[key], -country_counts[key], key))[:10]
        ],
        "types": dict(by_type.most_common(12)),
        "volumes": {currency: decimal_text(units) for currency, units in sorted(currency_totals.items())},
        "timeline": [{
            "period": label, "flagged": values["flagged"],
            "volumes": {currency: decimal_text(units) for currency, units in values["volume"].items()},
        } for label, values in sorted(buckets.items())],
        "top_accounts": [{"account": account, "score": score} for account, score in top],
        "network": {
            "accounts": graph.number_of_nodes(), "transfers": len(results),
            "connected_groups": nx.number_weakly_connected_components(graph),
            "cyclic_groups": sum(len(group) > 1 for group in nx.strongly_connected_components(graph)),
        },
        "evaluation": run.summary["evaluation"],
    }
