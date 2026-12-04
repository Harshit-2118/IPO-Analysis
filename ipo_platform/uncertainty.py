"""Finite-sample split-conformal arithmetic with explicit chronological boundaries.

Nominal marginal coverage requires exchangeability. Chronological IPO observations
can violate it; held-out coverage and interval width must be reported empirically.
"""
from decimal import Decimal, ROUND_CEILING
import math
from .contracts import instant


def conformal_radius(scores, level):
    if isinstance(level, bool) or not isinstance(level, (int, float)) or not math.isfinite(level) or not 0 < level < 1:
        raise ValueError("Nominal level must be strictly between zero and one")
    values = list(scores)
    if any(isinstance(s, bool) or not isinstance(s, (int, float)) or not math.isfinite(s) or s < 0 for s in values):
        raise ValueError("Calibration scores must be finite nonnegative numbers")
    if not values:
        raise ValueError("Calibration scores are empty")
    rank = int((Decimal(len(values)+1) * Decimal(str(level))).to_integral_value(rounding=ROUND_CEILING))
    if rank > len(values):
        return {"level": level, "n": len(values), "rank": rank, "radius_pp": None, "status": "unbounded_insufficient_calibration"}
    return {"level": level, "n": len(values), "rank": rank, "radius_pp": sorted(values)[rank-1], "status": "calibrated"}


def calibration_scores(rows, cutoff, fit_ids):
    cutoff = instant(cutoff)
    seen, scores = set(), []
    for row in rows:
        identity = row["id"]
        if identity in seen or identity in fit_ids:
            raise ValueError("Training/calibration overlap or duplicate calibration identity")
        if instant(row["label_available_at"]) >= cutoff:
            raise ValueError("Calibration outcome was unavailable at the prediction cutoff")
        predicted, actual = row["prediction_pp"], row["actual_pp"]
        if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in [predicted, actual]):
            raise ValueError("Invalid calibration prediction or outcome")
        scores.append(abs(actual-predicted));seen.add(identity)
    return scores


def intervals(point, calibration):
    if not isinstance(point, (int, float)) or isinstance(point, bool) or not math.isfinite(point):
        raise ValueError("Point estimate must be finite")
    result = []
    for item in calibration:
        radius = item["radius_pp"]
        result.append({**item, "lower_pp": point-radius if radius is not None else None,
                       "upper_pp": point+radius if radius is not None else None})
    return result


def interval_metrics(actual, predicted, radius, level):
    if len(actual) != len(predicted) or not len(actual):
        raise ValueError("Aligned nonempty evaluation arrays required")
    if radius is None:
        return {"n": len(actual), "nominal_coverage": level, "coverage": None,
                "mean_width_pp": None, "interval_score_pp": None, "status": "unbounded"}
    covered = 0;score = 0
    for y, point in zip(actual, predicted):
        lower, upper = point-radius, point+radius
        covered += int(lower <= y <= upper)
        score += 2*radius + 2/(1-level) * (max(lower-y,0)+max(y-upper,0))
    n=len(actual);p=covered/n;z=1.959963984540054
    center=(p+z*z/(2*n))/(1+z*z/n)
    margin=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return {"n":n,"covered":covered,"nominal_coverage":level,"coverage":p,
            "coverage_wilson_low":center-margin,"coverage_wilson_high":center+margin,
            "mean_width_pp":2*radius,"interval_score_pp":score/n,"status":"evaluated"}
