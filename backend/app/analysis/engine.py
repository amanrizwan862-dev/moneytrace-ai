from collections import Counter, defaultdict
from dataclasses import asdict, dataclass

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import confusion_matrix

from app.analysis.behavior import BehaviorHistory, FEATURE_NAMES
from app.analysis.contracts import Evidence, evidence
from app.analysis.graph import FlowGraph
from app.analysis.review_priority import validate_priority
from app.analysis.scoring import ACCOUNT_RISK_POLICY, account_risk_score, fused_score


MIN_MODEL_ROWS = 12
METHODS = ("rules", "isolation_forest", "graph", "hybrid")


def feature_and_evidence(transfers, config):
    history = BehaviorHistory(config)
    graph = FlowGraph(config)
    features, findings = [], []
    for transfer in transfers:
        feature_row, behavior = history.update(
            transfer, graph.prior_counterparties(transfer.sender), graph.prior_counterparties(transfer.receiver)
        )
        features.append(feature_row)
        findings.append([*behavior, *graph.update(transfer)])
    return np.asarray(features, dtype=float), findings, graph


def fit_isolation(features, config):
    if len(features) < MIN_MODEL_ROWS:
        return None
    return IsolationForest(
        n_estimators=100, max_samples=min(256, len(features)), contamination=config.contamination,
        random_state=config.seed, n_jobs=1,
    ).fit(features)


def anomaly_signals(model, features, baseline, transfers):
    if model is None:
        return [None] * len(transfers), [None] * len(transfers)
    decisions = model.decision_function(features)
    scores = model.score_samples(features)
    center = np.median(baseline, axis=0)
    scale = np.maximum(np.quantile(baseline, 0.75, axis=0) - np.quantile(baseline, 0.25, axis=0), 0.25)
    findings = []
    for transfer, row, decision in zip(transfers, features, decisions):
        if decision >= 0:
            findings.append(None)
            continue
        different = np.argsort(np.abs(row - center) / scale)[-3:][::-1]
        context = ", ".join(FEATURE_NAMES[index].replace("_", " ") for index in different)
        strength = min(1.0, 0.67 - float(decision) * 2)
        findings.append(evidence(
            "isolation_forest", "ml", "anomaly", strength, (transfer,),
            f"The fitted Isolation Forest flagged this feature profile. Largest deviations from the reference median: {context}.",
        ))
    return [float(value) for value in scores], findings


def risk_band(score, config):
    if score >= config.high_threshold:
        return "high"
    if score >= config.medium_threshold:
        return "medium"
    return "low"


def method_flags(signals, anomaly, score, config):
    return {
        "rules": any(signal.method == "rules" for signal in signals),
        "isolation_forest": anomaly is not None,
        "graph": any(signal.method == "graph" for signal in signals),
        "hybrid": score >= config.medium_threshold,
    }


@dataclass(frozen=True, slots=True)
class EvaluationPlan:
    split: int
    labels: list[tuple[int, bool]]
    anomalies: list[Evidence | None]
    random_forest: list[bool] | None
    forest_scores: list[float] | None


def prepare_evaluation(transfers, features, config):
    total = len(transfers)
    split = int(total * 0.70)
    while 0 < split < total and transfers[split - 1].when == transfers[split].when:
        split += 1
    if split < MIN_MODEL_ROWS or split >= total:
        return "A chronological evaluation requires at least 12 earlier rows and a later test period."

    holdout = transfers[split:]
    train_labels = [(i, tx.label) for i, tx in enumerate(transfers[:split]) if tx.label is not None]
    test_labels = [(i, tx.label) for i, tx in enumerate(holdout) if tx.label is not None]
    test_counts = Counter(label for _, label in test_labels)
    if min(test_counts[False], test_counts[True]) < 2:
        return "The later test period needs at least two mapped labels from each class."

    model = fit_isolation(features[:split], config)
    _, anomalies = anomaly_signals(model, features[split:], features[:split], holdout)
    train_counts = Counter(label for _, label in train_labels)
    random_forest = None
    forest_scores = None
    if min(train_counts[False], train_counts[True]) >= 5:
        forest = RandomForestClassifier(
            n_estimators=100, min_samples_leaf=2, class_weight="balanced", random_state=config.seed, n_jobs=1,
        )
        forest.fit(features[[index for index, _ in train_labels]], [label for _, label in train_labels])
        forest_scores = forest.predict_proba(features[split:])[:, 1].tolist()
        random_forest = [score > 0.5 for score in forest_scores]
    return EvaluationPlan(split, test_labels, anomalies, random_forest, forest_scores)


