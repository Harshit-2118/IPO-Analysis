"""Frozen 2026 transport evaluation using independently sourced primary evidence."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from predictive_analysis import FEATURES, ROOT, TARGET, load_data, metrics
from stability_analysis import add_market_context, predict_candidates
from verify_2026_sources import EVIDENCE, audit, digest, require

MODELS = ["historical_median", "annual_booster", "conservative_huber"]


def training_fingerprint(frame):
    canonical = frame[["Company", "Opening Date", "Listing Date"] + FEATURES + [TARGET]]
    return hashlib.sha256(canonical.to_csv(index=False, lineterminator="\n", float_format="%.12g").encode()).hexdigest()


def validate_outcomes(features, outcomes, sources):
    require(not outcomes.symbol.duplicated().any() and not outcomes.ISIN.duplicated().any(), "Duplicate price identity")
    require(set(outcomes.symbol) == set(features.symbol), "Every frozen feature record requires an audited outcome")
    joined = features.merge(outcomes, on=["symbol", "ISIN"], validate="one_to_one", suffixes=("", "_price"))
    require(len(joined) == len(features), "Price identity mismatch")
    require(joined.trade_date.eq(joined["Listing Date"]).all(), "Price/listing date mismatch")
    require(joined.series.isin(["EQ", "BE"]).all(), "Unsupported equity series")
    prices = joined[["listing_open", "listing_close", "issue_reference_price"]]
    require(np.isfinite(prices.to_numpy()).all() and prices.gt(0).all().all(), "Invalid official price")
    require(np.allclose(joined.issue_reference_price, joined.Issue_Price, rtol=0, atol=.01), "Issue/reference price mismatch")
    for row in joined.to_dict("records"):
        recorded = sources[row["Listing Date"]]
        require(row["source_sha256_price"] == recorded["sha256"] and row["source_url_price"] == recorded["url"],
                f"Price source manifest mismatch: {row['symbol']}")
    joined[TARGET] = (joined.listing_close / joined.Issue_Price - 1) * 100
    for field in ["Opening Date", "Listing Date"]:
        joined[field] = pd.to_datetime(joined[field])
    return joined


def paired_interval(frame, model, iterations=5000):
    """Paired bootstrap of listing-date clusters; positive values favor the model."""
    delta = (frame[TARGET] - frame.historical_median).abs() - (frame[TARGET] - frame[model]).abs()
    groups = [delta.loc[index].to_numpy() for _, index in frame.groupby("Listing Date").groups.items()]
    rng = np.random.default_rng(42)
    estimates = np.empty(iterations)
    for i in range(iterations):
        sample = rng.integers(len(groups), size=len(groups))
        estimates[i] = np.concatenate([groups[j] for j in sample]).mean()
    return np.quantile(estimates, [.025, .975])


def run(input_path, output):
    plan, features, timing = audit()
    for name, expected in plan["model_code_sha256_lf"].items():
        actual = hashlib.sha256((ROOT / name).read_text(encoding="utf-8").replace("\r\n", "\n").encode()).hexdigest()
        require(actual == expected, f"Frozen algorithm changed: {name}")
    outcomes = pd.read_csv(EVIDENCE / "outcomes.csv")
    sources = json.loads((EVIDENCE / "price_sources.json").read_text())
    outcome_manifest = json.loads((EVIDENCE / "outcome_manifest.json").read_text())
    for name, expected in outcome_manifest["sha256"].items():
        require(digest(EVIDENCE / name) == expected, f"Outcome snapshot changed: {name}")
    cohort = validate_outcomes(features, outcomes, sources)
    require(cohort["Listing Date"].dt.year.eq(2026).all(), "Only 2026 outcomes are allowed")
    require(cohort["Listing Date"].le(pd.Timestamp(plan["listing_cutoff"])).all(), "Outcome exceeds frozen cutoff")
    legacy, excluded = load_data(input_path)
    require(legacy["Listing Date"].dt.year.le(2025).all(), "2026 labels cannot enter training")
    cutoff = cohort["Opening Date"].min()
    train = legacy.loc[legacy["Listing Date"] < cutoff].copy()
    require(len(train) == plan["training_n"] and training_fingerprint(train) == plan["training_sha256_canonical"],
            "Legacy training snapshot changed")
    combined = pd.concat([train.assign(is_test=False), cohort.assign(is_test=True)], ignore_index=True)
    combined = add_market_context(combined, window=plan["context_window"])
    training = combined.loc[~combined.is_test]
    test = combined.loc[combined.is_test].reset_index(drop=True)
    require(training["Listing Date"].max() < cutoff, "Training outcome is unavailable at cutoff")
    require((test.last_context_listing < test["Opening Date"]).all(), "Context outcome is unavailable at opening")
    rows, prediction_frames = [], []
    for scenario in ["primary_anchor_inclusive", "qib_ex_anchor_sensitivity"]:
        scenario_test = test.copy()
        if scenario == "qib_ex_anchor_sensitivity":
            scenario_test["QIB_Subscription"] = scenario_test["QIB_Ex_Anchor_Sensitivity"]
        candidate = predict_candidates(training, scenario_test)
        predictions = test[["symbol", "Company", "Opening Date", "Listing Date", TARGET,
                            "recent_gain_median", "history_count", "last_context_listing"]].copy()
        predictions["scenario"] = scenario
        for name in MODELS:
            predictions[name] = candidate[name]
        for name in MODELS:
            low, high = paired_interval(predictions, name)
            rows.append({"scenario": scenario, "model": name, **metrics(test[TARGET], candidate[name]),
                         "mae_improvement_ci_low_pp": low, "mae_improvement_ci_high_pp": high})
        prediction_frames.append(predictions)
    results = pd.DataFrame(rows)
    all_predictions = pd.concat(prediction_frames, ignore_index=True)
    output.mkdir(parents=True, exist_ok=True)
    results.to_csv(output / "metrics.csv", index=False)
    all_predictions.to_csv(output / "predictions.csv", index=False)
    timing.to_csv(output / "publication_audit.csv", index=False)
    monthly = []
    primary = prediction_frames[0]
    for month, group in primary.groupby(primary["Listing Date"].dt.to_period("M")):
        for name in MODELS:
            monthly.append({"month": str(month), "model": name, "n": len(group),
                            "mae_pp": float((group[TARGET] - group[name]).abs().mean())})
    pd.DataFrame(monthly).to_csv(output / "monthly_metrics.csv", index=False)
    manifest = {"design": plan, "outcomes": outcome_manifest, "training_n": len(training),
                "training_last_listing": training["Listing Date"].max().date().isoformat(),
                "first_opening": cutoff.date().isoformat(), "legacy_excluded_dates": excluded,
                "evaluation_n": len(test), "listing_date_clusters": test["Listing Date"].nunique(),
                "feature_publication_gate": "opening < archive Last-Modified <= end-of-publication-day < listing midnight",
                "bootstrap": "5000 paired listing-date cluster resamples; seed 42; does not eliminate cohort selection bias",
                "fit_policy": "same legacy-only training set for both feature-definition scenarios; no 2026 fit or selection"}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(results.to_string(index=False))
    return results, all_predictions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "OUTPUT" / "IPO_MASTER_DATABASE.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "OUTPUT" / "evaluation_2026")
    args = parser.parse_args()
    run(args.input, args.output)


if __name__ == "__main__":
    main()
