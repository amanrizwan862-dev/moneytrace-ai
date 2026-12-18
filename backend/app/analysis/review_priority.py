from math import ceil

import numpy as np
from scipy.stats import rankdata
from sklearn.metrics import average_precision_score


REVIEW_SHARE = 0.05
MIN_CLASS_LABELS = 5
MIN_LABEL_COVERAGE = 0.8


def blended_priority(hybrid_scores, forest_scores):
    """Blend relative scores. Output is a ranking, not a fraud probability."""
    return (rankdata(hybrid_scores) + rankdata(forest_scores)) / (2 * len(hybrid_scores))


def review_metrics(truth, scores, budget):
    first = np.argsort(-np.asarray(scores), kind="stable")[:budget]
    caught = int(truth[first].sum())
    return {
        "average_precision": float(average_precision_score(truth, scores)),
        "true_positives": caught,
        "false_positives": budget - caught,
        "precision": caught / budget,
        "recall": caught / int(truth.sum()),
    }


def validate_priority(labels, hybrid_scores, forest_scores):
    if forest_scores is None:
        return {"enabled": False, "reason": "AI priority requires at least five earlier labels in each class."}, None
    indices = [index for index, _ in labels]
    truth = np.asarray([label for _, label in labels], dtype=bool)
    positives = int(truth.sum())
    if min(positives, len(labels) - positives) < MIN_CLASS_LABELS:
        return {"enabled": False, "reason": "AI priority requires at least five later labels in each class."}, None

    budget = max(1, ceil(len(labels) * REVIEW_SHARE))
    priority = blended_priority(hybrid_scores, forest_scores)
    baseline = review_metrics(truth, np.asarray(hybrid_scores)[indices], budget)
    candidate = review_metrics(truth, priority[indices], budget)
    coverage = len(labels) / len(hybrid_scores)
    if coverage < MIN_LABEL_COVERAGE:
        reason = "Fewer than 80% of review-window transfers have labels."
    elif candidate["true_positives"] <= baseline["true_positives"] or candidate["average_precision"] <= baseline["average_precision"]:
        reason = "AI ranking did not improve both detections at the same review budget and average precision."
    else:
        reason = None

    return {
        "enabled": reason is None, "reason": reason, "budget": budget,
        "review_share": REVIEW_SHARE, "labeled": len(labels), "positives": positives,
        "baseline": baseline, "candidate": candidate,
    }, priority if reason is None else None
