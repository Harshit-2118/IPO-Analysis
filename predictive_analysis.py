"""Evaluate pre-listing IPO gain estimates with chronological validation."""
from pathlib import Path
import argparse
import json
import hashlib
import sklearn

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor, ExtraTreesRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge, HuberRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
STATIC = ["Issue_Price", "Issue_Amount_Cr"]
DEMAND = ["QIB_Subscription", "NII_Subscription", "RII_Subscription", "Total_Subscription"]
TARGET = "Listing_Gain_Pct"
FEATURES = STATIC + DEMAND
MAX_LISTING_LAG_DAYS = 365


def load_data(path):
    data = pd.read_csv(path)
    required = FEATURES + [TARGET, "Company", "Opening Date", "Listing Date"]
    missing = sorted(set(required) - set(data.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    for column in FEATURES + [TARGET]:
        data[column] = pd.to_numeric(data[column], errors="coerce").replace([np.inf, -np.inf], np.nan)
    for column in ["Opening Date", "Listing Date"]:
        data[column] = pd.to_datetime(data[column], errors="coerce")
    valid = data[TARGET].notna() & data["Opening Date"].notna() & data["Listing Date"].notna()
    valid &= data["Opening Date"] <= data["Listing Date"]
    valid &= (data["Listing Date"] - data["Opening Date"]).dt.days <= MAX_LISTING_LAG_DAYS
    valid &= ~data[FEATURES].lt(0).any(axis=1)
    excluded = int((~valid).sum())
    data = data.loc[valid].drop_duplicates(subset=["Company", "Opening Date", "Listing Date"] + FEATURES + [TARGET])
    if data.duplicated(["Company", "Listing Date"]).any():
        raise ValueError("Resolve conflicting company/listing-date records before modeling.")
    return data.sort_values(["Listing Date", "Company"]).reset_index(drop=True), excluded


def temporal_split(data, first_year, last_year):
    test = data.loc[data["Listing Date"].dt.year.between(first_year, last_year)]
    if test.empty:
        raise ValueError(f"No test observations for {first_year}-{last_year}")
    # Require every training outcome to precede the earliest test IPO opening.
    cutoff = test["Opening Date"].min()
    train = data.loc[data["Listing Date"] < cutoff]
    if len(train) < 30:
        raise ValueError(f"Insufficient training history before {cutoff.date()}")
    return train, test, cutoff


def models():
    def ridge():
        return make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                             FunctionTransformer(np.log1p), StandardScaler(), Ridge(alpha=10.0))
    def forest():
        return make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                             RandomForestRegressor(n_estimators=300, min_samples_leaf=10,
                                                   max_depth=6, random_state=42, n_jobs=1))
    return {
        "historical_mean": (STATIC, make_pipeline(SimpleImputer(), DummyRegressor(strategy="mean"))),
        "historical_median": (STATIC, make_pipeline(SimpleImputer(), DummyRegressor(strategy="median"))),
        "issue_terms_ridge": (STATIC, ridge()),
        "issue_terms_forest": (STATIC, forest()),
        "subscription_ridge": (FEATURES, ridge()),
        "subscription_forest": (FEATURES, forest()),
        "subscription_huber": (FEATURES, make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True), FunctionTransformer(np.log1p),
            StandardScaler(), HuberRegressor(alpha=0.01, max_iter=2000))),
        "subscription_extra_trees": (FEATURES, make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            ExtraTreesRegressor(n_estimators=300, min_samples_leaf=5, max_depth=8,
                                random_state=42, n_jobs=1))),
        "subscription_boost_absolute": (FEATURES, HistGradientBoostingRegressor(
            loss="absolute_error", max_iter=150, learning_rate=0.05, max_leaf_nodes=7,
            min_samples_leaf=15, l2_regularization=10.0, early_stopping=False, random_state=42)),
        "subscription_boost_squared": (FEATURES, HistGradientBoostingRegressor(
            loss="squared_error", max_iter=150, learning_rate=0.05, max_leaf_nodes=7,
            min_samples_leaf=15, l2_regularization=10.0, early_stopping=False, random_state=42)),
    }


def metrics(actual, prediction):
    return {
        "n": len(actual),
        "mae_pp": mean_absolute_error(actual, prediction),
        "rmse_pp": float(np.sqrt(mean_squared_error(actual, prediction))),
        "r2": r2_score(actual, prediction),
        "direction_accuracy": float(np.mean((np.asarray(actual) > 0) == (np.asarray(prediction) > 0))),
    }


def available_validation_predictions(development, cutoff):
    """Exclude validation outcomes that were not yet known at the test cutoff."""
    return development.loc[development["Listing Date"] < cutoff].copy()


def evaluate(train, test, cutoff, period):
    rows = []
    predictions = test[["Company", "Opening Date", "Listing Date", TARGET]].copy()
    predictions["period"] = period
    for name, (columns, estimator) in models().items():
        model = clone(estimator)
        model.fit(train[columns], train[TARGET])
        predicted = model.predict(test[columns])
        predictions[name] = predicted
        rows.append({"period": period, "model": name, "train_n": len(train),
                     "train_last_listing": train["Listing Date"].max().date().isoformat(),
                     "test_first_opening": cutoff.date().isoformat(),
                     **metrics(test[TARGET], predicted)})
    return rows, predictions


