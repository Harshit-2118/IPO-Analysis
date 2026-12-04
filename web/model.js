// Data-only portable preprocessing and linear inference; parity-tested against Python.
export function predict(model, features, context, level=.9) {
  if (!Number.isFinite(context)) throw new Error('Invalid context');
  if (Object.keys(features).sort().join('|') !== [...model.features].sort().join('|')) throw new Error('Exact feature schema required');
  const raw = model.features.map((key, i) => {
    const value = features[key];
    if (value !== null && (typeof value !== 'number' || !Number.isFinite(value) || value < 0 || (i < 2 && value <= 0))) throw new Error('Enter finite nonnegative inputs. Issue terms must be positive.');
    return value;
  });
  if(model.requires_complete_features && raw.some(value=>value===null))throw new Error('Complete reviewed inputs are required for the calibrated model.');
  const values = raw.map((v, i) => v === null ? model.imputation_medians[i] : v);
  values.push(...model.missing_indicators.map(i => Number(raw[i] === null)));
  const weight=model.model_type==='ridge'?1:.5;
  const contributions = values.map((v, i) => weight * model.coefficients[i] * (Math.log1p(v) - model.means[i]) / model.scales[i]);
  const point=(model.model_type==='ridge'?0:context)+weight*model.intercept+contributions.reduce((a,b)=>a+b,0);
  const bands=(model.calibration?.levels||[]).map(item=>({...item,lower_pp:item.radius_pp===null?null:point-item.radius_pp,upper_pp:item.radius_pp===null?null:point+item.radius_pp}));
  const selected=bands.find(item=>item.level===level)||null;
  if(bands.length&&!selected)throw new Error('The requested interval level is unavailable.');
  const outside=Object.entries(features).filter(([key,value])=>value!==null&&model.feature_ranges?.[key]&&(value<model.feature_ranges[key].min||value>model.feature_ranges[key].max)).map(([key])=>key);
  return {prediction_pp:point,contributions_pp:contributions,interval:selected,intervals:bands,outside_source_range:outside};
}
