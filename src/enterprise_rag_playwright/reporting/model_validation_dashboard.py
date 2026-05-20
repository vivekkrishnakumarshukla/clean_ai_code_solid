from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def _json_for_html(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False).replace('</', '<\\/')


def write_html_dashboard(
    path: Path,
    rows: list[dict[str, Any]],
    summary: dict[str, Any],
    gate: dict[str, Any],
    backend_results: dict[str, Any],
    global_issues: dict[str, Any],
) -> None:
    """Write a self-contained enterprise validation dashboard.

    The dashboard intentionally avoids external CDN dependencies so the HTML can
    be attached to emails, opened from disk, or uploaded to an internal portal.
    All charts are generated from the embedded validation JSON at runtime.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        'rows': rows,
        'summary': summary,
        'gate': gate,
        'backend_results': backend_results,
        'global_issues': global_issues,
    }
    data_json = _json_for_html(payload)
    title = 'Enterprise RAG Model Validation Matrix'
    html_text = _DASHBOARD_TEMPLATE.replace('__TITLE__', html.escape(title)).replace('__DATA_JSON__', data_json)
    path.write_text(html_text, encoding='utf-8')


_DASHBOARD_TEMPLATE = r'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>__TITLE__</title>
  <style>
    :root {
      --bg:#08111f; --bg2:#0f172a; --panel:#111827; --card:#162033; --card2:#1f2937;
      --text:#e5e7eb; --muted:#9ca3af; --pass:#22c55e; --fail:#ef4444; --warn:#f59e0b;
      --line:#334155; --link:#93c5fd; --blue:#60a5fa; --purple:#a78bfa; --cyan:#22d3ee;
    }
    * { box-sizing:border-box; }
    body { margin:0; font-family:Inter,Segoe UI,Arial,sans-serif; background:radial-gradient(circle at top left,#1e3a8a 0,#0f172a 34%,#08111f 100%); color:var(--text); }
    header { padding:26px 32px 18px; border-bottom:1px solid var(--line); position:sticky; top:0; background:rgba(8,17,31,.94); z-index:20; backdrop-filter:blur(10px); }
    h1 { margin:0 0 7px; font-size:30px; letter-spacing:-.03em; }
    .subtitle { color:var(--muted); font-size:14px; max-width:1200px; line-height:1.45; }
    .wrap { padding:22px 32px 48px; }
    .cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:14px; margin-bottom:18px; }
    .card { background:linear-gradient(180deg,rgba(31,41,55,.96),rgba(17,24,39,.92)); border:1px solid var(--line); border-radius:18px; padding:16px; box-shadow:0 16px 36px rgba(0,0,0,.24); }
    .metric { font-size:26px; font-weight:800; margin-top:7px; letter-spacing:-.02em; }
    .label { color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:.09em; }
    .pass { color:var(--pass); } .fail { color:var(--fail); } .warn { color:var(--warn); } .muted { color:var(--muted); }
    .toolbar { display:flex; flex-wrap:wrap; gap:10px; margin:18px 0; align-items:center; }
    input, select, button { background:#0b1220; color:var(--text); border:1px solid var(--line); border-radius:10px; padding:10px 12px; }
    input { min-width:280px; flex:1; } button { cursor:pointer; } button:hover { border-color:var(--link); }
    .grid2 { display:grid; grid-template-columns:1.28fr .72fr; gap:16px; align-items:start; }
    .gridCharts { display:grid; grid-template-columns:repeat(auto-fit,minmax(330px,1fr)); gap:16px; margin:18px 0 22px; }
    .panel { background:rgba(17,24,39,.88); border:1px solid var(--line); border-radius:18px; padding:16px; box-shadow:0 16px 36px rgba(0,0,0,.18); }
    .panel h2,.panel h3 { margin:0 0 10px; }
    .panel .hint { color:var(--muted); font-size:12px; line-height:1.35; margin-bottom:12px; }
    @media(max-width:1050px) { .grid2 { grid-template-columns:1fr; } header { position:static; } th { top:0 !important; } }
    table { width:100%; border-collapse:separate; border-spacing:0; background:rgba(17,24,39,.88); border:1px solid var(--line); border-radius:16px; overflow:hidden; }
    th,td { padding:10px 12px; border-bottom:1px solid var(--line); vertical-align:top; font-size:13px; }
    th { color:#cbd5e1; text-align:left; position:sticky; top:116px; background:#111827; cursor:pointer; z-index:8; }
    tr:hover td { background:rgba(59,130,246,.08); }
    code { color:#bfdbfe; white-space:pre-wrap; }
    .pill { display:inline-block; border-radius:999px; padding:3px 8px; font-size:12px; font-weight:800; }
    .pill.pass { background:rgba(34,197,94,.13); } .pill.fail { background:rgba(239,68,68,.14); } .pill.warn { background:rgba(245,158,11,.14); }
    .bar { height:9px; background:#0b1220; border-radius:999px; overflow:hidden; margin-top:8px; border:1px solid rgba(255,255,255,.06); }
    .fill { height:100%; background:linear-gradient(90deg,#ef4444,#f59e0b,#22c55e); transition:width .35s ease; }
    .barRow { display:grid; grid-template-columns:170px 1fr 64px; gap:10px; align-items:center; margin:10px 0; }
    .barRow .name { font-size:13px; color:#dbeafe; }
    .barRow .score { text-align:right; font-weight:700; }
    .barRow.na { opacity:.78; }
    .barRow.na .bar { background:repeating-linear-gradient(45deg,#0b1220,#0b1220 6px,#1f2937 6px,#1f2937 12px); }
    .barRow.na .fill { display:none; }
    .mini { font-size:11px; color:var(--muted); }
    details { background:rgba(17,24,39,.88); border:1px solid var(--line); border-radius:14px; padding:12px; margin-bottom:12px; }
    summary { cursor:pointer; font-weight:800; }
    .small { color:var(--muted); font-size:12px; white-space:pre-wrap; }
    .section-title { margin:22px 0 10px; font-size:18px; }
    .donutWrap { display:flex; gap:18px; align-items:center; }
    .donut { width:132px; height:132px; border-radius:50%; display:grid; place-items:center; background:conic-gradient(var(--pass) 0deg, var(--pass) 0deg, var(--fail) 0deg 360deg); box-shadow:inset 0 0 0 16px rgba(255,255,255,.04); }
    .donutInner { width:86px; height:86px; border-radius:50%; background:#111827; display:grid; place-items:center; text-align:center; border:1px solid var(--line); }
    .donutInner strong { font-size:22px; }
    .legend { display:grid; gap:7px; }
    .dot { width:10px; height:10px; border-radius:50%; display:inline-block; margin-right:8px; }
    .radar { width:100%; min-height:280px; display:grid; place-items:center; }
    .radar svg { max-width:380px; width:100%; height:auto; }
    .heatmap { display:grid; gap:6px; }
    .heatRow { display:grid; grid-template-columns:70px repeat(6,1fr); gap:6px; align-items:center; }
    .heatCell { min-height:28px; border-radius:8px; padding:6px 5px; text-align:center; font-size:11px; border:1px solid rgba(255,255,255,.08); }
    .heatHeader { color:var(--muted); font-size:11px; text-align:center; }
    .callout { border-left:4px solid var(--blue); background:rgba(96,165,250,.08); padding:12px; border-radius:10px; margin-top:10px; color:#dbeafe; }
    .riskList { display:grid; gap:8px; }
    .riskItem { padding:10px; border-radius:12px; border:1px solid var(--line); background:rgba(15,23,42,.65); }
  </style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <div class="subtitle">Live, self-contained dashboard for RAG-generated Playwright automation quality. The visuals below are calculated from the validation matrix JSON embedded in this HTML: retrieval quality, generation quality, hallucination risk, automation correctness, and execution reliability.</div>
</header>
<div class="wrap">
  <div id="dashboardStatus" class="small" style="margin-bottom:12px;color:#fbbf24;">Loading dashboard data...</div>
  <div id="cards" class="cards"></div>

  <div class="gridCharts">
    <section class="panel">
      <h2>Management scorecard</h2>
      <div class="hint">One-page executive view. Green means the RAG pipeline is production-friendly; amber means review; red means action required.</div>
      <div id="scoreBars"></div>
      <div id="riskNarrative" class="callout"></div>
    </section>
    <section class="panel">
      <h2>Quality radar</h2>
      <div class="hint">Balanced view across RAG quality, generation quality, automation correctness, and execution reliability.</div>
      <div id="radar" class="radar"></div>
    </section>
    <section class="panel">
      <h2>Pass/fail distribution</h2>
      <div class="hint">Step-level validation status calculated from generated calls, page methods, locators, and optional golden references.</div>
      <div id="donutPanel"></div>
    </section>
    <section class="panel">
      <h2>Step heatmap</h2>
      <div class="hint">Non-technical view of where each step is strong or weak. Click table filters below to inspect details.</div>
      <div id="heatmap" class="heatmap"></div>
    </section>
  </div>

  <div class="toolbar">
    <input id="search" placeholder="Search step, method, page, locator, explanation..." />
    <select id="statusFilter"><option value="">All statuses</option><option value="PASS">PASS</option><option value="FAIL">FAIL</option></select>
    <select id="pageFilter"><option value="">All pages</option></select>
    <button onclick="downloadVisibleCsv()">Download visible CSV</button>
    <button onclick="resetFilters()">Reset</button>
  </div>
  <div class="grid2">
    <div>
      <h2 class="section-title">Step-level validation matrix</h2>
      <div style="overflow:auto; max-height:70vh; border-radius:16px;">
        <table id="matrix"><thead><tr id="thead"></tr></thead><tbody id="tbody"></tbody></table>
      </div>
    </div>
    <aside>
      <h2 class="section-title">Gate and backend details</h2>
      <div id="details"></div>
    </aside>
  </div>
</div>
<script>
const DATA = __DATA_JSON__;
const columns = [
  ['step_id','Step'], ['status','Status'], ['input_step','Functional step'], ['actual_call','Actual call'],
  ['actual_page','Page'], ['actual_method','Method'], ['actual_locator_key','Locator'],
  ['mapped','Mapped'], ['method_exists','Method exists'], ['locator_exists','Locator exists'], ['locator_contract_valid','Locator contract'],
  ['token_f1','Token F1'], ['rougeL','ROUGE-L'], ['bleu','BLEU'], ['explanation','Explanation']
];
const chartKeys = [
  ['faithfulness','Faithfulness'], ['answer_relevancy','Answer relevancy'], ['contextual_relevancy','Contextual relevancy'],
  ['hallucination_safety','Hallucination safety'], ['retrieval_quality','Retrieval quality'], ['generation_quality','Generation quality'],
  ['automation_correctness','Automation correctness'], ['execution_reliability','Execution reliability'],
  ['contextual_precision','Contextual precision'], ['contextual_recall','Contextual recall']
];
let sortKey = 'step_index'; let sortAsc = true; let visibleRows = [];
function clamp(v) { v=Number(v); return Number.isFinite(v) ? Math.max(0,Math.min(1,v)) : null; }
function val(v, fallback=null) { const c=clamp(v); return c===null ? fallback : c; }
function fmt(v) { if(v===null || v===undefined || v==='') return ''; if(typeof v==='number') return Number.isInteger(v) ? String(v) : v.toFixed(4); return String(v); }
function pct(v) { const c=clamp(v); return c===null ? 'N/A' : (c*100).toFixed(1)+'%'; }
function esc(s) { return String(s).replace(/[&<>"']/g, m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m])); }
function mean(arr) { const vals=arr.map(clamp).filter(v=>v!==null); return vals.length ? vals.reduce((a,b)=>a+b,0)/vals.length : null; }
function getByPath(obj, path) { return path.split('.').reduce((o,k)=>o && o[k]!==undefined ? o[k] : undefined, obj); }
function findNumeric(obj, patterns) {
  const results=[];
  function walk(o, keyPath='') {
    if(!o || typeof o!=='object') return;
    Object.entries(o).forEach(([k,v])=>{
      const p=keyPath ? keyPath+'.'+k : k;
      if(typeof v==='number' && patterns.some(rx=>rx.test(p))) results.push(v);
      else if(v && typeof v==='object') walk(v,p);
    });
  }
  walk(obj);
  return results.length ? mean(results) : null;
}
function metricSource(metric, source, evaluated=true) { return {score: clamp(metric), source: source || 'derived', evaluated}; }
function firstJudgeScore(primary, fallback) { const v=val(primary, fallback); return clamp(v); }
function judgeMetricSource(score, source) {
  const c=clamp(score);
  return c===null
    ? metricSource(null, 'not evaluated - enable deepeval or ragas', false)
    : metricSource(c, source || 'RAGAS/DeepEval', true);
}
function computeMetrics() {
  const s=DATA.summary||{}, b=DATA.backend_results||{};
  const ragasScores=getByPath(b,'ragas.scores')||{};
  const deepevalScores=b.deepeval||{};
  const hf=b.huggingface||{};
  const faith = firstJudgeScore(ragasScores.faithfulness, findNumeric(deepevalScores,[/faithfulness/i]));
  const ansRel = firstJudgeScore(ragasScores.answer_relevancy ?? ragasScores.answer_relevance ?? ragasScores.response_relevancy, findNumeric(deepevalScores,[/answer.*relev/i,/relevancy/i]));
  const ctxPrec = firstJudgeScore(ragasScores.context_precision, findNumeric(deepevalScores,[/context.*precision/i]));
  const ctxRecall = firstJudgeScore(ragasScores.context_recall, findNumeric(deepevalScores,[/context.*recall/i]));
  const ctxRel = firstJudgeScore(ragasScores.context_relevancy ?? ragasScores.context_relevance, findNumeric(deepevalScores,[/context.*relev/i]));

  // Deterministic/HF metrics can safely derive these operational views.
  // They must not be presented as LLM-as-judge metrics such as faithfulness.
  const generation = mean([s.avg_token_f1, s.avg_rougeL, s.avg_bleu, s.golden_method_f1, hf.hf_rougeL, hf.hf_bleu]);
  const automation = mean([s.page_file_accuracy, s.method_existence_accuracy, s.locator_reference_accuracy, s.locator_contract_accuracy, s.page_variable_accuracy, s.spec_shape_compliance, s.spec_contract_compliance, s.page_method_owner_compliance]);
  const retrievalGrounding = mean([s.locator_reference_accuracy, s.locator_contract_accuracy, s.method_existence_accuracy, s.step_coverage]);
  const execution = s.playwright_final_status === 'failed' ? 0 : (s.playwright_final_status ? 1 : mean([s.spec_shape_compliance, s.spec_contract_compliance, s.page_method_owner_compliance]));

  const hallucinationRisk = faith===null ? null : 1 - mean([faith, automation, generation, s.golden_exact_call_accuracy].filter(v=>clamp(v)!==null));
  return {
    faithfulness: judgeMetricSource(faith, 'RAGAS/DeepEval'),
    answer_relevancy: judgeMetricSource(ansRel, 'RAGAS/DeepEval'),
    contextual_relevancy: judgeMetricSource(ctxRel, 'RAGAS/DeepEval'),
    hallucination_safety: hallucinationRisk===null ? metricSource(null, 'not evaluated - enable deepeval or ragas', false) : metricSource(1 - Math.max(0,Math.min(1,hallucinationRisk)), 'derived from judge faithfulness + output risk', true),
    hallucination_risk: hallucinationRisk===null ? metricSource(null, 'not evaluated - enable deepeval or ragas', false) : metricSource(hallucinationRisk, 'lower is better', true),
    retrieval_quality: metricSource(mean([retrievalGrounding, ctxPrec, ctxRecall, ctxRel]), ctxPrec!==null || ctxRecall!==null || ctxRel!==null ? 'judge context scores + deterministic grounding' : 'derived from method/locator/step grounding', true),
    generation_quality: metricSource(generation, 'token F1 + ROUGE-L + BLEU + golden method scores', true),
    automation_correctness: metricSource(automation, 'page/method/locator/spec guards', true),
    execution_reliability: metricSource(execution, 'Playwright final status + architecture gates', true),
    contextual_precision: judgeMetricSource(ctxPrec, 'RAGAS/DeepEval'),
    contextual_recall: judgeMetricSource(ctxRecall, 'RAGAS/DeepEval')
  };
}
const METRICS = computeMetrics();
function statusClass(v, reverse=false) { const c=clamp(v); if(c===null) return 'warn'; const value=reverse ? 1-c : c; return value>=.85?'pass':value>=.70?'warn':'fail'; }
function card(label, value, cls='') { return `<div class="card"><div class="label">${esc(label)}</div><div class="metric ${cls}">${esc(value)}</div></div>`; }
function renderCards() {
  document.getElementById('dashboardStatus').style.display='none';
  const s = DATA.summary || {}; const g = DATA.gate || {}; const statusCls = g.status === 'passed' ? 'pass' : 'fail';
  document.getElementById('cards').innerHTML = [
    card('Gate status', (g.status||'unknown').toUpperCase(), statusCls),
    card('Total steps', fmt(s.total_steps)),
    card('RAG quality', pct(mean([METRICS.retrieval_quality.score,METRICS.faithfulness.score,METRICS.answer_relevancy.score])), statusClass(mean([METRICS.retrieval_quality.score,METRICS.faithfulness.score,METRICS.answer_relevancy.score]))),
    card('Automation correctness', pct(METRICS.automation_correctness.score), statusClass(METRICS.automation_correctness.score)),
    card('Execution reliability', pct(METRICS.execution_reliability.score), statusClass(METRICS.execution_reliability.score)),
    card('Hallucination risk', pct(METRICS.hallucination_risk.score), statusClass(METRICS.hallucination_risk.score,true)),
    card('Avg ROUGE-L', pct(s.avg_rougeL), statusClass(s.avg_rougeL)),
    card('Avg BLEU', pct(s.avg_bleu), statusClass(s.avg_bleu))
  ].join('');
}
function renderScoreBars() {
  const html = chartKeys.map(([key,label])=>{
    const m=METRICS[key]||{}; const score=clamp(m.score); const isNA=score===null || m.evaluated===false; const cls=isNA?'muted':statusClass(score); const width=isNA?0:score*100;
    return `<div class="barRow ${isNA?'na':''}"><div><div class="name">${esc(label)}</div><div class="mini">${esc(m.source||'derived')}</div></div><div class="bar"><div class="fill" style="width:${width}%"></div></div><div class="score ${cls}">${isNA?'N/A':pct(score)}</div></div>`;
  }).join('');
  document.getElementById('scoreBars').innerHTML = html;
  const low = chartKeys.map(([k,l])=>[l,METRICS[k]?.score]).filter(x=>clamp(x[1])!==null).sort((a,b)=>a[1]-b[1]).slice(0,2);
  const judgeNA = chartKeys.filter(([k])=>['faithfulness','answer_relevancy','contextual_relevancy','contextual_precision','contextual_recall','hallucination_safety'].includes(k) && METRICS[k]?.evaluated===false).map(([,l])=>l);
  const gate = (DATA.gate||{}).status === 'passed' ? 'PASS' : 'REVIEW REQUIRED';
  const judgeMsg = judgeNA.length ? ` LLM-as-judge metrics not evaluated in this run: ${judgeNA.map(esc).join(', ')}. Enable deepeval or ragas to populate them.` : '';
  document.getElementById('riskNarrative').innerHTML = `<strong>Executive interpretation:</strong> Gate status is <strong>${esc(gate)}</strong>. Lowest focus areas: ${low.map(x=>`${esc(x[0])} (${pct(x[1])})`).join(', ') || 'none'}.${judgeMsg}`;
}
function polar(cx,cy,r,angleDeg) { const a=(angleDeg-90)*Math.PI/180; return [cx+r*Math.cos(a), cy+r*Math.sin(a)]; }
function renderRadar() {
  const preferred = [
    ['faithfulness','Faithfulness'], ['answer_relevancy','Relevancy'], ['retrieval_quality','Retrieval'],
    ['generation_quality','Generation'], ['automation_correctness','Automation'], ['execution_reliability','Execution']
  ];
  const axes = preferred.filter(([k])=>clamp(METRICS[k]?.score)!==null);
  if(axes.length < 3) {
    document.getElementById('radar').innerHTML = '<div class="callout">Not enough evaluated metrics for radar. Run with <code>--validation-backends deterministic,huggingface,deepeval,ragas</code> to include faithfulness and relevancy scores.</div>';
    return;
  }
  const cx=180, cy=145, maxR=102;
  const rings=[.25,.5,.75,1].map(fr=>{
    const pts=axes.map((_,i)=>polar(cx,cy,maxR*fr,i*360/axes.length).join(',')).join(' ');
    return `<polygon points="${pts}" fill="none" stroke="rgba(148,163,184,.25)"/>`;
  }).join('');
  const spokes=axes.map((a,i)=>{ const [x,y]=polar(cx,cy,maxR,i*360/axes.length); return `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="rgba(148,163,184,.25)"/>`; }).join('');
  const poly=axes.map(([k],i)=>{ const r=maxR*(clamp(METRICS[k]?.score)||0); return polar(cx,cy,r,i*360/axes.length).join(','); }).join(' ');
  const labels=axes.map(([k,l],i)=>{ const [x,y]=polar(cx,cy,maxR+24,i*360/axes.length); return `<text x="${x}" y="${y}" text-anchor="middle" dominant-baseline="middle" fill="#cbd5e1" font-size="11">${esc(l)}</text>`; }).join('');
  document.getElementById('radar').innerHTML = `<svg viewBox="0 0 360 300" role="img" aria-label="Quality radar chart">${rings}${spokes}<polygon points="${poly}" fill="rgba(96,165,250,.35)" stroke="#60a5fa" stroke-width="3"/>${labels}</svg><div class="mini">N/A judge metrics are excluded from this radar, not counted as zero.</div>`;
}
function renderDonut() {
  const rows=DATA.rows||[]; const pass=rows.filter(r=>r.status==='PASS').length; const fail=rows.length-pass; const pctPass=rows.length ? pass/rows.length : 0; const deg=pctPass*360;
  document.getElementById('donutPanel').innerHTML = `<div class="donutWrap"><div class="donut" style="background:conic-gradient(var(--pass) 0deg ${deg}deg, var(--fail) ${deg}deg 360deg)"><div class="donutInner"><div><strong>${(pctPass*100).toFixed(0)}%</strong><br><span class="mini">PASS</span></div></div></div><div class="legend"><div><span class="dot" style="background:var(--pass)"></span>${pass} passed steps</div><div><span class="dot" style="background:var(--fail)"></span>${fail} failed steps</div><div class="mini">Total rows: ${rows.length}</div></div></div>`;
}
function colorFor(v) { const c=clamp(v); if(c===null) return 'rgba(245,158,11,.22)'; if(c>=.85) return 'rgba(34,197,94,.30)'; if(c>=.70) return 'rgba(245,158,11,.30)'; return 'rgba(239,68,68,.30)'; }
function rowScore(r,k) {
  if(k==='map') return mean([r.mapped,r.method_exists,r.locator_exists,r.locator_contract_valid,r.variable_matches_page]);
  if(k==='text') return mean([r.token_f1,r.rougeL,r.bleu]);
  if(k==='golden') return mean([r.expected_call_match,r.expected_page_match,r.expected_method_match,r.expected_locator_match].filter(v=>v!==''&&v!==undefined&&v!==null));
  if(k==='auto') return mean([r.page_file_exists,r.method_exists,r.locator_exists,r.locator_contract_valid,r.variable_matches_page]);
  if(k==='ctx') return r.locator_context || r.method_context ? 1 : 0;
  if(k==='status') return r.status==='PASS'?1:0;
  return null;
}
function renderHeatmap() {
  const rows=(DATA.rows||[]).slice(0,30); const heads=['Step','Mapping','Text','Golden','Automation','Context','Status'];
  const header=`<div class="heatRow">${heads.map(h=>`<div class="heatHeader">${esc(h)}</div>`).join('')}</div>`;
  const body=rows.map(r=>{
    const vals=[['map','Mapping'],['text','Text'],['golden','Golden'],['auto','Automation'],['ctx','Context'],['status','Status']];
    return `<div class="heatRow"><div class="mini">${esc(r.step_id||r.step_index)}</div>${vals.map(([k])=>{ const v=rowScore(r,k); return `<div class="heatCell" style="background:${colorFor(v)}">${pct(v)}</div>`; }).join('')}</div>`;
  }).join('') || '<div class="small">No rows available.</div>';
  document.getElementById('heatmap').innerHTML=header+body;
}
function renderFilters() {
  const pages = [...new Set((DATA.rows||[]).map(r=>r.actual_page).filter(Boolean))].sort();
  document.getElementById('pageFilter').innerHTML = '<option value="">All pages</option>' + pages.map(p=>`<option>${esc(p)}</option>`).join('');
}
function filteredRows() {
  const q = document.getElementById('search').value.toLowerCase(); const st = document.getElementById('statusFilter').value; const pg = document.getElementById('pageFilter').value;
  return (DATA.rows||[]).filter(r => (!st || r.status===st) && (!pg || r.actual_page===pg) && (!q || JSON.stringify(r).toLowerCase().includes(q)));
}
function renderTable() {
  document.getElementById('thead').innerHTML = columns.map(([k,n])=>`<th onclick="sortBy('${k}')">${esc(n)}</th>`).join('');
  let rows = filteredRows(); rows.sort((a,b)=>{ const av=a[sortKey]??'', bv=b[sortKey]??''; return (av>bv?1:av<bv?-1:0)*(sortAsc?1:-1); }); visibleRows=rows;
  document.getElementById('tbody').innerHTML = rows.map(r=>`<tr>${columns.map(([k])=>cell(k,r[k],r)).join('')}</tr>`).join('');
}
function cell(k,v,r) {
  if(k==='status') return `<td><span class="pill ${v==='PASS'?'pass':'fail'}">${esc(fmt(v))}</span></td>`;
  if(k==='actual_call') return `<td><code>${esc(fmt(v))}</code></td>`;
  if(['token_f1','rougeL','bleu'].includes(k)) return `<td>${esc(fmt(v))}<div class="bar"><div class="fill" style="width:${Math.max(0,Math.min(1,Number(v||0)))*100}%"></div></div></td>`;
  return `<td>${esc(fmt(v))}</td>`;
}
function sortBy(k) { sortAsc = sortKey===k ? !sortAsc : true; sortKey=k; renderTable(); }
function renderDetails() {
  const g = DATA.gate||{}, b=DATA.backend_results||{}, gi=DATA.global_issues||{};
  const failureList = (g.failures||[]).map(f=>`<li>${esc(f.metric)}: ${esc(fmt(f.value))} ${esc(f.operator||'')} ${esc(fmt(f.threshold))}</li>`).join('') || '<li>No gate failures.</li>';
  const metricJson = Object.fromEntries(Object.entries(METRICS).map(([k,v])=>[k,v]));
  document.getElementById('details').innerHTML = `
    <details open><summary>Gate failures</summary><ul>${failureList}</ul></details>
    <details open><summary>Enterprise metric scores</summary><pre class="small">${esc(JSON.stringify(metricJson,null,2))}</pre></details>
    <details><summary>Backend results</summary><pre class="small">${esc(JSON.stringify(b,null,2))}</pre></details>
    <details><summary>Global architecture issues</summary><pre class="small">${esc(JSON.stringify(gi,null,2))}</pre></details>
    <details><summary>Summary JSON</summary><pre class="small">${esc(JSON.stringify(DATA.summary,null,2))}</pre></details>`;
}
function downloadVisibleCsv() {
  const keys = columns.map(c=>c[0]); const lines=[keys.join(',')];
  visibleRows.forEach(r=>lines.push(keys.map(k=>'"'+String(r[k]??'').replaceAll('"','""')+'"').join(',')));
  const blob=new Blob([lines.join('\n')],{type:'text/csv'}); const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='visible_model_validation_matrix.csv'; a.click(); URL.revokeObjectURL(a.href);
}
function resetFilters() { document.getElementById('search').value=''; document.getElementById('statusFilter').value=''; document.getElementById('pageFilter').value=''; renderTable(); }
['search','statusFilter','pageFilter'].forEach(id=>document.getElementById(id).addEventListener('input', renderTable));
renderCards(); renderScoreBars(); renderRadar(); renderDonut(); renderHeatmap(); renderFilters(); renderTable(); renderDetails();
</script>
</body>
</html>'''


def write_markdown_report(path: Path, summary: dict[str, Any], gate: dict[str, Any], artifacts: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    failures = gate.get('failures') or []
    lines = [
        '# Enterprise RAG Model Validation Matrix Report',
        '',
        f"Gate status: **{str(gate.get('status', 'unknown')).upper()}**",
        '',
        '## Executive summary',
        '',
        'The HTML dashboard includes management-friendly visualizations. LLM-as-judge metrics such as faithfulness, answer relevancy, contextual relevancy, contextual precision, contextual recall, and hallucination safety are shown as N/A unless DeepEval or RAGAS actually runs; deterministic/HF runs still show derived retrieval grounding, generation quality, automation correctness, and execution reliability.',
        '',
        '## Summary',
        '',
        '| Metric | Value |',
        '|---|---:|',
    ]
    for key in [
        'total_steps','step_coverage','method_existence_accuracy','locator_reference_accuracy','spec_shape_compliance',
        'avg_token_f1','avg_rougeL','avg_bleu','golden_available','playwright_final_status'
    ]:
        lines.append(f"| {key} | {summary.get(key, '')} |")
    lines += ['', '## Gate failures', '']
    if failures:
        for failure in failures:
            lines.append(f"- `{failure.get('metric')}` value `{failure.get('value')}` expected `{failure.get('operator')}` `{failure.get('threshold')}`")
    else:
        lines.append('- No gate failures.')
    lines += ['', '## Artifacts', '']
    for key, value in artifacts.items():
        lines.append(f"- `{key}`: `{value}`")
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
