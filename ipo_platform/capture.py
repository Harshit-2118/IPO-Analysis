"""Capture an official allotment PDF now; never manufacture historical observation times."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen


def capture(warehouse, url, directory):
    parsed = urlparse(url)
    archives={'nsearchives.nseindia.com','nsearchives.nseindia.in'}
    if parsed.scheme != "https" or parsed.hostname not in archives or not parsed.path.lower().endswith(".pdf"):
        raise ValueError("An official NSE archive PDF URL is required")
    with urlopen(url, timeout=30) as response:
        if urlparse(response.geturl()).hostname not in archives:
            raise ValueError("Source redirected outside the exchange archive")
        content = response.read(30_000_001)
        modified = response.headers.get("Last-Modified")
    observed = datetime.now(timezone.utc)
    if len(content) > 30_000_000 or not content.startswith(b"%PDF-"):
        raise ValueError("Source is not a supported PDF snapshot")
    digest = hashlib.sha256(content).hexdigest()
    directory = Path(directory);directory.mkdir(parents=True, exist_ok=True)
    path = directory / (digest + ".pdf")
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("Existing source cache has changed")
    if not path.exists():path.write_bytes(content)
    payload = {"source_url": url, "source_sha256": digest, "observed_at": observed.isoformat(),
               "archive_last_modified": modified, "evidence": "contemporaneous_capture", "bytes": len(content)}
    warehouse.db.execute("BEGIN IMMEDIATE")
    try:
        event = warehouse._append("source_capture", payload, observed)
        warehouse.db.execute("COMMIT")
    except Exception:
        warehouse.db.execute("ROLLBACK");raise
    return {**payload, "event_id": event, "cached_path": str(path)}
