"""Reviewed snapshots and candidate decisions are appended to the same audit ledger."""
from datetime import datetime, timezone
import json
import re
from .contracts import fingerprint, validate_snapshot
from .ledger import Ledger


class Warehouse(Ledger):
    def review(self, snapshot, note, supersedes=None):
        digest = validate_snapshot(snapshot)
        if not note or len(note.strip()) < 10:
            raise ValueError("A substantive review note is required")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            snapshots = [event for event in self.export() if event["kind"] == "reviewed_snapshot"]
            existing = next((event for event in snapshots if event["payload"]["snapshot_hash"] == digest), None)
            if existing:
                self.db.execute("COMMIT")
                return existing["event_id"]
            previous = [event for event in snapshots if event["payload"]["snapshot"]["isin"] == snapshot["isin"]]
            if previous:
                latest = previous[-1]["payload"]
                if supersedes != latest["snapshot_hash"] or snapshot.get("revision") != latest["snapshot"].get("revision", 1) + 1:
                    raise ValueError("Revision must explicitly supersede the latest snapshot")
            elif supersedes or snapshot.get("revision", 1) != 1:
                raise ValueError("First snapshot requires revision 1 and no predecessor")
            event_id = self._append("reviewed_snapshot", {"snapshot_hash": digest, "snapshot": snapshot,
                                    "review_note": note.strip(), "supersedes": supersedes}, datetime.now(timezone.utc))
            self.db.execute("COMMIT")
            return event_id
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def candidate(self, isin, company, listing_date, decision, reason):
        if not re.fullmatch(r"INE[A-Z0-9]{9}", isin) or decision not in {"pending", "eligible", "excluded", "no_forecast"}:
            raise ValueError("Invalid candidate identity/decision")
        from datetime import date
        date.fromisoformat(listing_date)
        if not company.strip() or len(reason.strip()) < 10:
            raise ValueError("Company and documented decision reason required")
        payload = {"isin": isin, "company": company, "listing_date": listing_date, "decision": decision, "reason": reason}
        self.db.execute("BEGIN IMMEDIATE")
        try:
            existing = [event for event in self.export() if event["kind"] == "candidate" and event["payload"]["isin"] == isin]
            if existing and existing[-1]["payload"] == payload:
                self.db.execute("COMMIT")
                return existing[-1]["event_id"]
            event_id = self._append("candidate", payload, datetime.now(timezone.utc))
            self.db.execute("COMMIT")
            return event_id
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def monitor(self):
        events = self.export()
        candidates = {}
        for event in events:
            if event["kind"] == "candidate":
                candidates[event["payload"]["isin"]] = event["payload"]
        forecasts = [e for e in events if e["kind"] == "forecast"]
        outcomes = {e["payload"]["forecast_id"]: e["payload"] for e in events if e["kind"] == "outcome"}
        errors = [abs(e["payload"]["prediction_pp"] - outcomes[e["event_id"]]["actual_gain_pp"])
                  for e in forecasts if e["event_id"] in outcomes]
        return {"event_count": len(events), "chain_integrity": "verified", "registered_candidates": len(candidates),
                "coverage_universe_complete": False, "forecast_count": len(forecasts), "outcome_count": len(outcomes),
                "mae_pp": sum(errors) / len(errors) if errors else None,
                "missing_forecasts": [c for c in candidates.values() if c["decision"] == "eligible"
                                      and c["isin"] not in {e["payload"]["snapshot"]["isin"] for e in forecasts}]}
