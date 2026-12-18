"""Risk fusion shared by analysis and readers of saved results."""

from math import prod


ACCOUNT_RISK_POLICY = "specific_evidence_for_high"


def fused_score(signals, config):
    weights = {"ml": config.ml_weight, "graph": config.graph_weight, "rules": config.rule_weight}
    families = {}
    for signal in signals:
        weighted = signal.strength * weights[signal.method]
        families[signal.family] = max(weighted, families.get(signal.family, 0))
    score = round(100 * (1 - prod(1 - value for value in families.values())))
    return score, {key: round(value, 4) for key, value in families.items()}


def account_risk_score(account, score, signals, config):
    if score < config.high_threshold:
        return score
    specific = [signal for signal in signals if signal.code != "high_connectivity" and account in signal.accounts]
    if fused_score(specific, config)[0] >= config.high_threshold:
        return score
    return config.high_threshold - 1
