from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.records import STAGES
from app.analysis.behavior import BehaviorHistory
from app.analysis.contracts import DetectionConfig, Evidence, Transfer
from app.analysis.engine import EvaluationPlan, anomaly_signals, assemble_results, fit_isolation, prepare_evaluation
from app.analysis.graph import FlowGraph, RecentReceipts
from app.database.models import Dataset, Transaction


@dataclass(frozen=True, slots=True)
class Preparation:
    transfers: list[Transfer]
    quality: dict


@dataclass(frozen=True, slots=True)
class AnomalyFindings:
    evaluation: EvaluationPlan | str
    scores: list[float | None]
    evidence: list[Evidence | None]


@dataclass(frozen=True, slots=True)
class GraphFindings:
    evidence: list[list[Evidence]]
    statistics: dict


@dataclass(frozen=True, slots=True)
class PatternFindings:
    evidence: list[list[Evidence]]


@dataclass(frozen=True, slots=True)
class RiskFindings:
    summary: dict
    transactions: list[dict]
    accounts: list[dict]


class DataProcessingAgent:
    def run(self, session: Session, dataset_id: str) -> Preparation:
        quality = session.scalar(select(Dataset.processing_summary).where(Dataset.id == dataset_id)) or {}
        records = [
            Transfer(
                id=row.id, source_row=row.source_row, reference=row.transaction_id,
                when=datetime.fromisoformat(row.timestamp), sender=row.sender_account,
                receiver=row.receiver_account, amount_units=row.amount_units, amount=row.amount,
                currency=row.currency, label=row.label,
            )
            for row in session.scalars(select(Transaction).where(Transaction.dataset_id == dataset_id))
        ]
        if not records:
            raise ValueError("An imported dataset with records is required.")
        records.sort(key=lambda row: (row.when, row.source_row))
        return Preparation(records, quality)


class AnomalyDetectionAgent:
    def run(self, data: Preparation, config: DetectionConfig) -> AnomalyFindings:
        history = BehaviorHistory(config)
        counterparties = defaultdict(set)
        features = []
        for transfer in data.transfers:
            sender, receiver = counterparties[transfer.sender], counterparties[transfer.receiver]
            profile, _ = history.update(transfer, len(sender), len(receiver), detect_patterns=False)
            features.append(profile)
            if transfer.sender != transfer.receiver:
                sender.add(transfer.receiver)
                receiver.add(transfer.sender)
        matrix = np.asarray(features, dtype=float)
        scores, findings = anomaly_signals(fit_isolation(matrix, config), matrix, matrix, data.transfers)
        return AnomalyFindings(prepare_evaluation(data.transfers, matrix, config), scores, findings)


class GraphAnalysisAgent:
    def run(self, data: Preparation, config: DetectionConfig) -> GraphFindings:
        graph = FlowGraph(config)
        findings = [graph.update(transfer, detect_rapid=False) for transfer in data.transfers]
        return GraphFindings(findings, graph.summary())


class PatternDetectionAgent:
    def run(self, data: Preparation, config: DetectionConfig) -> PatternFindings:
        history = BehaviorHistory(config)
        receipts = RecentReceipts(config)
        findings = []
        for transfer in data.transfers:
            _, detected = history.update(transfer, 0, 0)
            if rapid := receipts.rapid_evidence(transfer):
                detected.append(rapid)
            receipts.record(transfer)
            findings.append(detected)
        return PatternFindings(findings)


class RiskAssessmentAgent:
    def run(
        self, data: Preparation, anomaly: AnomalyFindings, graph: GraphFindings,
        patterns: PatternFindings, config: DetectionConfig,
    ) -> RiskFindings:
        findings = [
            [*rules, *network]
            for rules, network in zip(patterns.evidence, graph.evidence, strict=True)
        ]
        summary, transactions, accounts = assemble_results(
            data.transfers, config, findings, graph.statistics, anomaly.scores, anomaly.evidence, anomaly.evaluation,
        )
        return RiskFindings(summary, transactions, accounts)


class InvestigationAgent:
    def run(self, risk: RiskFindings) -> dict:
        summary = risk.summary
        flagged = summary["method_counts"]["hybrid"]
        observed = summary["total_transactions"]
        leaders = sorted(summary["pattern_counts"].items(), key=lambda entry: (-entry[1], entry[0]))[:3]
        pattern_text = ", ".join(f"{code.replace('_', ' ')} ({count})" for code, count in leaders)
        sentences = [
            f"Reviewed {observed} transactions across {summary['graph']['account_count']} accounts.",
            f"The hybrid engine prioritized {flagged} transactions for human review.",
        ]
        if pattern_text:
            sentences.append(f"The most frequent findings were {pattern_text}.")
        if not summary["isolation_forest"]["available"]:
            sentences.append("The dataset was too small for the Isolation Forest stage to fit a model.")
        return {"source": "evidence_template", "text": " ".join(sentences)}


def evidence_counts(findings: list[list[Evidence]]) -> dict:
    counts = Counter(evidence.code for row in findings for evidence in row)
    return {"findings": dict(sorted(counts.items()))}
