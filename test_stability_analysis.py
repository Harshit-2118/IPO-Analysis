"""Check information cutoffs for context, model selection and validation."""
import unittest

import pandas as pd

from predictive_analysis import TARGET, available_validation_predictions
from stability_analysis import CANDIDATES, add_market_context, select_model


class StabilityTests(unittest.TestCase):
    def test_context_excludes_same_day_and_future_outcomes(self):
        data = pd.DataFrame({"Company": ["A", "B", "C"],
                             "Opening Date": pd.to_datetime(["2019-12-01", "2020-01-01", "2020-01-02"]),
                             "Listing Date": pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]),
                             TARGET: [10., 1000., -500.]})
        result = add_market_context(data)
        self.assertEqual(result.iloc[1].history_count, 0)
        self.assertEqual(result.iloc[2].recent_gain_median, 10.)
        self.assertLess(result.iloc[2].last_context_listing, result.iloc[2]["Opening Date"])
        data.loc[2, TARGET] = 999999
        pd.testing.assert_series_equal(result.recent_gain_median, add_market_context(data).recent_gain_median)

    def test_selection_ignores_late_previous_year_labels(self):
        frame = pd.DataFrame({"year": [2016, 2017, 2018, 2018],
                              "Listing Date": pd.to_datetime(["2016-06-01", "2017-06-01", "2018-06-01", "2018-12-30"]),
                              TARGET: [1., 1., 1., 1.]})
        for name in CANDIDATES:
            frame[name] = .5
        frame["historical_median"] = 0.
        frame["annual_booster"] = 1.
        cutoff = pd.Timestamp("2018-12-20")
        before, _ = select_model([frame], 2019, cutoff)
        frame.loc[3, TARGET] = 999999
        after, _ = select_model([frame], 2019, cutoff)
        self.assertEqual(before, "annual_booster")
        self.assertEqual(before, after)

    def test_original_benchmark_validation_respects_cutoff(self):
        frame = pd.DataFrame({"Listing Date": pd.to_datetime(["2022-12-22", "2022-12-23", "2022-12-30"])})
        result = available_validation_predictions(frame, pd.Timestamp("2022-12-23"))
        self.assertEqual(len(result), 1)


if __name__ == "__main__":
    unittest.main()
