// Data-only portable preprocessing and linear inference; parity-tested against Python.
export function predict(model, features, context) {
  if (!Number.isFinite(context)) throw new Error('Invalid context');
  if (Object.keys(features).sort().join('|') !== [...model.features].sort().join('|')) throw new Error('Exact feature schema required');
  const raw = model.features.map((key, i) => {
    const value = features[key];
    if (value !== null && (typeof value !== 'number' || !Number.isFinite(value) || value < 0 || (i < 2 && value <= 0))) throw new Error('Enter finite nonnegative inputs. Issue terms must be positive.');
    return value;
  });
  const values = raw.map((v, i) => v === null ? model.imputation_medians[i] : v);
  values.push(...model.missing_indicators.map(i => Number(raw[i] === null)));
  const contributions = values.map((v, i) => .5 * model.coefficients[i] * (Math.log1p(v) - model.means[i]) / model.scales[i]);
  return {prediction_pp: context + .5 * model.intercept + contributions.reduce((a,b)=>a+b,0), contributions_pp: contributions};
}