def evaluate(transfers, findings, config, plan):
    if isinstance(plan, str):
        return {"available": False, "reason": plan}, None
    predictions = {method: [] for method in METHODS}
    hybrid_scores = []
    for signals, anomaly in zip(findings[plan.split:], plan.anomalies, strict=True):
        combined = [*signals, anomaly] if anomaly else signals
        score = fused_score(combined, config)[0]
        hybrid_scores.append(score)
        flags = method_flags(signals, anomaly, score, config)
        for method, flag in flags.items():
            predictions[method].append(flag)

    if plan.random_forest is not None:
        predictions["random_forest"] = plan.random_forest
    truth = [label for _, label in plan.labels]
    ai_review, priorities = validate_priority(plan.labels, hybrid_scores, plan.forest_scores)
    return {
        "available": True, "training_rows": plan.split, "holdout_rows": len(transfers) - plan.split,
        "labeled_holdout_rows": len(truth), "cutoff": transfers[plan.split].when.isoformat(),
        "methods": {
            key: classification_metrics(truth, [values[index] for index, _ in plan.labels])
            for key, values in predictions.items()
        },
        "models": {"random_forest": "evaluated" if plan.random_forest is not None else
                   "Requires at least five earlier labeled examples from each class."},
        "ai_review": ai_review,
    }, priorities


def classification_metrics(truth, prediction):
    tn, fp, fn, tp = (int(value) for value in confusion_matrix(truth, prediction, labels=[False, True]).ravel())
    return {
        "confusion_matrix": [[tn, fp], [fn, tp]],
        "accuracy": (tn + tp) / (tn + tp + fp + fn),
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "false_positive_rate": fp / (fp + tn), "false_negative_rate": fn / (fn + tp),
    }


def analyze(transfers, config):
    features, findings, graph = feature_and_evidence(transfers, config)
    model = fit_isolation(features, config)
    raw_scores, anomalies = anomaly_signals(model, features, features, transfers)

    evaluation = prepare_evaluation(transfers, features, config)
    return assemble_results(transfers, config, findings, graph.summary(), raw_scores, anomalies, evaluation)


def assemble_results(transfers, config, findings, graph_statistics, raw_scores, anomalies, evaluation):
    results = []
    bands = Counter({"low": 0, "medium": 0, "high": 0})
    methods = Counter(dict.fromkeys(METHODS, 0))
    patterns = Counter()
    accounts = defaultdict(lambda: {"score": 0, "transaction_count": 0, "flagged_count": 0})
    amounts = Counter()
    for transfer, base, raw, anomaly in zip(transfers, findings, raw_scores, anomalies):
        signals = [*base, anomaly] if anomaly else base
        score, components = fused_score(signals, config)
        band = risk_band(score, config)
        flags = method_flags(base, anomaly, score, config)
        methods.update(name for name, flag in flags.items() if flag)
        bands[band] += 1
        patterns.update(signal.code for signal in base)
        amounts[transfer.currency or "Unspecified"] += transfer.amount_units
        for account in {transfer.sender, transfer.receiver}:
            record = accounts[account]
            record["score"] = max(record["score"], account_risk_score(account, score, signals, config))
            record["transaction_count"] += 1
            record["flagged_count"] += flags["hybrid"]
        results.append({
            "transaction_id": transfer.id, "risk_score": score, "risk_band": band,
            "anomaly_score": raw, "flagged": flags["hybrid"], "method_flags": flags,
            "components": components, "evidence": [asdict(signal) for signal in signals],
        })
    account_results = [
        {"account_identifier": name, **record, "category": risk_band(record["score"], config)}
        for name, record in accounts.items()
    ]
    measured, priorities = evaluate(transfers, findings, config, evaluation)
    if priorities is not None:
        for row, priority in zip(results[evaluation.split:], priorities, strict=True):
            row["ai_priority"] = float(priority) * 100
    summary = {
        "total_transactions": len(transfers),
        "account_risk_policy": ACCOUNT_RISK_POLICY,
        "volumes": {currency: f"{value // 1_000_000}.{value % 1_000_000:06d}" for currency, value in sorted(amounts.items())},
        "risk_distribution": dict(bands), "method_counts": dict(methods), "pattern_counts": dict(patterns),
        "graph": graph_statistics, "high_risk_accounts": sum(row["category"] == "high" for row in account_results),
        "isolation_forest": {"available": any(score is not None for score in raw_scores), "minimum_rows": MIN_MODEL_ROWS},
        "evaluation": measured,
    }
    return summary, results, account_results