def plot_results(final, predictions, selected, output):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    ordered = final.sort_values("mae_pp", ascending=False)
    colors = ["#147d92" if name == selected else "#becbd2" for name in ordered.model]
    axes[0].barh(ordered.model.str.replace("_", " "), ordered.mae_pp, color=colors)
    axes[0].set(xlabel="Mean absolute error (percentage points)", title="2023–2024 retrospective comparison · 153 IPOs")
    axes[1].scatter(predictions[TARGET], predictions[selected], color="#147d92", alpha=.6, s=24)
    limits = [min(predictions[TARGET].min(), predictions[selected].min()),
              max(predictions[TARGET].max(), predictions[selected].max())]
    axes[1].plot(limits, limits, color="#8899a3", linestyle="--", linewidth=1)
    axes[1].set(xlabel="Actual listing gain (%)", ylabel="Predicted listing gain (%)",
                title="Model selected on 2016–2022 validation")
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(output / "holdout_results.svg", bbox_inches="tight")
    fig.savefig(output / "holdout_results.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def error_diagnostics(predictions, selected, output):
    """Describe error stability without using holdout diagnostics for selection."""
    yearly = []
    for year, group in predictions.groupby(predictions["Listing Date"].dt.year):
        yearly.append({"year": int(year), "model": selected, **metrics(group[TARGET], group[selected])})
    pd.DataFrame(yearly).to_csv(output / "holdout_by_year.csv", index=False)
    rng = np.random.default_rng(42)
    comparisons = []
    model_error = np.abs(predictions[TARGET].to_numpy() - predictions[selected].to_numpy())
    for baseline in ["historical_mean", "subscription_forest"]:
        baseline_error = np.abs(predictions[TARGET].to_numpy() - predictions[baseline].to_numpy())
        difference = baseline_error - model_error
        draws = [difference[rng.integers(0, len(difference), len(difference))].mean() for _ in range(2000)]
        low, high = np.percentile(draws, [2.5, 97.5])
        comparisons.append({"selected_model": selected, "comparison": baseline,
                            "mae_reduction_pp": difference.mean(),
                            "bootstrap_95_low_pp": low, "bootstrap_95_high_pp": high})
    pd.DataFrame(comparisons).to_csv(output / "paired_error_comparisons.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "OUTPUT" / "IPO_MASTER_DATABASE.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "OUTPUT" / "predictive")
    parser.add_argument("--development-only", action="store_true",
                        help="Save validation results and selection without evaluating 2023-2024")
    args = parser.parse_args()
    data, excluded = load_data(args.input)
    if data["Listing Date"].dt.year.max() > 2025:
        raise ValueError("This fixed evaluation design covers data through 2025. Define a new evaluation for newer data.")
    rows, development = [], []
    for year in range(2016, 2023):
        train, test, cutoff = temporal_split(data, year, year)
        fold_rows, predictions = evaluate(train, test, cutoff, str(year))
        rows.extend(fold_rows)
        development.append(predictions)
    development = pd.concat(development, ignore_index=True)
    _, _, selection_cutoff = temporal_split(data, 2023, 2024)
    selection_data = available_validation_predictions(development, selection_cutoff)
    pooled = pd.DataFrame([{"model": name, **metrics(selection_data[TARGET], selection_data[name])}
                           for name in models()]).sort_values(["mae_pp", "model"])
    selected = pooled.iloc[0]["model"]
    args.output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.output / "development_folds.csv", index=False)
    pooled.to_csv(args.output / "development_pooled.csv", index=False)
    development.to_csv(args.output / "development_predictions.csv", index=False)
    selection = {"selected_model": selected, "selection": "lowest pooled 2016-2022 MAE",
                 "candidate_models": list(models()),
                 "selection_outcomes_before": selection_cutoff.date().isoformat(),
                 "selection_n": len(selection_data),
                 "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest()}
    (args.output / "selection.json").write_text(json.dumps(selection, indent=2), encoding="utf-8")
    print("Development results\n", pooled.to_string(index=False))
    print(f"\nSelected before holdout evaluation: {selected}")
    if args.development_only:
        return

    # Model selection is completed before evaluating the fixed 2023-2024 holdout.
    train, test, cutoff = temporal_split(data, 2023, 2024)
    final_rows, final_predictions = evaluate(train, test, cutoff, "2023-2024 holdout")
    final = pd.DataFrame(final_rows)
    final.to_csv(args.output / "holdout_metrics.csv", index=False)
    final_predictions.to_csv(args.output / "holdout_predictions.csv", index=False)
    additional_summary = None
    if (data["Listing Date"].dt.year == 2025).any():
        future_train, future_test, future_cutoff = temporal_split(data, 2025, 2025)
        future_rows, future_predictions = evaluate(future_train, future_test, future_cutoff, "2025 additional evaluation")
        future_metrics = pd.DataFrame(future_rows)
        future_metrics.to_csv(args.output / "additional_2025_metrics.csv", index=False)
        additional_summary = future_metrics.loc[future_metrics.model == selected].to_dict(orient="records")[0]
        future_predictions.to_csv(args.output / "additional_2025_predictions.csv", index=False)
        print("\nAdditional 2025 evaluation\n", future_metrics.to_string(index=False))
    plot_results(final, final_predictions, selected, args.output)
    error_diagnostics(final_predictions, selected, args.output)
    summary = {"selected_model": selected, "selection": "lowest pooled 2016-2022 MAE",
               "excluded_invalid_rows": excluded, "eligible_rows": len(data),
               "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
               "scikit_learn_version": sklearn.__version__,
               "additional_2025_selected": additional_summary,
               "holdout": "2023-2024, fitted once using only earlier available outcomes",
               "selected_holdout": final.loc[final.model == selected].to_dict(orient="records")[0]}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\nHoldout results\n", final.to_string(index=False))
    print(f"\nExcluded invalid rows: {excluded}. Outputs saved to {args.output}")


if __name__ == "__main__":
    main()
