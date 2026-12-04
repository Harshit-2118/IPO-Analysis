"""Versioned gross-bid feature contract. No legacy semantics are inferred."""
from datetime import datetime, timezone
import hashlib
import json
import math
import re
from urllib.parse import urlparse

CONTRACT = "nse-gross-pre-rejection-anchor-inclusive-v1"
FEATURES = ("Issue_Price", "Issue_Amount_Cr", "QIB_Subscription", "NII_Subscription",
            "RII_Subscription", "Total_Subscription")


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def instant(value):
    result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamps require an explicit timezone")
    return result.astimezone(timezone.utc)


def validate_snapshot(snapshot, *, now=None, prospective=False):
    if snapshot.get("contract") != CONTRACT:
        raise ValueError("Unsupported feature definition")
    if not re.fullmatch(r"INE[A-Z0-9]{9}", snapshot.get("isin", "")):
        raise ValueError("Invalid ISIN")
    opening, listing = instant(snapshot["opening_at"]), instant(snapshot["listing_at"])
    asof = instant(snapshot["asof"])
    if not opening < asof < listing:
        raise ValueError("Prediction time must be after opening and before listing")
    if set(snapshot["features"]) != set(FEATURES):
        raise ValueError("Exact feature schema required")
    for name, feature in snapshot["features"].items():
        value = feature["value"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("Features must be finite nonnegative numbers")
        if name in FEATURES[:2] and value <= 0:
            raise ValueError("Issue terms must be positive")
        if feature.get("unit") != ("INR" if name == "Issue_Price" else "INR_crore" if name == "Issue_Amount_Cr" else "multiple"):
            raise ValueError("Incorrect feature unit")
        if not re.fullmatch(r"[a-f0-9]{64}", feature.get("source_sha256", "")):
            raise ValueError("Source fingerprint required")
        source=urlparse(feature.get('source_url',''))
        if source.scheme!='https' or source.hostname not in {'nsearchives.nseindia.com','nsearchives.nseindia.in'}:
            raise ValueError("Reviewed official source required")
        if isinstance(feature.get('source_page'),bool) or not isinstance(feature.get("source_page"), int) or feature["source_page"] < 1:
            raise ValueError("Source page required")
        if feature.get("review_status") != "reviewed":
            raise ValueError("Unreviewed feature")
        evidence = feature.get("timing_evidence")
        if evidence not in {"archive_metadata", "contemporaneous_capture"}:
            raise ValueError("Publication evidence is unknown")
        published, observed = instant(feature["published_at"]), instant(feature["observed_at"])
        if published > observed:
            raise ValueError("Publication cannot follow observation")
        if published > asof:
            raise ValueError("Feature published after prediction point")
        if prospective and (evidence != "contemporaneous_capture" or observed > asof):
            raise ValueError("Prospective inputs require contemporaneous observation")
    if prospective:
        clock = now or datetime.now(timezone.utc)
        if not asof <= clock < listing or (clock - asof).total_seconds() > 300:
            raise ValueError("Late or backdated prospective forecast")
    return fingerprint(snapshot)
