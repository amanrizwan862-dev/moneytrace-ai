from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from app.agents.provider import SIGNAL_ACTIONS, REVIEW_TEXT, gemini_review, provider_state
from app.database.models import AccountResult, Transaction, TransactionResult


MAX_EVIDENCE = 16
MAX_RELATED = 40


class TargetUnavailable(ValueError):
    pass


def transaction_view(transaction, assessment):
    return {
        "record_id": transaction.id, "reference": transaction.transaction_id or f"Row {transaction.source_row}",
        "source_row": transaction.source_row, "timestamp": transaction.timestamp,
        "sender": transaction.sender_account, "receiver": transaction.receiver_account,
        "amount": transaction.amount, "currency": transaction.currency, "risk_score": assessment.risk_score,
    }


def case_findings(session: Session, dataset_id: str, run_id: str, kind: str, target: str):
    transfers = (
        select(Transaction, TransactionResult).join(TransactionResult, TransactionResult.transaction_id == Transaction.id)
        .where(Transaction.dataset_id == dataset_id, TransactionResult.run_id == run_id)
    )
    if kind == "transaction":
        if not target.isascii() or not target.isdecimal() or len(target) > 18:
            raise TargetUnavailable
        hit = session.execute(transfers.where(Transaction.id == int(target))).one_or_none()
        if hit is None:
            raise TargetUnavailable
        row, score = hit
        title = f"Transaction {row.transaction_id or f'row {row.source_row}'}"
        focus = {"kind": kind, "risk_score": score.risk_score, "risk_band": score.risk_band, "transaction_count": 1}
        qualifying = [hit]
        neighbors = sorted({row.sender_account, row.receiver_account})
    else:
        account = session.scalar(select(AccountResult).where(
            AccountResult.run_id == run_id, AccountResult.account_identifier == target,
        ))
        if account is None:
            raise TargetUnavailable
        title = f"Account {account.account_identifier}"
        focus = {
            "kind": kind, "risk_score": account.score, "risk_band": account.category,
            "transaction_count": account.transaction_count, "flagged_count": account.flagged_count,
        }
        direct = or_(Transaction.sender_account == target, Transaction.receiver_account == target)
        qualifying = session.execute(
            transfers.where(direct).order_by(TransactionResult.risk_score.desc(), Transaction.id).limit(MAX_EVIDENCE)
        ).all()
        other = case((Transaction.sender_account == target, Transaction.receiver_account), else_=Transaction.sender_account)
        neighbors = list(session.scalars(
            select(other).where(Transaction.dataset_id == dataset_id, direct)
            .where(other != target).distinct().order_by(other).limit(MAX_RELATED)
        ))

    evidence = []
    included = set()
    for _, outcome in qualifying:
        for item in outcome.evidence:
            key = item["code"], tuple(item["transaction_ids"])
            if key in included:
                continue
            included.add(key)
            evidence.append({**item, "id": f"E{len(evidence) + 1:02}"})
            if len(evidence) >= MAX_EVIDENCE:
                break
        if len(evidence) >= MAX_EVIDENCE:
            break

    ids = list(dict.fromkeys([
        *(row.id for row, _ in qualifying),
        *(record for item in evidence for record in item["transaction_ids"]),
    ]))[:MAX_RELATED]
    related = {row.id: transaction_view(row, score) for row, score in session.execute(transfers.where(Transaction.id.in_(ids)))}
    connected = list(dict.fromkeys([*neighbors, *(account for item in evidence for account in item["accounts"])]))
    if kind == "account":
        connected = [account for account in connected if account != target]
    return title, {
        "focus": focus, "connected_accounts": connected[:MAX_RELATED],
        "transactions": [related[item] for item in ids if item in related], "evidence": evidence,
    }


def build_report(findings, use_gemini, settings):
    focus = findings["focus"]
    evidence = findings["evidence"]
    total = len(evidence)
    summary = f"The selected {focus['kind']} has a risk score of {focus['risk_score']}/100 ({focus['risk_band']}). "
    if total:
        summary += f"This case contains {total} supporting {'finding' if total == 1 else 'findings'} from the saved run."
    else:
        summary += "The saved run recorded no detection findings for the displayed target."
    interpretations = [
        {"evidence_id": item["id"], "text": REVIEW_TEXT[SIGNAL_ACTIONS[item["code"]][0]]}
        for item in evidence[:3] if item["code"] in SIGNAL_ACTIONS
    ]
    source = "local_template"
    if use_gemini and provider_state(settings)["available"]:
        generated = gemini_review(settings, evidence)
        if generated:
            source = "gemini"
            interpretations = generated
    return {"summary": summary, "interpretations": interpretations, "source": source}


def answer_question(findings, question: str):
    focus = findings["focus"]
    evidence = findings["evidence"]
    prompt = question.casefold()
    paths = [item for item in evidence if item["code"] in {"circular_flow", "rapid_movement"}]
    if any(word in prompt for word in ("path", "funds", "movement", "cycle", "circular", "flow")):
        text = " ".join(
            f"{item['id']} links {' → '.join(item['accounts'])}. {item['explanation']}" for item in paths[:3]
        ) or "The case has no recorded rapid-movement or circular-flow evidence."
        sources = [item["id"] for item in paths[:3]]
    elif any(word in prompt for word in ("connect", "counterpart", "related accounts", "linked accounts")):
        connected = findings["connected_accounts"]
        text = f"The case shows these connected accounts: {', '.join(connected)}." if connected else "The case has no connected accounts in the saved records."
        sources = [item["id"] for item in evidence[:3]]
    elif any(word in prompt for word in ("score", "risk", "flag", "why", "evidence", "patterns", "reason")):
        text = f"The stored risk assessment is {focus['risk_score']}/100 ({focus['risk_band']}). "
        text += " ".join(f"{item['id']}: {item['explanation']}" for item in evidence[:4]) or "No supporting detection findings were recorded for this case."
        sources = [item["id"] for item in evidence[:4]]
    else:
        text = "Ask about this case's risk score, findings, connected accounts, or movement of funds."
        sources = []
    return {"text": text, "evidence_ids": sources, "source": "case_evidence"}
