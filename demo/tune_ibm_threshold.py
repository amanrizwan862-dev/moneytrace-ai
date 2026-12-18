"""Tune one risk threshold on earlier IBM rows, then score an independent cohort."""

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import replace

from benchmark_ibm import PUBLISHER_BYTES, ROOT, ROW_LIMIT, SOURCE, download_cohort, parse

from app.analysis.contracts import DetectionConfig
from app.analysis.engine import anomaly_signals, classification_metrics, feature_and_evidence, fit_isolation, fused_score


THRESHOLDS = (30, 35, 40, 45, 50, 54, 59, 65, 70)
DEVELOPMENT_PREFIX_SHARE = 0.70
VALIDATION_SPLIT_SHARE = 0.70


def next_time_boundary(transfers, share):
    index = int(len(transfers) * share)
    while index < len(transfers) and transfers[index - 1].when == transfers[index].when:
        index += 1
    return index


def case_metrics(labels, scores, threshold):
    return classification_metrics(labels, [score >= threshold for score in scores])


def compare(transfers, features, findings, fit_until, score_from, score_to, config):
    reference = features[:fit_until]
    model = fit_isolation(reference, config)
    window = transfers[score_from:score_to]
    _, anomalies = anomaly_signals(model, features[score_from:score_to], reference, window)
    base = findings[score_from:score_to]
    return (
        [item.label for item in window],
        [fused_score([*signals, anomaly] if anomaly else signals, config)[0] for signals, anomaly in zip(base, anomalies, strict=True)],
        [any(signal.method == "graph" for signal in signals) for signals in base],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cached", action="store_true", help="Use the retained public half-file cohort.")
    args = parser.parse_args()
    source_dir = ROOT / "data" / "research"
    quarter_path = source_dir / "IBM-HI-Small-quarter.csv"
    quarter_content = quarter_path.read_bytes()
    quarter, _ = parse(quarter_content)
    development = quarter[:next_time_boundary(quarter, DEVELOPMENT_PREFIX_SHARE)]
    development_end = development[-1].when
    fit_end = next_time_boundary(development, VALIDATION_SPLIT_SHARE)
    config = DetectionConfig()
    matrix, findings, _ = feature_and_evidence(development, config)
    labels, risks, _ = compare(development, matrix, findings, fit_end, fit_end, len(development), config)
    counts = Counter(labels)
    chosen = config.medium_threshold
    validation = {}
    selection = "Default retained because the validation sample did not support threshold selection."
    if min(counts[True], counts[False]) >= 2:
        validation = {value: case_metrics(labels, risks, value) for value in THRESHOLDS}
        baseline = validation[config.medium_threshold]
        true_positives = baseline["confusion_matrix"][1][1]
        if true_positives > 0:
            eligible = [value for value in THRESHOLDS if validation[value]["confusion_matrix"][1][1] >= true_positives]
            chosen = min(eligible, key=lambda value: (validation[value]["confusion_matrix"][0][1], value))
            selection = "Selected on the earlier validation interval by retaining default true positives and minimizing false positives."

    half_path = source_dir / "IBM-HI-Small-half.csv"
    offset = PUBLISHER_BYTES // 2
    if args.cached:
        heldout_content = half_path.read_bytes()
    else:
        heldout_content = download_cohort(offset, source_dir / "IBM-HI-Small-prefix.csv")
        half_path.write_bytes(heldout_content)
    half, excluded = parse(heldout_content)
    test = [
        replace(item, id=item.id + ROW_LIMIT * 2, source_row=item.source_row + ROW_LIMIT * 2)
        for item in half if item.when > development_end
    ]
    holdout_counts = Counter(item.label for item in test)
    metrics = {}
    if min(holdout_counts[True], holdout_counts[False]) >= 2:
        work = [*development, *test]
        matrix, findings, _ = feature_and_evidence(work, config)
        labels, risks, graph = compare(work, matrix, findings, len(development), len(development), len(work), config)
        metrics = {
            "default_hybrid": case_metrics(labels, risks, config.medium_threshold),
            "validation_selected_hybrid": case_metrics(labels, risks, chosen),
            "graph_only": classification_metrics(labels, graph),
        }

    result = {
        "source": SOURCE,
        "source_license": "CDLA-Sharing-1.0",
        "development_source_sha256": hashlib.sha256(quarter_content).hexdigest(),
        "unseen_source_sha256": hashlib.sha256(heldout_content).hexdigest(),
        "unseen_source_range_start_byte": offset,
        "development_cutoff_utc_assumed": development_end.isoformat(),
        "development_rows": len(development),
        "validation_rows": len(development) - fit_end,
        "validation_positives": counts[True],
        "candidate_thresholds": THRESHOLDS,
        "selection_rule": selection,
        "default_threshold": config.medium_threshold,
        "validation_selected_threshold": chosen,
        "validation_metrics": validation,
        "unseen_source_rows": len(half),
        "unseen_parse_exclusions": dict(excluded),
        "unseen_rows_excluded_by_time": len(half) - len(test),
        "holdout_rows": len(test),
        "holdout_positives": holdout_counts[True],
        "holdout_metrics": metrics,
    }
    destination = ROOT / "docs" / "research-evaluation-ibm-tuning.json"
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "development_rows", "validation_positives", "default_threshold", "validation_selected_threshold",
        "holdout_rows", "holdout_positives", "holdout_metrics",
    )}))


if __name__ == "__main__":
    main()
