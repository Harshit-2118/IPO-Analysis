import fs from 'node:fs';
import assert from 'node:assert/strict';
import {predict} from '../web/model.js';
const model=JSON.parse(fs.readFileSync(new URL('../platform_data/model.json',import.meta.url),'utf8'));
const cases=JSON.parse(fs.readFileSync(new URL('../platform_data/parity_cases.json',import.meta.url),'utf8'));
for(const test of cases)assert.ok(Math.abs(predict(model,test.features,test.context).prediction_pp-test.expected)<1e-8);
const missing={...cases[0].features,Total_Subscription:null};
assert.ok(Number.isFinite(predict(model,missing,cases[0].context).prediction_pp));
for(const value of [-1,Infinity,NaN,true,'100'])assert.throws(()=>predict(model,{...cases[0].features,Issue_Price:value},0));
console.log(`Passed ${cases.length} browser/Python parity cases and missing-input/invalid-input guards`);

const verified=JSON.parse(fs.readFileSync(new URL('../platform_data/verified_model.json',import.meta.url),'utf8'));
const calibrated=JSON.parse(fs.readFileSync(new URL('../platform_data/verified_parity_cases.json',import.meta.url),'utf8'));
for(const test of calibrated){
  const result=predict(verified,test.features,0);
  assert.ok(Math.abs(result.prediction_pp-test.expected)<1e-8);
  for(const band of test.intervals){
    const actual=predict(verified,test.features,0,band.level).interval;
    for(const key of ['lower_pp','upper_pp','radius_pp'])assert.ok(Math.abs(actual[key]-band[key])<1e-8);
  }
}
assert.throws(()=>predict(verified,{...calibrated[0].features,Total_Subscription:null},0));
assert.throws(()=>predict(verified,calibrated[0].features,0,.95));
assert.ok(predict(verified,{...calibrated[0].features,Issue_Price:1e8},0).outside_source_range.includes('Issue_Price'));
console.log(`Passed ${calibrated.length} calibrated point/bound parity cases at both nominal levels`);

const platform=JSON.parse(fs.readFileSync(new URL('../web/data/platform.json',import.meta.url),'utf8'));
const added=platform.verified_extension.filter(r=>r.partition==='coverage_audit');
for(const row of added){
  const result=predict(verified,row.features,0);
  assert.ok(Math.abs(result.prediction_pp-row.calibrated_prediction.prediction_pp)<1e-8);
  for(const band of row.calibrated_prediction.intervals){
    const selected=predict(verified,row.features,0,band.level).interval;
    assert.ok(Math.abs(selected.lower_pp-band.lower_pp)<1e-8);
    assert.ok(Math.abs(selected.upper_pp-band.upper_pp)<1e-8);
  }
}
assert.equal(added.length,79);
console.log(`Passed ${added.length} additional coverage-cohort point/bound parity cases`);
