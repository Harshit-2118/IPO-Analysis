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
    return artifact


def predict(model, features, context, *, official=False):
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
    values = [model["imputation_medians"][i] if value is None else value for i, value in enumerate(raw)]
    values += [float(raw[i] is None) for i in model["missing_indicators"]]
    contributions = [.5 * coefficient * (math.log1p(value) - mean) / scale
                     for value, mean, scale, coefficient in zip(values, model["means"], model["scales"], model["coefficients"])]
    estimate = context + .5 * model["intercept"] + sum(contributions)
    return {"prediction_pp": estimate, "baseline_pp": model["historical_median"],
            "context_pp": context, "contributions_pp": contributions,
            "interval": None, "interval_status": "Insufficient independently calibrated evidence",
            "model_version": model["version"], "mode": "research"}
