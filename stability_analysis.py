"""Retrospective walk-forward model selection with strictly lagged market context."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone

from predictive_analysis import FEATURES, ROOT, TARGET, load_data, metrics, models, temporal_split

CANDIDATES = ["historical_median", "annual_booster", "recent_median",
              "centered_huber", "centered_booster", "conservative_huber"]


def add_market_context(data, window=30):
    """Use only outcomes listed strictly before each IPO's opening date."""
    ordered = data.sort_values(["Listing Date", "Company"]).copy()
    dates = ordered["Listing Date"].to_numpy(dtype="datetime64[ns]")
    gains = ordered[TARGET].to_numpy()
    medians, counts, latest = [], [], []
    for opening in ordered["Opening Date"]:
        stop = int(np.searchsorted(dates, np.datetime64(opening), side="left"))
        history = gains[max(0, stop - window):stop]
        medians.append(float(np.median(history)) if len(history) else 0.0)
        counts.append(len(history))
        latest.append(pd.Timestamp(dates[stop - 1]) if stop else pd.NaT)
    ordered["recent_gain_median"] = medians
    ordered["history_count"] = counts
    ordered["last_context_listing"] = latest
    return ordered


def predict_candidates(train, test):
    historical = float(train[TARGET].median())
    context = test["recent_gain_median"].to_numpy()
    result = {"historical_median": np.full(len(test), historical), "recent_median": context}
    booster = clone(models()["subscription_boost_absolute"][1])
    booster.fit(train[FEATURES], train[TARGET])
    result["annual_booster"] = booster.predict(test[FEATURES])
    centered_target = train[TARGET] - train["recent_gain_median"]
    for name, original in [("centered_huber", "subscription_huber"),
                           ("centered_booster", "subscription_boost_absolute")]:
        estimator = clone(models()[original][1])
        estimator.fit(train[FEATURES], centered_target)
        result[name] = context + estimator.predict(test[FEATURES])
    result["conservative_huber"] = .5 * result["centered_huber"] + .5 * context
    return result


def select_model(predictions, year, cutoff, objective="macro"):
    """Rank only predictions whose outcomes were available before the decision cutoff."""
    past = pd.concat(predictions, ignore_index=True)
    past = past.loc[(past.year < year) & (past["Listing Date"] < cutoff)]
    if past.year.nunique() < 3:
        raise ValueError("At least three years of available validation predictions are required")
    scores = []
    for past_year, group in past.groupby("year"):
        baseline = float((group[TARGET] - group["historical_median"]).abs().mean())
        if baseline <= 0:
            raise ValueError("Relative MAE requires a positive baseline error")
        for name in CANDIDATES:
            error = float((group[TARGET] - group[name]).abs().mean())
            scores.append({"year": past_year, "model": name, "relative_mae": error / baseline})
    ranking = pd.DataFrame(scores).groupby("model").agg(macro_relative_mae=("relative_mae", "mean"),
                                        worst_relative_mae=("relative_mae", "max")).reset_index()
    if objective not in {"macro", "worst"}:
        raise ValueError("Selection objective must be macro or worst")
    columns = ["macro_relative_mae", "worst_relative_mae", "model"]
    if objective == "worst":
        columns = ["worst_relative_mae", "macro_relative_mae", "model"]
    ranking = ranking.sort_values(columns)
    ranking["selection_last_listing"] = past["Listing Date"].max().date().isoformat()
    ranking["selection_n"] = len(past)
    return ranking.iloc[0]["model"], ranking


