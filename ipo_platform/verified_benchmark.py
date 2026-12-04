"""Exploratory expanding-window experiment on one consistent gross-bid contract."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from predictive_analysis import FEATURES, TARGET, metrics
from evaluate_2026 import validate_outcomes
from verify_2026_sources import audit, EVIDENCE


def evaluate():
    _, features, _ = audit()
    outcomes = pd.read_csv(EVIDENCE / "outcomes.csv")
    sources = json.loads((EVIDENCE / "price_sources.json").read_text())
    data = validate_outcomes(features, outcomes, sources).sort_values(["Listing Date", "Company"])
    rows, skipped = [], []
    for opening, test in data.groupby("Opening Date", sort=True):
        train = data.loc[data["Listing Date"] < opening]
        if len(train) < 10:
            skipped.extend({"symbol": r.symbol, "reason": "Fewer than ten available same-contract training outcomes"} for r in test.itertuples())
            continue
        estimator = make_pipeline(FunctionTransformer(np.log1p), StandardScaler(), Ridge(alpha=10))
        estimator.fit(train[FEATURES], train[TARGET])
        predicted = estimator.predict(test[FEATURES])
        for position, record in enumerate(test.to_dict("records")):
            rows.append({"symbol": record["symbol"], "Opening Date": opening.date().isoformat(),
                         "Listing Date": record["Listing Date"].date().isoformat(), "actual_gain_pp": record[TARGET],
                         "historical_median": float(train[TARGET].median()),
                         "recent_median": float(train.tail(10)[TARGET].median()), "verified_ridge": float(predicted[position]),
                         "training_n": len(train), "last_training_listing": train["Listing Date"].max().date().isoformat()})
    predictions = pd.DataFrame(rows)
    scores = [{"model": name, **metrics(predictions.actual_gain_pp, predictions[name])}
              for name in ["historical_median", "recent_median", "verified_ridge"]]
    return {"status": "exploratory_development_only", "contract": "gross-pre-rejection-anchor-inclusive",
            "min_training": 10, "eligible_records": len(data), "evaluated_records": len(rows),
            "selection": "No model promoted; 2026 was already inspected before this experiment",
            "configuration": "Ridge alpha=10, log1p features, training-only standardization; recent median window=10",
            "interval_status": "No independently held calibration cohort; no prediction interval claimed",
            "scores": scores, "predictions": rows, "skipped": skipped}


if __name__ == "__main__":
    result = evaluate()
    output = Path(__file__).resolve().parents[1] / "docs/v2/verified_benchmark.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"evaluated": result["evaluated_records"], "scores": result["scores"]}, indent=2))
