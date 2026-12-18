"""Compare saved synthetic cohorts at an equal review budget using earlier training rows."""

import json
from dataclasses import replace

from sklearn.ensemble import RandomForestClassifier

from benchmark_ibm import ROOT, ROW_LIMIT, parse
from tune_ibm_threshold import compare, next_time_boundary

from app.analysis.contracts import DetectionConfig
from app.analysis.engine import feature_and_evidence
from app.analysis.review_priority import validate_priority


def main():
    cache = ROOT / "data" / "research"
    quarter, _ = parse((cache / "IBM-HI-Small-quarter.csv").read_bytes())
    cutoff = next_time_boundary(quarter, 0.70)
    training = quarter[:cutoff]
    config = DetectionConfig()
    for cohort in ("quarter", "half", "three-quarter"):
        if cohort == "quarter":
            holdout = quarter[cutoff:]
        else:
            later, _ = parse((cache / f"IBM-HI-Small-{cohort}.csv").read_bytes())
            holdout = [
                replace(row, id=row.id + ROW_LIMIT * 2, source_row=row.source_row + ROW_LIMIT * 2)
                for row in later if row.when > training[-1].when
            ]
        batch = training + holdout
        features, findings, _ = feature_and_evidence(batch, config)
        labels, hybrid, _ = compare(batch, features, findings, cutoff, cutoff, len(batch), config)
        model = RandomForestClassifier(
            n_estimators=100, min_samples_leaf=2, class_weight="balanced", random_state=config.seed, n_jobs=1,
        ).fit(features[:cutoff], [row.label for row in training])
        scores = model.predict_proba(features[cutoff:])[:, 1]
        result, _ = validate_priority(list(enumerate(labels)), hybrid, scores)
        print(json.dumps({"cohort": cohort, "scored_rows": len(holdout), **result}), flush=True)


if __name__ == "__main__":
    main()
