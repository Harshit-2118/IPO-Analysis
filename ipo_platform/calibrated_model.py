"""Fit on verified 2024 facts, calibrate on 2025, evaluate unchanged 2026 facts."""
import json
from copy import deepcopy
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from predictive_analysis import FEATURES, TARGET, metrics
from evaluate_2026 import validate_outcomes
from verify_2026_sources import audit, EVIDENCE
from .contracts import CONTRACT, fingerprint
from .verified_data import load_extension
from .uncertainty import calibration_scores, conformal_radius, intervals, interval_metrics

ROOT=Path(__file__).resolve().parents[1]


def run(*,frozen=None):
    extension,manifest=load_extension()
    design=json.loads((ROOT/'docs/uncertainty/DESIGN.json').read_text(encoding='utf-8'))
    train=extension.loc[extension['Listing Date'].dt.year.eq(2024)].copy()
    calibration=extension.loc[extension['Listing Date'].dt.year.eq(2025)].copy()
    _,features,_=audit()
    test=validate_outcomes(features,pd.read_csv(EVIDENCE/'outcomes.csv'),json.loads((EVIDENCE/'price_sources.json').read_text()))
    test['feature_available_at']=pd.to_datetime(test.prediction_asof_utc,utc=True)
    if len(train)<design['minimum_train'] or len(calibration)<design['minimum_calibration']:
        raise ValueError('Verified train/calibration cohorts are below the fixed minimums')
    if set(train.ISIN)&set(calibration.ISIN) or (set(train.ISIN)|set(calibration.ISIN))&set(test.ISIN):
        raise ValueError('Training, calibration and evaluation identities overlap')
    train_last=train.label_available_at.max();calibration_last=calibration.label_available_at.max()
    if train_last>=calibration.feature_available_at.min() or calibration_last>=test.feature_available_at.min():
        raise ValueError('A fitting or calibration outcome was unavailable at the next phase cutoff')
    estimator=make_pipeline(FunctionTransformer(np.log1p),StandardScaler(),Ridge(alpha=10))
    estimator.fit(train[FEATURES],train[TARGET])
    scaler,ridge=estimator.steps[1][1],estimator.steps[2][1]
    train_records=json.loads(train[['ISIN','Opening Date','Listing Date']+FEATURES+[TARGET]].to_json(orient='records',date_format='iso'))
    calibration_records=json.loads(calibration[['ISIN','Listing Date']+FEATURES+[TARGET]].to_json(orient='records',date_format='iso'))
    model={'version':'verified-ridge-split-conformal-v1','model_type':'ridge','status':'research_only','features':FEATURES,
           'contract':CONTRACT,'requires_complete_features':True,'training_n':len(train),
           'trained_until':train_last.isoformat(),'calibrated_until':calibration_last.isoformat(),
           'training_fingerprint':fingerprint(train_records),'calibration_fingerprint':fingerprint(calibration_records),
           'historical_median':float(train[TARGET].median()),'imputation_medians':train[FEATURES].median().tolist(),
           'missing_indicators':[],'means':scaler.mean_.tolist(),'scales':scaler.scale_.tolist(),
           'coefficients':ridge.coef_.tolist(),'intercept':float(ridge.intercept_),
           'feature_ranges':{name:{'min':float(extension[name].min()),'max':float(extension[name].max())} for name in FEATURES},
           'warning':'Chronological split calibration; future nominal coverage is not guaranteed under market shift. Retrospective research only.'}
    model_fit_hash=fingerprint(model)
    calibration_rows=[]
    if frozen is not None:
        from .inference import predict
        if fingerprint({k:v for k,v in frozen.items() if k!='artifact_hash'})!=frozen['artifact_hash']:
            raise ValueError('Frozen artifact integrity failure')
        for key in ['version','model_type','contract','training_n','training_fingerprint','calibration_fingerprint','trained_until','calibrated_until']:
            if frozen[key]!=model[key]:raise ValueError('Frozen model evidence/configuration changed: '+key)
        for key in ['means','scales','coefficients','intercept','imputation_medians']:
            if not np.allclose(frozen[key],model[key],rtol=0,atol=1e-8):raise ValueError('Fresh fit differs from registered weights: '+key)
        cal_predicted=np.array([predict(frozen,{k:r[k] for k in FEATURES},0)['prediction_pp'] for r in calibration.to_dict('records')])
    else:
        cal_predicted=estimator.predict(calibration[FEATURES])
    for row,point in zip(calibration.to_dict('records'),cal_predicted):
        calibration_rows.append({'id':row['ISIN'],'symbol':row['symbol'],'prediction_pp':float(point),'actual_pp':float(row[TARGET]),
                                 'label_available_at':row['label_available_at'].isoformat()})
    cutoff=test.feature_available_at.min().isoformat()
    scores=calibration_scores(calibration_rows,cutoff,set(train.ISIN))
    levels=[conformal_radius(scores,level) for level in design['levels']]
    model['calibration']={'method':'chronological_split_conformal_absolute_residual','model_fit_hash':model_fit_hash,
                          'cutoff':cutoff,'n':len(scores),'levels':levels,'assumption':'Exchangeability is not established across IPO years'}
    model['artifact_hash']=fingerprint(model)
    if frozen is not None:
        if len(levels)!=len(frozen['calibration']['levels']):raise ValueError('Frozen calibration levels changed')
        for reproduced,registered in zip(levels,frozen['calibration']['levels']):
            if any(reproduced[k]!=registered[k] for k in ['level','n','rank','status']) or not np.isclose(reproduced['radius_pp'],registered['radius_pp'],rtol=0,atol=1e-8):
                raise ValueError('Frozen calibration no longer reproduces')
        model=deepcopy(frozen);levels=model['calibration']['levels']
        test_predicted=np.array([predict(model,{k:r[k] for k in FEATURES},0)['prediction_pp'] for r in test.to_dict('records')])
    else:
        test_predicted=estimator.predict(test[FEATURES])
    baseline=model['historical_median']
    baseline_scores=calibration_scores([{**r,'prediction_pp':baseline} for r in calibration_rows],cutoff,set(train.ISIN))
    baseline_levels=[conformal_radius(baseline_scores,level) for level in design['levels']]
    interval_scores=[]
    for name,predicted,radii in [('verified_ridge',test_predicted,levels),('historical_median',np.full(len(test),baseline),baseline_levels)]:
        for calibration_level in radii:
            interval_scores.append({'model':name,'calibration_n':len(scores),'radius_pp':calibration_level['radius_pp'],
                                    **interval_metrics(test[TARGET].to_numpy(),predicted,calibration_level['radius_pp'],calibration_level['level'])})
    predictions=[]
    for row,point in zip(test.to_dict('records'),test_predicted):
        band=intervals(float(point),levels)
        predictions.append({'id':row['ISIN'],'symbol':row['symbol'],'listing_date':row['Listing Date'].date().isoformat(),
                            'prediction_asof':row['prediction_asof_utc'],'actual_pp':float(row[TARGET]),'prediction_pp':float(point),
                            'baseline_pp':baseline,'intervals':band,
                            'outside_source_range':[name for name in FEATURES if row[name]<model['feature_ranges'][name]['min'] or row[name]>model['feature_ranges'][name]['max']]})
    monthly=[]
    for month,group in pd.DataFrame(predictions).groupby(lambda i:predictions[i]['listing_date'][:7]):
        for level in levels:
            monthly.append({'month':month,**interval_metrics(group.actual_pp.tolist(),group.prediction_pp.tolist(),level['radius_pp'],level['level'])})
    report={'status':'retrospective_chronological_evaluation','design':design,'data_manifest':manifest,
            'fit_n':len(train),'calibration_n':len(calibration),'test_n':len(test),
            'training_last_label_available':train_last.isoformat(),'calibration_first_prediction':calibration.feature_available_at.min().isoformat(),
            'calibration_last_label_available':calibration_last.isoformat(),'test_first_prediction':cutoff,
            'fit_ids':train.ISIN.tolist(),'calibration_ids':calibration.ISIN.tolist(),'test_ids':test.ISIN.tolist(),
            'point_metrics':[{'model':'verified_ridge',**metrics(test[TARGET],test_predicted)},
                             {'model':'historical_median',**metrics(test[TARGET],np.full(len(test),baseline))}],
            'interval_metrics':interval_scores,'monthly':monthly,'predictions':predictions,
            'caveats':['All periods were inspected before this extension; this is not a prospective validation',
                       'Market shift and dependence can invalidate exchangeability-based nominal guarantees',
                       'Wilson coverage intervals treat observations as independent; IPOs can share market conditions',
                       'Primary-source availability sampling is not a complete IPO universe',
                       'Listing-day-end outcome availability is a retrospective convention, not first-release proof']}
    return model,report,calibration_rows


if __name__=='__main__':
    from .inference import load_model
    model,report,rows=run(frozen=load_model(ROOT/'platform_data/verified_model.json'))
    for name,value in [('docs/uncertainty/report.json',report),('docs/uncertainty/calibration_scores.json',rows)]:
        path=ROOT/name;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({'fit_n':report['fit_n'],'calibration_n':report['calibration_n'],'test_n':report['test_n'],
                      'point_metrics':report['point_metrics'],'interval_metrics':report['interval_metrics']},indent=2))
