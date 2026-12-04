"""Transactional append-only event ledger; local integrity is not public timestamp proof."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3

from .contracts import fingerprint, validate_snapshot, instant


class Ledger:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS events (
          sequence INTEGER PRIMARY KEY, event_id TEXT UNIQUE NOT NULL,
          kind TEXT NOT NULL, recorded_at TEXT NOT NULL, payload TEXT NOT NULL,
          previous_hash TEXT NOT NULL, event_hash TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS forecasts (
          snapshot_hash TEXT NOT NULL, model_version TEXT NOT NULL, event_id TEXT UNIQUE NOT NULL,
          PRIMARY KEY(snapshot_hash, model_version));
        CREATE TABLE IF NOT EXISTS outcomes (forecast_id TEXT PRIMARY KEY, event_id TEXT UNIQUE NOT NULL);
        CREATE TRIGGER IF NOT EXISTS no_event_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER IF NOT EXISTS no_event_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER IF NOT EXISTS no_forecast_delete BEFORE DELETE ON forecasts BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER IF NOT EXISTS no_forecast_update BEFORE UPDATE ON forecasts BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER IF NOT EXISTS no_outcome_delete BEFORE DELETE ON outcomes BEGIN SELECT RAISE(ABORT,'append only'); END;
        CREATE TRIGGER IF NOT EXISTS no_outcome_update BEFORE UPDATE ON outcomes BEGIN SELECT RAISE(ABORT,'append only'); END;
        ''')

    def close(self):
        self.db.close()

    def _append(self, kind, payload, now):
        previous = self.db.execute("SELECT event_hash FROM events ORDER BY sequence DESC LIMIT 1").fetchone()
        previous = previous[0] if previous else "0" * 64
        record = {"kind": kind, "recorded_at": now.isoformat(), "payload": payload, "previous_hash": previous}
        event_hash = fingerprint(record)
        self.db.execute("INSERT INTO events(event_id,kind,recorded_at,payload,previous_hash,event_hash) VALUES(?,?,?,?,?,?)",
                        (event_hash, kind, record["recorded_at"], json.dumps(payload, sort_keys=True), previous, event_hash))
        return event_hash

    def forecast(self, snapshot, prediction, model, *, experimental=False):
        now = datetime.now(timezone.utc)
        snapshot_hash = validate_snapshot(snapshot, now=now, prospective=True)
        import math
        if isinstance(prediction, bool) or not isinstance(prediction, (int, float)) or not math.isfinite(prediction):
            raise ValueError("Invalid prediction")
        if not model.get("version") or instant(model["trained_until"]) >= instant(snapshot["asof"]):
            raise ValueError("Model training history is not available at prediction time")
        if model.get('calibrated_until') and instant(model['calibrated_until'])>=instant(snapshot['asof']):
            raise ValueError('Calibration outcomes are not available at prediction time')
        if model.get("contract") != snapshot["contract"] or model.get("status") != "approved":
            if not experimental:
                raise ValueError("Model not approved for this contract; experimental opt-in required")
        payload = {"snapshot": snapshot, "snapshot_hash": snapshot_hash, "prediction_pp": prediction,
                   "model": model, "mode": "experimental" if experimental else "official"}
        if model.get('calibration'):
            from .uncertainty import intervals
            payload['intervals']=intervals(prediction,model['calibration']['levels'])
        self.db.execute("BEGIN IMMEDIATE")
        try:
            events = self.export()
            if not any(e["kind"] == "reviewed_snapshot" and e["payload"]["snapshot_hash"] == snapshot_hash for e in events):
                raise ValueError("Snapshot must be reviewed in the warehouse before recording")
            for feature in snapshot["features"].values():
                if not any(e["kind"] == "source_capture" and all(e["payload"].get(key) == feature[key]
                           for key in ["source_url", "source_sha256", "observed_at"]) for e in events):
                    raise ValueError("Feature must reference an actual source-capture event")
            existing = self.db.execute("SELECT event_id FROM forecasts WHERE snapshot_hash=? AND model_version=?",
                                       (snapshot_hash, model["version"])).fetchone()
            if existing:
                previous = json.loads(self.db.execute("SELECT payload FROM events WHERE event_id=?", (existing[0],)).fetchone()[0])
                if previous != payload:
                    raise ValueError("Conflicting forecast for the same input and model")
                self.db.execute("COMMIT")
                return existing[0]
            event_id = self._append("forecast", payload, now)
            self.db.execute("INSERT INTO forecasts VALUES(?,?,?)", (snapshot_hash, model["version"], event_id))
            self.db.execute("COMMIT")
            return event_id
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def outcome(self, forecast_id, close_price, source):
        import math
        if isinstance(close_price, bool) or not isinstance(close_price, (int, float)) or not math.isfinite(close_price) or close_price <= 0:
            raise ValueError("Invalid closing price")
        record = self.db.execute("SELECT payload FROM events WHERE event_id=? AND kind='forecast'", (forecast_id,)).fetchone()
        if not record:
            raise ValueError("Unknown forecast")
        snapshot = json.loads(record[0])["snapshot"]
        now = datetime.now(timezone.utc)
        from datetime import timedelta
        if now < instant(snapshot["listing_at"]) + timedelta(hours=16):
            raise ValueError("Listing-day close is not available yet")
        if source.get("isin") != snapshot["isin"] or source.get("trade_date") != instant(snapshot["listing_at"]).astimezone(__import__('zoneinfo').ZoneInfo('Asia/Kolkata')).date().isoformat():
            raise ValueError("Outcome identity/date mismatch")
        import re
        from urllib.parse import urlparse
        parsed=urlparse(source.get('url',''))
        if parsed.scheme!='https' or parsed.hostname not in {'nsearchives.nseindia.com','nsearchives.nseindia.in'} or not re.fullmatch(r"[a-f0-9]{64}", source.get("sha256", "")):
            raise ValueError("Official outcome evidence required")
        issue = snapshot["features"]["Issue_Price"]["value"]
        payload = {"forecast_id": forecast_id, "listing_close": close_price,
                   "actual_gain_pp": (close_price / issue - 1) * 100, "source": source}
        self.db.execute("BEGIN IMMEDIATE")
        try:
            event_id = self._append("outcome", payload, now)
            self.db.execute("INSERT INTO outcomes VALUES(?,?)", (forecast_id, event_id))
            self.db.execute("COMMIT")
            return event_id
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def export(self):
        result, previous = [], "0" * 64
        for row in self.db.execute("SELECT * FROM events ORDER BY sequence"):
            record = {"kind": row["kind"], "recorded_at": row["recorded_at"],
                      "payload": json.loads(row["payload"]), "previous_hash": row["previous_hash"]}
            if record["previous_hash"] != previous or fingerprint(record) != row["event_hash"]:
                raise ValueError("Ledger integrity failure")
            result.append({**record, "event_id": row["event_id"]})
            previous = row["event_hash"]
        return result
