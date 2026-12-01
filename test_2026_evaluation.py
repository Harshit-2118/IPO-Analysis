"""Guard evidence joins, publication timing, source integrity and training isolation."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

import numpy as np
import pandas as pd

from evaluate_2026 import run, validate_outcomes
from verify_2026_sources import EVIDENCE, audit, extract_price, source_bytes, validate_features


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.features = pd.read_csv(EVIDENCE / "features.csv")
        cls.counts = pd.read_csv(EVIDENCE / "subscription_counts.csv")
        cls.metadata = {r["symbol"]: r for r in json.loads((EVIDENCE / "publication_metadata.json").read_text())}

    def test_recorded_cohort_and_timing(self):
        plan, features, timing = audit()
        self.assertEqual(len(features), 26)
        self.assertEqual(plan["registered_candidates"], 28)
        self.assertTrue(timing.hours_before_listing_midnight.gt(0).all())

    def test_same_day_publication_is_rejected(self):
        f = self.features.iloc[:1].copy()
        symbol = f.iloc[0].symbol
        metadata = {symbol: dict(self.metadata[symbol])}
        listing = pd.Timestamp(f.iloc[0]["Listing Date"], tz="Asia/Kolkata")
        metadata[symbol]["last_modified"] = listing.isoformat()
        f.loc[:, "source_last_modified_utc"] = listing.tz_convert("UTC").isoformat()
        with self.assertRaisesRegex(ValueError, "publication gate"):
            validate_features(f, self.counts.loc[self.counts.symbol.eq(symbol)], metadata)

    def test_nii_uses_share_weighting(self):
        f = self.features.iloc[:1].copy()
        symbol = f.iloc[0].symbol
        c = self.counts.loc[self.counts.symbol.eq(symbol)]
        nii = c.loc[c.role.eq("nii")]
        unweighted = (nii.applied_shares / nii.reserved_shares).mean()
        self.assertFalse(np.isclose(unweighted, f.iloc[0].NII_Subscription))
        f.loc[:, "NII_Subscription"] = unweighted
        with self.assertRaisesRegex(ValueError, "Feature/count mismatch"):
            validate_features(f, c, self.metadata)

    def test_changed_cached_source_is_rejected(self):
        import hashlib
        url = "https://nsearchives.nseindia.com/corporate/test.pdf"
        with tempfile.TemporaryDirectory() as directory:
            cache = Path(directory)
            (cache / (hashlib.sha256(url.encode()).hexdigest()[:20] + ".pdf")).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash changed"):
                source_bytes(url, cache, "0" * 64)

    def test_external_host_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "official NSE"):
            source_bytes("https://example.org/source.pdf", Path("unused"))

    def test_price_join_requires_same_isin_and_date(self):
        outcomes = pd.read_csv(EVIDENCE / "outcomes.csv")
        sources = json.loads((EVIDENCE / "price_sources.json").read_text())
        outcomes.loc[0, "ISIN"] = "INE000000000"
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            validate_outcomes(self.features, outcomes, sources)

    def test_official_reference_price_must_equal_offer_price(self):
        row = self.features.iloc[0].to_dict()
        fixture = pd.DataFrame([{"ISIN": row["ISIN"], "FinInstrmTp": "STK", "SctySrs": "EQ",
                                 "TradDt": row["Listing Date"], "PrvsClsgPric": row["Issue_Price"] + 1,
                                 "TckrSymb": row["symbol"], "OpnPric": 20, "ClsPric": 21}])
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("prices.csv", fixture.to_csv(index=False))
        with self.assertRaisesRegex(ValueError, "reference price mismatch"):
            extract_price(buffer.getvalue(), row)

    def test_2026_training_labels_are_rejected_before_fitting(self):
        legacy = pd.DataFrame({"Listing Date": pd.to_datetime(["2026-01-01"])})
        with tempfile.TemporaryDirectory() as directory:
            with patch("evaluate_2026.load_data", return_value=(legacy, 0)):
                with patch("evaluate_2026.predict_candidates") as fit:
                    with self.assertRaisesRegex(ValueError, "2026 labels"):
                        run(Path("unused"), Path(directory))
                    fit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