def run(data, output):
    contextual = add_market_context(data)
    scores, predictions, selections, rankings, past_predictions = [], [], [], [], []
    for year in range(2016, 2026):
        train, test, cutoff = temporal_split(contextual, year, year)
        selected = None
        minimax = None
        if year >= 2019:
            selected, ranking = select_model(past_predictions, year, cutoff)
            minimax, _ = select_model(past_predictions, year, cutoff, objective="worst")
            ranking["prediction_year"] = year
            rankings.append(ranking)
            selections.append({"year": year, "selected_model": selected,
                               "minimax_model": minimax,
                               "selection_last_listing": ranking.iloc[0]["selection_last_listing"],
                               "selection_n": int(ranking.iloc[0]["selection_n"]),
                               "selection_last_year": year - 1,
                               "train_last_listing": train["Listing Date"].max().date().isoformat(),
                               "test_first_opening": cutoff.date().isoformat(), "train_n": len(train)})
        candidate_predictions = predict_candidates(train, test)
        validation = test[["Listing Date", TARGET]].copy()
        validation["year"] = year
        for name in CANDIDATES:
            validation[name] = candidate_predictions[name]
        past_predictions.append(validation)
        reference_error = metrics(test[TARGET], candidate_predictions["historical_median"])["mae_pp"]
        if reference_error <= 0:
            raise ValueError("Relative MAE requires a positive baseline error")
        for name in CANDIDATES:
            values = metrics(test[TARGET], candidate_predictions[name])
            scores.append({"year": year, "model": name, **values,
                           "relative_mae": values["mae_pp"] / reference_error})
        if selected is not None:
            frame = test[["Company", "Opening Date", "Listing Date", TARGET, "recent_gain_median",
                          "history_count", "last_context_listing"]].copy()
            frame["year"] = year
            frame["selected_model"] = selected
            for name in CANDIDATES:
                frame[name] = candidate_predictions[name]
            frame["walk_forward_selection"] = candidate_predictions[selected]
            frame["walk_forward_minimax"] = candidate_predictions[minimax]
            predictions.append(frame)
    prediction_frame = pd.concat(predictions, ignore_index=True)
    outer = pd.DataFrame(scores)
    outer = outer.loc[outer.year >= 2019].copy()
    for year, group in prediction_frame.groupby("year"):
        baseline = metrics(group[TARGET], group["historical_median"])["mae_pp"]
        for policy in ["walk_forward_selection", "walk_forward_minimax"]:
            values = metrics(group[TARGET], group[policy])
            outer = pd.concat([outer, pd.DataFrame([{"year": year, "model": policy,
                                                   **values, "relative_mae": values["mae_pp"] / baseline}])], ignore_index=True)
    summary = []
    for name in CANDIDATES + ["walk_forward_selection", "walk_forward_minimax"]:
        year_scores = outer.loc[outer.model == name]
        summary.append({"model": name, **metrics(prediction_frame[TARGET], prediction_frame[name]),
                        "macro_relative_mae": year_scores.relative_mae.mean(),
                        "worst_relative_mae": year_scores.relative_mae.max(),
                        "worst_year_mae_pp": year_scores.mae_pp.max()})
    output.mkdir(parents=True, exist_ok=True)
    prediction_frame.to_csv(output / "predictions.csv", index=False)
    pd.DataFrame(scores).to_csv(output / "all_candidate_years.csv", index=False)
    outer.to_csv(output / "evaluation_years.csv", index=False)
    pd.DataFrame(selections).to_csv(output / "selections.csv", index=False)
    pd.concat(rankings).to_csv(output / "selection_rankings.csv", index=False)
    summary = pd.DataFrame(summary)
    summary.to_csv(output / "summary.csv", index=False)
    table = outer.pivot(index="year", columns="model", values="relative_mae")
    fig, ax = plt.subplots(figsize=(9, 4.6))
    for name, label in [("annual_booster", "annual booster (both selection policies)"),
                        ("conservative_huber", "conservative Huber blend")]:
        ax.plot(table.index, table[name], marker="o", label=label)
    ax.axhline(1, color="#777777", linestyle="--", label="historical median baseline")
    ax.set(xlabel="Evaluation year", ylabel="MAE / historical-median MAE",
           title="Retrospective stability comparison | lower is better")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(output / "yearly_stability.svg", bbox_inches="tight")
    fig.savefig(output / "yearly_stability.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "OUTPUT" / "IPO_MASTER_DATABASE.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "OUTPUT" / "stability")
    args = parser.parse_args()
    data, excluded = load_data(args.input)
    if data["Listing Date"].dt.year.max() != 2025:
        raise ValueError("This fixed research design requires data through 2025")
    summary = run(data, args.output)
    manifest = {"input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
                "context_window": 30, "candidates": CANDIDATES,
                "selection": "macro yearly relative MAE using earlier-year outcomes available at cutoff",
                "second_selection_policy": "worst earlier-year relative MAE, then macro relative MAE",
                "context_availability": "outcomes listed strictly before each IPO opening",
                "blend_weight": 0.5,
                "evaluation": "2019-2025 retrospective prequential evaluation",
                "excluded_invalid_rows": excluded}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
