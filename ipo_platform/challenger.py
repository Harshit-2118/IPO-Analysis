"""Separate retrospective challenger; the registered prospective artifact is immutable."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from predictive_analysis import FEATURES, TARGET, metrics
from evaluate_2026 import validate_outcomes
from verify_2026_sources import EVIDENCE, require
from .verified_data import load_extension, load_training
from .coverage import load_coverage
from .contracts import fingerprint
from .uncertainty import conformal_radius, interval_metrics

ROOT=Path(__file__).resolve().parents[1]
PREFERENCE=['training_median','ridge_100','ridge_10','ridge_1','huber','shallow_booster']


def summary(actual,predicted):
    if len(actual)==1:
        error=float(np.asarray(actual)[0]-np.asarray(predicted)[0])
        return {'n':1,'mae_pp':abs(error),'rmse_pp':abs(error),'r2':None,
                'direction_accuracy':float((np.asarray(actual)[0]>0)==(np.asarray(predicted)[0]>0))}
    return metrics(actual,predicted)


def estimator(name):
    if name=='shallow_booster':
        return HistGradientBoostingRegressor(loss='absolute_error',max_iter=100,max_leaf_nodes=7,
            min_samples_leaf=15,l2_regularization=10,learning_rate=.05,random_state=42)
    if name=='huber':
        final=HuberRegressor(epsilon=1.35,alpha=1,max_iter=2000)
    else:
        final=Ridge(alpha=int(name.split('_')[1]))
    return make_pipeline(FunctionTransformer(np.log1p),StandardScaler(),final)


def fit_predict(name, train, test):
    if name=='training_median':
        return np.repeat(float(train[TARGET].median()),len(test)), None
    fitted=estimator(name).fit(train[FEATURES],train[TARGET])
    return fitted.predict(test[FEATURES]),fitted


def select(train):
    """No calibration or evaluation labels enter this function."""
    rows=[];skipped=[]
    for quarter in pd.period_range('2024Q1','2024Q4',freq='Q'):
        cutoff=quarter.start_time.tz_localize('Asia/Kolkata').tz_convert('UTC')
        end=(quarter+1).start_time.tz_localize('Asia/Kolkata').tz_convert('UTC')
        fitting=train.loc[train.label_available_at.lt(cutoff)]
        validation=train.loc[train.feature_available_at.ge(cutoff)&train.feature_available_at.lt(end)]
        if len(fitting)<30 or len(validation)<5:
            skipped.append({'quarter':str(quarter),'train_n':len(fitting),'validation_n':len(validation),'reason':'Below predeclared minimums'})
            continue
        baseline=float(np.mean(np.abs(validation[TARGET]-fitting[TARGET].median())))
        require(baseline>0,'Undefined fold relative MAE')
        for name in PREFERENCE:
            predicted,_=fit_predict(name,fitting,validation)
            mae=float(np.mean(np.abs(validation[TARGET]-predicted)))
            rows.append({'quarter':str(quarter),'model':name,'train_n':len(fitting),'validation_n':len(validation),
                         'cutoff_utc':cutoff.isoformat(),'last_training_label':fitting.label_available_at.max().isoformat(),
                         'mae_pp':mae,'relative_mae':mae/baseline})
    folds=len({r['quarter'] for r in rows})
    scores={name:float(np.mean([r['relative_mae'] for r in rows if r['model']==name])) for name in PREFERENCE} if rows else {}
    if folds<3:
        selected='ridge_10';status='insufficient_folds_fixed_fallback'
    else:
        best=min(scores.values())
        selected=next(name for name in PREFERENCE if scores[name]<=best*1.01)
        status='selected_by_2024_quarterly_validation'
    return {'selected':selected,'status':status,'scored_folds':folds,'scores':scores,'folds':rows,'skipped':skipped}


def experiment(history, evaluation):
    train=history.loc[history['Listing Date'].dt.year.isin([2023,2024])].sort_values(['Listing Date','ISIN'])
    calibration=history.loc[history['Listing Date'].dt.year.eq(2025)].sort_values(['Listing Date','ISIN'])
    require(len(train)>=30 and len(calibration)>=10 and len(evaluation)>0,'Insufficient chronological cohort')
    require(not history.ISIN.duplicated().any() and set(history.ISIN).isdisjoint(evaluation.ISIN),'Overlapping cohort identities')
    require(train.label_available_at.max()<calibration.feature_available_at.min(),'Train outcome crosses calibration boundary')
    require(calibration.label_available_at.max()<pd.to_datetime(evaluation.prediction_asof_utc,utc=True).min(),'Calibration crosses evaluation boundary')
    selection=select(train)
    name=selection['selected']
    cal_prediction,fitted=fit_predict(name,train,calibration)
    predicted=np.repeat(float(train[TARGET].median()),len(evaluation)) if fitted is None else fitted.predict(evaluation[FEATURES])
    scores=np.abs(calibration[TARGET].to_numpy()-cal_prediction).tolist()
    levels=[conformal_radius(scores,level) for level in [.8,.9]]
    baseline=float(train[TARGET].median())
    columns=['ISIN','symbol','Listing Date']+FEATURES+[TARGET]
    artifact={'status':'research_only_not_registered_for_prospective_forecasts','selected_model':name,
              'training_n':len(train),'calibration_n':len(calibration),
              'training_fingerprint':fingerprint(json.loads(train[columns].to_json(orient='records',date_format='iso'))),
              'calibration_fingerprint':fingerprint(json.loads(calibration[columns].to_json(orient='records',date_format='iso'))),
              'trained_until':train.label_available_at.max().isoformat(),'calibrated_until':calibration.label_available_at.max().isoformat(),
              'historical_median':baseline,'calibration':levels,'features':FEATURES,
              'reproduction':'python -m ipo_platform.challenger; rebuilds estimator from hash-audited source facts and fixed design'}
    if fitted is not None and (name.startswith('ridge_') or name=='huber'):
        scaler,reg=fitted.steps[1][1],fitted.steps[2][1]
        artifact.update(log1p=True,mean=scaler.mean_.tolist(),scale=scaler.scale_.tolist(),coefficients=reg.coef_.tolist(),intercept=float(reg.intercept_))
    artifact['artifact_hash']=fingerprint(artifact)
    predictions=[{'symbol':r['symbol'],'isin':r['ISIN'],'listing_date':r['Listing Date'].date().isoformat(),
                  'actual_pp':float(r[TARGET]),'prediction_pp':float(p),'baseline_pp':baseline}
                 for r,p in zip(evaluation.to_dict('records'),predicted)]
    monthly=[]
    for month,group in pd.DataFrame(predictions).groupby(lambda i:predictions[i]['listing_date'][:7]):
        monthly.append({'month':month,'n':len(group),'challenger':summary(group.actual_pp,group.prediction_pp),
                        'training_median':summary(group.actual_pp,group.baseline_pp)})
    report={'status':'retrospective_challenger_not_prospective','selection':selection,'training_n':len(train),
            'calibration_n':len(calibration),'evaluation_n':len(evaluation),
            'point':metrics(evaluation[TARGET],predicted),'training_median':metrics(evaluation[TARGET],[baseline]*len(evaluation)),
            'intervals':[interval_metrics(evaluation[TARGET].tolist(),predicted.tolist(),b['radius_pp'],b['level']) for b in levels],
            'monthly':monthly,'predictions':predictions,'artifact_hash':artifact['artifact_hash'],
            'limitations':['2026 outcomes were already inspected in prior project versions; evaluation is retrospective',
                          'Current-master survivor and primary archive availability selection',
                          'Chronological distribution shift can invalidate nominal conformal coverage',
                          'No prospective superiority claim or replacement of the registered model']}
    return artifact,report


def run():
    original,_=load_extension();additional,manifest=load_training()
    features=pd.read_csv(EVIDENCE/'features.csv')
    frozen=validate_outcomes(features,pd.read_csv(EVIDENCE/'outcomes.csv'),json.loads((EVIDENCE/'price_sources.json').read_text()))
    coverage,_,_=load_coverage()
    evaluation=pd.concat([frozen,coverage],ignore_index=True)
    history=pd.concat([original,additional],ignore_index=True)
    from .definition_review import eligible_phases
    history,evaluation,definition_audit=eligible_phases(history,evaluation)
    artifact,report=experiment(history,evaluation)
    report['definition_audit']=definition_audit
    from .inference import load_model,predict
    from evaluate_2026 import paired_interval
    registered=load_model(ROOT/'platform_data/verified_model.json')
    registered_points=[predict(registered,{key:r[key] for key in FEATURES},0)['prediction_pp'] for r in evaluation.to_dict('records')]
    comparison=evaluation.copy()
    comparison['historical_median']=registered_points
    comparison['challenger']=[r['prediction_pp'] for r in report['predictions']]
    low,high=paired_interval(comparison,'challenger')
    report['registered_model_comparison']={'model_hash':registered['artifact_hash'],'same_evaluation_n':len(evaluation),
            'registered_model':metrics(evaluation[TARGET],registered_points),
            'registered_intervals':[interval_metrics(evaluation[TARGET].tolist(),registered_points,b['radius_pp'],b['level']) for b in registered['calibration']['levels']],
            'challenger_mae_improvement_pp':float((evaluation[TARGET]-registered_points).abs().mean()-report['point']['mae_pp']),
            'paired_listing_date_cluster_95_ci_pp':[float(low),float(high)],
            'bootstrap':'5000 paired listing-date cluster resamples; seed 42; retrospective, not a promotion decision'}
    report['design']=json.loads((ROOT/'docs/challenger/DESIGN.json').read_text(encoding='utf-8'))
    report['additional_data_manifest']=manifest
    return artifact,report


if __name__=='__main__':
    artifact,report=run()
    for path,value in [(ROOT/'platform_data/challenger.json',artifact),(ROOT/'docs/challenger/report.json',report)]:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:report[k] for k in ['training_n','calibration_n','evaluation_n','point','training_median','intervals']},indent=2))
    print(json.dumps(report['selection'],indent=2))
