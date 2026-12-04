"""Build, serve, inspect research estimates and maintain a local prospective ledger."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from .inference import load_model, predict
from .ledger import Ledger

ROOT = Path(__file__).resolve().parents[1]


def handler(web, model_path):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web), **kwargs)

        def reply(self, status, payload):
            encoded = json.dumps(payload, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self):
            parsed = urlparse(self.path)
            if not parsed.path.startswith("/api/"):
                return super().do_GET()
            try:
                model = load_model(model_path)
                if parsed.path == "/api/health":
                    return self.reply(200, {"status": "ok", "version": "2.3.0", "model_version": model["version"], "model_status": model["status"]})
                data = json.loads((web / "data/platform.json").read_text(encoding="utf-8"))
                if parsed.path == "/api/ipos":
                    query = parse_qs(parsed.query)
                    reviewed = data['verified'] + data.get('verified_extension', [])
                    rows = reviewed if query.get("cohort") == ["verified"] else data["legacy"] if query.get("cohort") == ["legacy"] else reviewed + data["legacy"]
                    search = query.get("query", [""])[0].casefold()
                    rows = [r for r in rows if search in (r["company"] + r["id"] + r["symbol"]).casefold()]
                    return self.reply(200, {"count": len(rows), "records": rows})
                return self.reply(404, {"error": "Unknown endpoint"})
            except (ValueError, OSError, KeyError) as error:
                return self.reply(503, {"error": str(error)})

        def do_POST(self):
            if self.path != "/api/predict":
                return self.reply(404, {"error": "Unknown endpoint"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 16384:
                    return self.reply(413, {"error": "JSON body must be 1–16384 bytes"})
                body = json.loads(self.rfile.read(length))
                result = predict(load_model(model_path), body["features"], body.get("context",0), official=body.get("official", False),level=body.get('level',.9),asof=body.get('asof'))
                self.reply(200, result)
            except (ValueError, KeyError, TypeError) as error:
                self.reply(422, {"error": str(error)})
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',type=Path,default=ROOT/'platform_data/verified_model.json',help='Calibrated verified model by default; choose an older research artifact explicitly')
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Serve the app plus read-only research API on loopback")
    serve.add_argument("--port", type=int, default=8765)
    infer = commands.add_parser("predict", help="Research inference from a feature JSON file")
    infer.add_argument("--features", type=Path, required=True)
    infer.add_argument("--context", type=float, default=0, help='Used by the older Huber artifact only')
    forecast = commands.add_parser("forecast", help="Record a contemporaneous, explicitly experimental forecast")
    forecast.add_argument("--snapshot", type=Path, required=True)
    forecast.add_argument("--context", type=float, required=True, help="Strictly lagged recent-outcome median, in percentage points")
    forecast.add_argument("--experimental", action="store_true")
    forecast.add_argument("--db", type=Path, default=ROOT / "work/atlas.sqlite")
    export = commands.add_parser("ledger-export", help="Verify hash chain and export ledger events")
    export.add_argument("--db", type=Path, default=ROOT / "work/atlas.sqlite")
    outcome = commands.add_parser("outcome", help="Attach independently reviewed listing-day close")
    outcome.add_argument("--db", type=Path, default=ROOT / "work/atlas.sqlite")
    outcome.add_argument("--forecast-id", required=True)
    outcome.add_argument("--close", type=float, required=True)
    outcome.add_argument("--source", type=Path, required=True)
    review = commands.add_parser("review-snapshot", help="Append a reviewed snapshot or explicit revision")
    review.add_argument("--input", type=Path, required=True)
    review.add_argument("--note", required=True)
    review.add_argument("--supersedes")
    review.add_argument("--db", type=Path, default=ROOT / "work/atlas.sqlite")
    candidate = commands.add_parser("candidate", help="Record eligibility or missing-forecast decisions")
    candidate.add_argument("--isin", required=True)
    candidate.add_argument("--company", required=True)
    candidate.add_argument("--listing-date", required=True)
    candidate.add_argument("--decision", choices=["pending", "eligible", "excluded", "no_forecast"], required=True)
    candidate.add_argument("--reason", required=True)
    candidate.add_argument("--db", type=Path, default=ROOT / "work/atlas.sqlite")
    monitor = commands.add_parser("monitor", help="Report ledger integrity, candidate coverage and resolved error")
    monitor.add_argument("--db", type=Path, default=ROOT / "work/atlas.sqlite")
    capture = commands.add_parser("capture-source", help="Download an official PDF and record the current observation timestamp")
    capture.add_argument("--url", required=True)
    capture.add_argument("--directory", type=Path, default=ROOT / "work/source-cache")
    capture.add_argument("--db", type=Path, default=ROOT / "work/atlas.sqlite")
    args = parser.parse_args()
    model_path = args.model
    if args.command == "serve":
        load_model(model_path)
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler(ROOT / "web", model_path))
        print(f"IPO Atlas: http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    elif args.command == "predict":
        print(json.dumps(predict(load_model(model_path), json.loads(args.features.read_text()), args.context), indent=2))
    else:
        from .warehouse import Warehouse
        ledger = Warehouse(args.db)
        try:
            if args.command == "ledger-export":
                print(json.dumps(ledger.export(), indent=2))
            elif args.command == "forecast":
                snapshot = json.loads(args.snapshot.read_text())
                model = load_model(model_path)
                inputs = {name: record["value"] for name, record in snapshot["features"].items()}
                result = predict(model, inputs, args.context, official=not args.experimental,asof=snapshot['asof'])
                print(ledger.forecast(snapshot, result["prediction_pp"], {**model, "context_pp": args.context}, experimental=args.experimental))
            elif args.command == "outcome":
                print(ledger.outcome(args.forecast_id, args.close, json.loads(args.source.read_text())))
            elif args.command == "review-snapshot":
                print(ledger.review(json.loads(args.input.read_text()), args.note, args.supersedes))
            elif args.command == "candidate":
                print(ledger.candidate(args.isin, args.company, args.listing_date, args.decision, args.reason))
            elif args.command == "monitor":
                print(json.dumps(ledger.monitor(), indent=2))
            elif args.command == "capture-source":
                from .capture import capture
                print(json.dumps(capture(ledger, args.url, args.directory), indent=2))
        finally:
            ledger.close()


if __name__ == "__main__":
    main()
