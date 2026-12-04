"""Tests of inference portability, temporal eligibility, append-only records and HTTP parity."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from ipo_platform.contracts import CONTRACT, FEATURES, validate_snapshot
from ipo_platform.inference import load_model, predict
from ipo_platform.cli import handler, ROOT
from ipo_platform.warehouse import Warehouse


def snapshot():
    now = datetime.now(timezone.utc)
    return {"contract": CONTRACT, "isin": "INE000A01010", "revision": 1,
            "opening_at": (now-timedelta(days=4)).isoformat(), "listing_at": (now+timedelta(days=2)).isoformat(),
            "asof": (now-timedelta(seconds=1)).isoformat(), "features": {name: {"value": 100.0,
            "unit": "INR" if name == "Issue_Price" else "INR_crore" if name == "Issue_Amount_Cr" else "multiple",
            "source_url": "https://nsearchives.nseindia.com/corporate/test-fixture.pdf", "source_sha256": "a"*64,
            "source_page": 1, "published_at": (now-timedelta(hours=2)).isoformat(),
            "observed_at": (now-timedelta(hours=1)).isoformat(), "review_status": "reviewed",
            "timing_evidence": "contemporaneous_capture"} for name in FEATURES}}


class ContractTests(unittest.TestCase):
    def test_historical_metadata_cannot_become_prospective_evidence(self):
        source = json.loads((ROOT / "platform_data/snapshots.json").read_text())[0]["snapshot"]
        validate_snapshot(source)
        with self.assertRaises(ValueError):
            validate_snapshot(source, prospective=True)

    def test_late_publication_and_observation_rejected(self):
        for key in ["published_at", "observed_at"]:
            value = snapshot()
            value["features"][FEATURES[0]][key] = value["listing_at"]
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_snapshot(value, prospective=True)

    def test_future_and_backdated_predictions_rejected(self):
        for delta in [timedelta(minutes=10), -timedelta(minutes=10)]:
            value = snapshot()
            value["asof"] = (datetime.now(timezone.utc)+delta).isoformat()
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                validate_snapshot(value, prospective=True)

    def test_nan_wrong_units_and_semantics_rejected(self):
        for field, value in [("value", float("nan")), ("value", True), ("unit", "rupees")]:
            source = snapshot();source["features"][FEATURES[0]][field] = value
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                validate_snapshot(source)
        source = snapshot();source["contract"] = "accepted-bids"
        with self.assertRaises(ValueError): validate_snapshot(source)


class InferenceTests(unittest.TestCase):
    def test_all_26_saved_predictions_are_reproduced(self):
        model = load_model(ROOT / "platform_data/model.json")
        cases = json.loads((ROOT / "platform_data/parity_cases.json").read_text())
        self.assertEqual(len(cases),26)
        for case in cases:
            self.assertAlmostEqual(predict(model,case["features"],case["context"])["prediction_pp"],case["expected"],places=9)

    def test_research_model_cannot_issue_official_predictions(self):
        model = load_model(ROOT / "platform_data/model.json")
        with self.assertRaises(ValueError): predict(model,{name:100 for name in FEATURES},10,official=True)

    def test_artifact_tampering_is_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            artifact=json.loads((ROOT / "platform_data/model.json").read_text());artifact["intercept"]+=1
            file=Path(folder)/"changed.json";file.write_text(json.dumps(artifact))
            with self.assertRaises(ValueError):load_model(file)

    def test_api_and_batch_inference_agree(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),handler(ROOT/"web",ROOT/"platform_data/model.json"))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            case=json.loads((ROOT/"platform_data/parity_cases.json").read_text())[0]
            connection=HTTPConnection("127.0.0.1",server.server_address[1],timeout=5)
            connection.request("POST","/api/predict",json.dumps({"features":case["features"],"context":case["context"]}),{"Content-Type":"application/json"})
            response=connection.getresponse();self.assertEqual(response.status,200)
            self.assertAlmostEqual(json.loads(response.read())["prediction_pp"],case["expected"],places=9)
            connection.request("POST","/api/predict",json.dumps({"features":case["features"],"context":case["context"],"official":True}))
            response=connection.getresponse();self.assertEqual(response.status,422);response.read();connection.close()
        finally:server.shutdown();server.server_close();thread.join()


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.ledger=Warehouse(Path(self.directory.name)/"ledger.sqlite")
        self.model={"version":"test-only-model","status":"research_only","contract":"unknown","trained_until":"2025-01-01T00:00:00Z"}

    def record(self, source, prediction, model, experimental=False):
        # Synthetic capture events are confined to temporary test databases.
        if not any(e["kind"] == "source_capture" for e in self.ledger.export()):
            feature=source["features"][FEATURES[0]]
            self.ledger._append("source_capture", {key:feature[key] for key in ["source_url","source_sha256","observed_at"]}, datetime.fromisoformat(feature["observed_at"]))
        self.ledger.review(source,"Synthetic fixture reviewed for this isolated unit test")
        return self.ledger.forecast(source,prediction,model,experimental=experimental)

    def tearDown(self):self.ledger.close();self.directory.cleanup()

    def test_idempotent_forecast_and_conflicting_rewrite(self):
        source=snapshot();first=self.record(source,12,self.model,experimental=True)
        self.assertEqual(first,self.record(source,12,self.model,experimental=True))
        with self.assertRaises(ValueError):self.record(source,13,self.model,experimental=True)
        self.assertEqual(len(self.ledger.export()),3)

    def test_unapproved_and_future_trained_models_rejected(self):
        with self.assertRaises(ValueError):self.record(snapshot(),12,self.model)
        model={**self.model,"trained_until":"2099-01-01T00:00:00Z"}
        with self.assertRaises(ValueError):self.record(snapshot(),12,model,experimental=True)

    def test_direct_delete_and_update_rejected(self):
        self.record(snapshot(),12,self.model,experimental=True)
        for command in ["DELETE FROM events","UPDATE events SET payload='{}'"]:
            with self.subTest(command=command),self.assertRaises(sqlite3.IntegrityError):self.ledger.db.execute(command)
        self.assertEqual(len(self.ledger.export()),3)

    def test_revision_preserves_old_snapshot(self):
        source=snapshot();first_hash=validate_snapshot(source)
        self.ledger.review(source,"Source document reviewed against original counts")
        revised=deepcopy(source);revised["features"][FEATURES[0]]["value"]=101;revised["revision"]=2
        with self.assertRaises(ValueError):self.ledger.review(revised,"Corrected issue price from original notice")
        self.ledger.review(revised,"Corrected issue price from original notice",first_hash)
        self.assertEqual(len(self.ledger.export()),2)

    def test_early_outcome_rejected(self):
        event=self.record(snapshot(),12,self.model,experimental=True)
        with self.assertRaisesRegex(ValueError,"close is not available"):self.ledger.outcome(event,110,{})

    def test_outcome_attaches_without_changing_prediction(self):
        from zoneinfo import ZoneInfo
        source=snapshot();event=self.record(source,12,self.model,experimental=True)
        later=datetime.fromisoformat(source["listing_at"])+timedelta(days=1)
        evidence={"isin":source["isin"],"trade_date":datetime.fromisoformat(source["listing_at"]).astimezone(ZoneInfo("Asia/Kolkata")).date().isoformat(),
                  "url":"https://nsearchives.nseindia.com/content/cm/test-fixture.zip","sha256":"a"*64}
        with patch("ipo_platform.ledger.datetime") as clock:
            clock.now.return_value=later
            self.ledger.outcome(event,110,evidence)
            with self.assertRaises(sqlite3.IntegrityError):self.ledger.outcome(event,111,evidence)
        events=self.ledger.export();self.assertEqual(events[2]["payload"]["prediction_pp"],12)
        self.assertEqual(len(events),4);self.assertAlmostEqual(self.ledger.monitor()["mae_pp"],2)

    def test_verified_benchmark_only_uses_available_training_outcomes(self):
        result=json.loads((ROOT/"docs/v2/verified_benchmark.json").read_text())
        self.assertEqual(result["status"],"exploratory_development_only")
        self.assertEqual(len(result["predictions"])+len(result["skipped"]),26)
        for prediction in result["predictions"]:
            self.assertLess(prediction["last_training_listing"],prediction["Opening Date"])

    def test_candidate_coverage_reports_missing_forecasts(self):
        self.ledger.candidate("INE000A01010","Fixture Ltd","2030-01-01","eligible","Primary documents reviewed and complete")
        monitor=self.ledger.monitor();self.assertEqual(len(monitor["missing_forecasts"]),1)
        self.assertFalse(monitor["coverage_universe_complete"])


if __name__ == "__main__":unittest.main()
