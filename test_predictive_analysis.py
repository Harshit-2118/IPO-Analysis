"""Regression checks for chronological isolation and train-only preprocessing."""
import unittest

import numpy as np
import pandas as pd
from predictive_analysis import FEATURES, TARGET, evaluate, temporal_split


class TemporalValidationTests(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({"Company": [f"IPO {i}" for i in range(42)],
                                  "Opening Date": pd.to_datetime(["2021-01-01"] * 40 + ["2022-12-23"] * 2),
                                  "Listing Date": pd.to_datetime(["2021-01-10"] * 39 + ["2022-12-24"] + ["2023-01-05"] * 2),
                                  TARGET: np.arange(42, dtype=float)})
        for column in FEATURES:
            self.data[column] = np.arange(42, dtype=float) + 1

    def test_outcomes_after_test_opening_are_embargoed(self):
        train, test, cutoff = temporal_split(self.data, 2023, 2023)
        self.assertEqual(len(train), 39)
        self.assertEqual(len(test), 2)
        self.assertLess(train["Listing Date"].max(), cutoff)

    def test_holdout_targets_cannot_change_predictions(self):
        train, test, cutoff = temporal_split(self.data, 2023, 2023)
        _, before = evaluate(train, test, cutoff, "test")
        changed = test.copy()
        changed[TARGET] = [-1000, 1000]
        _, after = evaluate(train, changed, cutoff, "test")
        prediction_columns = before.columns.difference(["Company", "Opening Date", "Listing Date", TARGET, "period"])
        np.testing.assert_allclose(before[prediction_columns], after[prediction_columns])


if __name__ == "__main__":
    unittest.main()
