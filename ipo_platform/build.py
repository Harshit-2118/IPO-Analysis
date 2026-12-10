"""Build the app from checked repository evidence. No network calls or invented records."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import clone

from predictive_analysis import load_data, FEATURES, TARGET, models
from stability_analysis import add_market_context
from verify_2026_sources import audit
from .contracts import CONTRACT, fingerprint, validate_snapshot
from .inference import predict,load_model

ROOT = Path(__file__).resolve().parents[1]


def records(frame):
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def build(output, ledger_path=None):
    plan, features, timing = audit()
    legacy = pd.read_csv(ROOT / "OUTPUT/IPO_MASTER_DATABASE.csv")
    data, _ = load_data(ROOT / "OUTPUT/IPO_MASTER_DATABASE.csv")
    from evaluate_2026 import training_fingerprint
    if training_fingerprint(data) != plan["training_sha256_canonical"]:
        raise ValueError("Legacy training snapshot differs from the frozen research design")
    contextual = add_market_context(data)
    columns, estimator = models()["subscription_huber"]
    estimator = clone(estimator).fit(contextual[columns], contextual[TARGET] - contextual.recent_gain_median)
    imputer, _, scaler, huber = estimator.steps[0][1], estimator.steps[1][1], estimator.steps[2][1], estimator.steps[3][1]
    model = {"version": "legacy-centered-huber-research-v1", "status": "research_only", "features": FEATURES,
             "contract": "legacy-semantics-unverified", "evaluation_contract": CONTRACT,
             "trained_until": data["Listing Date"].max().date().isoformat() + "T23:59:59+05:30",
             "training_n": len(data), "training_fingerprint": plan["training_sha256_canonical"],
             "historical_median": float(data[TARGET].median()), "imputation_medians": imputer.statistics_.tolist(),
             "missing_indicators": imputer.indicator_.features_.tolist(), "means": scaler.mean_.tolist(),
             "scales": scaler.scale_.tolist(), "coefficients": huber.coef_.tolist(), "intercept": float(huber.intercept_),
             "warning": "Legacy training definitions remain unresolved. Scenario estimates are experimental; no calibrated interval is available."}
    model["artifact_hash"] = fingerprint(model)
    metadata = {x["symbol"]: x for x in json.loads((ROOT / "data/evaluation_2026/publication_metadata.json").read_text())}
    outcomes = pd.read_csv(ROOT / "data/evaluation_2026/outcomes.csv")
    predictions = pd.read_csv(ROOT / "docs/evaluation_2026/predictions.csv")
    predictions = predictions.loc[predictions.scenario.eq("primary_anchor_inclusive")].set_index("symbol")
    counts = pd.read_csv(ROOT / "data/evaluation_2026/subscription_counts.csv")
    snapshots, verified, parity = [], [], []
    for row in features.to_dict("records"):
        evidence = {"source_url": row["source_url"], "source_sha256": row["source_sha256"],
                    "source_page": int(row["source_page"]), "published_at": row["source_last_modified_utc"],
                    "observed_at": metadata[row["symbol"]]["checked_utc"], "timing_evidence": "archive_metadata", "review_status": "reviewed"}
        snapshot = {"schema_version": 1, "contract": CONTRACT, "isin": row["ISIN"], "symbol": row["symbol"],
                    "opening_at": row["Opening Date"] + "T00:00:00+05:30", "listing_at": row["Listing Date"] + "T00:00:00+05:30",
                    "asof": row["prediction_asof_utc"], "features": {name: {**evidence,
                    "source_page": 1 if name in FEATURES[:2] else int(row["source_page"]), "value": row[name],
                    "unit": "INR" if name == "Issue_Price" else "INR_crore" if name == "Issue_Amount_Cr" else "multiple"} for name in FEATURES}}
        snapshot["revision"] = 1
        snapshot_hash = validate_snapshot(snapshot)
        snapshots.append({"snapshot_hash": snapshot_hash, "snapshot": snapshot})
        prediction = predictions.loc[row["symbol"]]
        point = predict(model, {name: row[name] for name in FEATURES}, float(prediction.recent_gain_median))
        if not np.isclose(point["prediction_pp"], prediction.conservative_huber, atol=1e-6):
            raise ValueError("Portable model does not reproduce recorded prediction")
        parity.append({"features": {name: row[name] for name in FEATURES}, "context": float(prediction.recent_gain_median), "expected": point["prediction_pp"]})
        price = outcomes.loc[outcomes.symbol.eq(row["symbol"])].iloc[0]
        verified.append({"id": row["ISIN"], "symbol": row["symbol"], "company": row["Company"], "year": 2026,
                         "listing_date": row["Listing Date"], "opening_date": row["Opening Date"], "cohort": "verified",
                         "features": {name: row[name] for name in FEATURES}, "actual": float(prediction[TARGET]),
                         "predictions": {name: float(prediction[name]) for name in ["historical_median", "annual_booster", "conservative_huber"]},
                         "context": float(prediction.recent_gain_median), "listing_open": float(price.listing_open),
                         "listing_close": float(price.listing_close), "price_source": price.source_url,
                         "snapshot_hash": snapshot_hash, "snapshot": snapshot,
                         "counts": records(counts.loc[counts.symbol.eq(row["symbol"])]), "timing": records(timing.loc[timing.symbol.eq(row["symbol"])])[0]})
    legacy_records = []
    for row in legacy.to_dict("records"):
        identity = str(row["Company"]) + str(row["Opening Date"]) + str(row["Listing Date"])
        legacy_records.append({"id": "legacy-" + fingerprint(identity)[:16], "company": row["Company"],
                               "symbol": "", "year": int(row["Data_Year"]), "listing_date": str(row["Listing Date"])[:10],
                               "opening_date": str(row["Opening Date"])[:10], "cohort": "legacy",
                               "features": {name: None if pd.isna(row[name]) else float(row[name]) for name in FEATURES},
                               "actual": None if pd.isna(row[TARGET]) else float(row[TARGET]),
                               "listing_open": None if pd.isna(row["Listing_Open"]) else float(row["Listing_Open"]),
                               "listing_close": None if pd.isna(row["Listing_Close"]) else float(row["Listing_Close"]), "source_file": row["Source_File"]})
    contract = {"version": 1, "id": CONTRACT, "prediction_point": "After required final issue and subscription publication; before listing trading",
                "feature_definitions": {"QIB_Subscription": "gross applied QIB plus anchor shares / original QIB plus anchor reserved shares",
                  "NII_Subscription": "sum gross NII applied shares / sum original NII reserved shares",
                  "RII_Subscription": "gross retail applied shares / original retail reserved shares",
                  "Total_Subscription": "gross applied shares across included categories / original reserved shares across those categories"},
                "legacy_policy": "Separate research track; never silently combine gross and accepted bids",
                "timing_policy": "Retrospective archive metadata is not contemporaneous capture"}
    exclusions = records(pd.read_csv(ROOT / "data/evaluation_2026/exclusions.csv"))
    benchmarks = {"verified_2026": records(pd.read_csv(ROOT / "docs/evaluation_2026/metrics.csv")),
                  "legacy_2019_2025": records(pd.read_csv(ROOT / "docs/stability/summary.csv")),
                  "yearly": records(pd.read_csv(ROOT / "docs/stability/evaluation_years.csv")),
                  "monthly": records(pd.read_csv(ROOT / "docs/evaluation_2026/monthly_metrics.csv"))}
    from .verified_benchmark import evaluate
    verified_benchmark = evaluate()
    benchmarks["verified_only"] = verified_benchmark
    write(ROOT / "docs/v2/verified_benchmark.json", verified_benchmark)
    from .calibrated_model import run as calibrated_run
    from .verified_data import load_extension, FOLDER
    calibrated_model=load_model(ROOT/'platform_data/verified_model.json')
    protocol=json.loads((ROOT/'docs/prospective/PROTOCOL.json').read_text(encoding='utf-8'))
    if calibrated_model['artifact_hash']!=protocol['frozen_model_hash']:
        raise ValueError('Build artifact differs from the registered study model')
    calibrated_model,uncertainty,calibration_rows=calibrated_run(frozen=calibrated_model)
    extension,extension_manifest=load_extension()
    from .verified_data import load_training
    historical_expansion,historical_manifest=load_training()
    from .challenger import run as challenger_run
    challenger_model,challenger_report=challenger_run()
    write(ROOT/'platform_data/challenger.json',challenger_model)
    write(ROOT/'docs/challenger/report.json',challenger_report)
    extension_counts=pd.read_csv(FOLDER/'subscription_counts.csv')
    from .coverage import load_coverage,evaluate_coverage,legacy_provenance,FOLDER as COVERAGE_FOLDER
    coverage_data,coverage_manifest,coverage_census=load_coverage()
    coverage_report=evaluate_coverage()
    coverage_predictions={r['id']:r for r in coverage_report['predictions']}
    extension=pd.concat([extension.assign(research_extension=False),coverage_data.assign(research_extension=False),
                         historical_expansion.assign(research_extension=True)],ignore_index=True)
    extension_counts=pd.concat([extension_counts,pd.read_csv(COVERAGE_FOLDER/'subscription_counts.csv'),
                                pd.read_csv(ROOT/'data/verified_training/subscription_counts.csv')],ignore_index=True)
    provenance_rows=legacy_provenance()
    write(ROOT/'docs/coverage/report.json',coverage_report)
    pd.DataFrame(provenance_rows).to_csv(ROOT/'docs/coverage/legacy_provenance.csv',index=False,lineterminator='\n')
    uncertainty_by_id={row['id']:row for row in uncertainty['predictions']}
    for row in verified:
        row['calibrated_prediction']=uncertainty_by_id[row['id']]
        row['partition']='evaluation'
    extension_rows=[]
    for row in extension.to_dict('records'):
        partition='training' if row['Listing Date'].year==2024 else 'calibration' if row['Listing Date'].year==2025 else 'coverage_audit'
        if row['research_extension']:
            partition='challenger_training' if row['Listing Date'].year in [2023,2024] else 'challenger_calibration'
        source={"source_url":row['source_url'],"source_sha256":row['source_sha256'],
                "published_at":row['source_last_modified_utc'],"observed_at":row['observed_at'],
                "timing_evidence":"archive_metadata","review_status":"reviewed"}
        snapshot={"schema_version":1,"contract":CONTRACT,"isin":row['ISIN'],"symbol":row['symbol'],"revision":1,
                  "opening_at":row['Opening Date'].date().isoformat()+'T00:00:00+05:30',
                  "listing_at":row['Listing Date'].date().isoformat()+'T00:00:00+05:30',"asof":row['prediction_asof_utc'],
                  "features":{name:{**source,"value":row[name],"source_page":int(row['pricing_source_page']) if name=='Issue_Price' else int(row['amount_source_page']) if name=='Issue_Amount_Cr' else int(row['source_page']),
                  "unit":"INR" if name=='Issue_Price' else "INR_crore" if name=='Issue_Amount_Cr' else "multiple"} for name in FEATURES}}
        snapshot_hash=validate_snapshot(snapshot)
        snapshots.append({'snapshot_hash':snapshot_hash,'snapshot':snapshot})
        modified=pd.Timestamp(row['source_last_modified_utc']);asof=pd.Timestamp(row['prediction_asof_utc'])
        midnight=row['Listing Date'].tz_localize('Asia/Kolkata')
        extension_rows.append({'id':row['ISIN'],'symbol':row['symbol'],'company':row['Company'],'year':row['Listing Date'].year,
                               'listing_date':row['Listing Date'].date().isoformat(),'opening_date':row['Opening Date'].date().isoformat(),
                               'cohort':'verified','partition':partition,'features':{name:row[name] for name in FEATURES},
                               'actual':float(row[TARGET]),'predictions':{},'context':None,'calibrated_prediction':coverage_predictions.get(row['ISIN']),
                               'listing_open':float(row['listing_open']),'listing_close':float(row['listing_close']),
                               'price_source':row['source_url_price'],'snapshot_hash':snapshot_hash,'snapshot':snapshot,
                               'counts':records(extension_counts.loc[extension_counts.symbol.eq(row['symbol'])]),
                               'timing':{'source_modified_utc':modified.isoformat(),'prediction_asof_utc':asof.isoformat(),
                               'listing_midnight_utc':midnight.tz_convert('UTC').isoformat(),
                               'hours_before_listing_midnight':(midnight-asof).total_seconds()/3600}})
    calibrated_parity=[]
    from .definition_review import load_review
    definition_inventory,definition_flags,definition_manifest=load_review()
    flags_by_id={r['isin']:r for r in definition_flags}
    recovery_receipts={r['symbol']:r for r in json.loads((COVERAGE_FOLDER/'source_reviews.json').read_text(encoding='utf-8'))['accepted']}
    for row in verified+extension_rows:
        row['definition_caveat']=flags_by_id.get(row['id'])
        row['source_review']=recovery_receipts.get(row['symbol'])
    for row in coverage_census:
        row['definition_caveat']=flags_by_id.get(row.get('isin'))
    for row in verified:
        output_point=predict(calibrated_model,row['features'],0)
        if abs(output_point['prediction_pp']-row['calibrated_prediction']['prediction_pp'])>1e-8:
            raise ValueError('Portable calibrated model prediction mismatch')
        calibrated_parity.append({'features':row['features'],'context':0,'expected':output_point['prediction_pp'],
                                  'intervals':output_point['intervals']})
    # The registered artifact is immutable; fresh fitting only checks numerical agreement.
    write(ROOT/'platform_data/verified_parity_cases.json',calibrated_parity)
    write(ROOT/'docs/uncertainty/report.json',uncertainty)
    write(ROOT/'docs/uncertainty/calibration_scores.json',calibration_rows)
    events = []
    if ledger_path:
        if not ledger_path.is_file():
            raise ValueError("Requested ledger does not exist")
        from .ledger import Ledger
        ledger = Ledger(ledger_path)
        try:
            events = ledger.export()
        finally:
            ledger.close()
    from .study_snapshot import load_study_snapshot
    study_status,study_capture,study_publication=load_study_snapshot()
    write(ROOT/"data/prospective/status.json",study_status)
    payload = {"schema_version": 1, "version": "2.4.0", "evidence_date": "2026-12-10", "contract": contract,
               "legacy": legacy_records, "verified": verified, "exclusions": exclusions, "model": model,
               "benchmarks": benchmarks, "ledger": events,"verified_extension":extension_rows,
               "calibrated_model":calibrated_model,"uncertainty":uncertainty,"extension_audit":extension_manifest,
               "coverage_audit":coverage_report,"coverage_register":coverage_census,
               "coverage_exclusions":records(pd.read_csv(COVERAGE_FOLDER/'exclusions.csv')),
               "coverage_manifest":coverage_manifest,"legacy_provenance":provenance_rows,
               "challenger_model":challenger_model,"challenger_report":challenger_report,"historical_expansion":historical_manifest,
               "definition_review":{"manifest":definition_manifest,"flags":definition_flags},
               "study_protocol":json.loads((ROOT/'docs/prospective/PROTOCOL.json').read_text(encoding='utf-8')),
               "study_status":study_status,"study_latest_capture":study_capture,"study_publication":study_publication,
               "study_initial_capture":json.loads((ROOT/'data/prospective/initial_capture.json').read_text(encoding='utf-8')),
               "prospective_status": "Recorded prospective events" if any(e["kind"] == "forecast" for e in events) else "No prospective forecasts published",
               "coverage": {"registered": 28, "accepted": 26, "excluded": 2, "complete_universe": False,
                            "missing_months": [6, 7, 8, 9], "selection": plan["sample_bias"]}}
    payload['coverage']['all_registered']=sum(r['security_type']=='Equity' for r in coverage_census)+extension_manifest['registered']+extension_manifest['identity_exclusions']+historical_manifest['candidate_n']
    payload['coverage']['all_accepted']=len(verified)+len(extension_rows)
    payload['coverage']['all_excluded']=coverage_report['register_counts']['excluded_source_or_reconciliation']+extension_manifest['excluded']+extension_manifest['identity_exclusions']+historical_manifest['excluded_n']
    payload['coverage']['all_unresolved']=payload['coverage']['all_registered']-payload['coverage']['all_accepted']-payload['coverage']['all_excluded']
    payload["dataset_hash"] = fingerprint({"legacy": legacy_records, "verified": verified,"verified_extension":extension_rows})
    write(output / "data/platform.json", payload)
    write(ROOT / "platform_data/model.json", model)
    write(ROOT / "platform_data/contract.json", contract)
    write(ROOT / "platform_data/snapshots.json", snapshots)
    write(ROOT / "platform_data/parity_cases.json", parity)
    print(json.dumps({"legacy": len(legacy_records), "verified": len(verified), "portable_parity_cases": len(parity), "dataset_hash": payload["dataset_hash"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "web")
    parser.add_argument("--ledger", type=Path, help="Include an existing integrity-checked local ledger export")
    args = parser.parse_args()
    build(args.output, args.ledger)
