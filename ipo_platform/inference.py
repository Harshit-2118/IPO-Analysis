"""Portable, data-only Huber artifact; shared by CLI and browser research scenarios."""
import json
import math
from pathlib import Path
from .contracts import FEATURES, fingerprint


def load_model(path):
    artifact = json.loads(Path(path).read_text(encoding="utf-8"))
    content = {key: value for key, value in artifact.items() if key != "artifact_hash"}
    if fingerprint(content) != artifact["artifact_hash"] or artifact["features"] != list(FEATURES):
        raise ValueError("Model artifact integrity/schema failure")
    if len(artifact["coefficients"]) != len(FEATURES) + len(artifact["missing_indicators"]):
        raise ValueError("Invalid preprocessing dimensions")
    if artifact.get('calibration'):
        fitted = {key:value for key,value in content.items() if key != 'calibration'}
        if fingerprint(fitted) != artifact['calibration']['model_fit_hash']:
            raise ValueError('Calibration does not belong to this fitted model')
    return artifact


def predict(model, features, context, *, official=False, level=.9, asof=None):
    if official and model["status"] != "approved":
        raise ValueError("Research artifact cannot produce official forecasts")
    if set(features) != set(FEATURES):
        raise ValueError("Exact feature schema required")
    raw = [features[name] for name in FEATURES]
    if not isinstance(context, (int, float)) or isinstance(context, bool) or not math.isfinite(context):
        raise ValueError("Invalid context")
    for i, value in enumerate(raw):
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or (i < 2 and value <= 0)):
            raise ValueError("Invalid feature value")
    if model.get('requires_complete_features') and any(value is None for value in raw):
        raise ValueError('Verified calibrated model requires complete reviewed inputs')
    if asof is not None:
        from .contracts import instant
        for field in ['trained_until','calibrated_until']:
            if model.get(field) and instant(model[field])>=instant(asof):
                raise ValueError('Model fitting or calibration was unavailable at this prediction point')
    values = [model["imputation_medians"][i] if value is None else value for i, value in enumerate(raw)]
    values += [float(raw[i] is None) for i in model["missing_indicators"]]
    weight = 1.0 if model.get('model_type')=='ridge' else .5
    contributions = [weight * coefficient * (math.log1p(value) - mean) / scale
                     for value, mean, scale, coefficient in zip(values, model["means"], model["scales"], model["coefficients"])]
    estimate = (0 if model.get('model_type')=='ridge' else context) + weight * model["intercept"] + sum(contributions)
    bands=[];selected=None
    if model.get('calibration'):
        from .uncertainty import intervals
        bands=intervals(estimate,model['calibration']['levels'])
        selected=next((item for item in bands if item['level']==level),None)
        if selected is None:raise ValueError('Requested nominal interval level is not calibrated')
    outside=[name for name,value in features.items() if value is not None and name in model.get('feature_ranges',{})
             and not model['feature_ranges'][name]['min']<=value<=model['feature_ranges'][name]['max']]
    return {"prediction_pp": estimate, "baseline_pp": model["historical_median"],
            "context_pp": context, "contributions_pp": contributions,
            "interval": selected,"intervals": bands,"outside_source_range":outside,
            "interval_status": "Chronologically split-calibrated; temporal-shift coverage is not guaranteed" if bands else "Insufficient independently calibrated evidence",
            "model_version": model["version"], "mode": "research"}
