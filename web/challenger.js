import {header,kpi,esc,num,download} from './ui.js';

export function challengerPage(main,data){
  const r=data.challenger_report,a=data.challenger_model,s=r.selection,c=r.registered_model_comparison;
  const interval=r.intervals.find(v=>v.nominal_coverage===.9);
  const quarters=[...new Set(s.folds.map(v=>v.quarter))];
  main.innerHTML=header('A larger evidence base','The research challenger',`${r.training_n} fitting records. ${r.calibration_n} calibration records. A separate experiment that keeps the registered prospective study intact.`)+`
  <div class="notice"><b>Retrospective research.</b> The challenger uses reconstructed historical evidence. The forecast ledger and scenario calculator continue to use the frozen registered Ridge model.</div>
  <div class="kpis">
    ${kpi('Selected candidate',esc(s.selected),'Three eligible quarterly validation folds · 2024')}
    ${kpi('2026 mean absolute error',num(r.point.mae_pp,2)+'<small>pp</small>',`${r.evaluation_n} reviewed outcomes · ${num(r.training_median.mae_pp,2)} pp median baseline`)}
    ${kpi('Compared with registered model',num(c.challenger_mae_improvement_pp,2)+'<small>pp</small>','Lower MAE · improvement remains uncertain')}
    ${kpi('90% interval coverage',num(interval.coverage*100,1)+'<small>%</small>',`${interval.covered}/${interval.n} outcomes · ${num(interval.mean_width_pp,1)} pp mean width`)}
  </div>
  <div class="grid equal">
    <section class="card"><div class="card-body"><h2>Evidence before complexity</h2>
      <p>91 additional IPOs passed classification, publication timing, share-count reconciliation and official listing-price checks. A consistent source-definition audit also excludes seven older development records and ten older evaluation records from this challenger. It fits on 2023–2024 and calibrates on 2025.</p>
      <div class="fact-list"><div class="fact"><span>Fitting · 2023–2024</span><b>${r.training_n}</b></div><div class="fact"><span>Calibration · 2025</span><b>${r.calibration_n}</b></div><div class="fact"><span>Evaluation · 2026</span><b>${r.evaluation_n}</b></div><div class="fact"><span>New historical candidates excluded</span><b>${data.historical_expansion.excluded_n} / ${data.historical_expansion.candidate_n}</b></div></div>
      <p class="subtitle">17 older reviewed records have definition caveats and remain visible for study history. Current-master survivor selection and archive availability limit representativeness. This is not a complete IPO universe.</p>
      <a class="source-link" href="#/explorer?cohort=verified&year=2023">Inspect the added 2023 evidence</a></div></section>
    <section class="card"><div class="card-body"><h2>Read the tradeoff</h2>
      <p>The challenger reduces MAE from ${num(c.registered_model.mae_pp,2)} to ${num(r.point.mae_pp,2)} pp on the same 2026 sample. The paired listing-date bootstrap gives an improvement interval of <b>${num(c.paired_listing_date_cluster_95_ci_pp[0],2)} to ${num(c.paired_listing_date_cluster_95_ci_pp[1],2)} pp</b>; it includes zero.</p>
      <p>Direction accuracy is ${num(r.point.direction_accuracy*100,1)}%, compared with ${num(c.registered_model.direction_accuracy*100,1)}% for the registered model. The challenger has narrower intervals but covers fewer outcomes than the registered model on this same restricted sample. These results do not establish prospective superiority.</p>
      <div class="inline-note amber">Nominal interval coverage is not guaranteed under year-to-year distribution shift. Every result here is retrospective.</div>
    </div></section>
  </div>
  <section class="card" style="margin-top:20px"><div class="card-head"><div><h2>Selection happened before the evaluation year</h2><p>Quarterly MAE divided by each fold’s training-median MAE · lower is better</p></div></div>
    <div class="table-wrap"><table><thead><tr><th>Candidate</th>${quarters.map(q=>`<th>${esc(q)}</th>`).join('')}<th>Equal-quarter mean</th></tr></thead><tbody>
    ${Object.entries(s.scores).map(([name,score])=>`<tr><td>${esc(name)}${name===s.selected?' · selected':''}</td>${quarters.map(q=>`<td>${num(s.folds.find(f=>f.model===name&&f.quarter===q).relative_mae,3)}</td>`).join('')}<td>${num(score,3)}</td></tr>`).join('')}
    </tbody></table></div><div class="card-body"><p>Training labels must be available before each quarter’s cutoff. Scaling is fitted inside each training fold. The design requires at least 30 training and five validation records per fold, and three eligible folds. Within 1% of the best score, it prefers the simpler candidate.</p><p class="subtitle">${s.skipped.map(q=>`${esc(q.quarter)} skipped: ${q.train_n} training and ${q.validation_n} validation records.`).join(' ')}</p></div>
  </section>
  <section class="card" style="margin-top:20px"><div class="card-head"><div><h2>Performance varies by month</h2><p>Same fixed challenger throughout 2026 · no refitting on evaluation outcomes</p></div></div>
    <div class="table-wrap"><table><thead><tr><th>Listing month</th><th>Records</th><th>Challenger MAE · pp</th><th>Training-median MAE · pp</th></tr></thead><tbody>${r.monthly.map(m=>`<tr><td>${esc(m.month)}</td><td>${m.n}</td><td>${num(m.challenger.mae_pp,2)}</td><td>${num(m.training_median.mae_pp,2)}</td></tr>`).join('')}</tbody></table></div>
  </section>
  <section class="card" style="margin-top:20px"><div class="card-body"><h2>Follow the audit trail</h2><p>Seven original exclusions were recovered using rendered scan transcriptions, an archive ZIP correction, an IPO classification check and dated official ISIN evidence. Five remain excluded for contradictions or missing gross-demand evidence. A later whole-document audit flags 17 older reviewed records for ambiguous valid-bid wording. All 17 are excluded from this challenger, with original facts preserved for audit history.</p><div class="actions"><a class="button" href="#/coverage">Review coverage decisions</a><button class="button" id="challenger-export">Download experiment report</button><button class="button" id="challenger-artifact">Download research artifact</button><a class="button" href="https://github.com/Harshit-2118/IPO-Analysis/tree/main/docs/challenger" target="_blank" rel="noopener">Design and reproduction</a></div><p class="subtitle">Research artifact ${esc(a.artifact_hash.slice(0,16))}… · registered artifact ${esc(c.model_hash.slice(0,16))}…</p></div></section>`;
  document.getElementById('challenger-export').onclick=()=>download('ipo-atlas-challenger-report.json',r);
  document.getElementById('challenger-artifact').onclick=()=>download('ipo-atlas-challenger.json',a);
}
