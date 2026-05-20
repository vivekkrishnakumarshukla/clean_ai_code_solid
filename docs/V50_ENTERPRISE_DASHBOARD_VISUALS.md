# V50 Enterprise Dashboard Visualizations

This build extends V49 without changing the generation, locator, reuse, provider, or validation gates.

## Added to `model_validation_dashboard.html`

The dashboard is still self-contained and can be opened directly from disk. It now includes management-friendly visuals calculated from the runtime validation JSON embedded in the HTML:

- Management scorecard with horizontal metric bars
- Quality radar chart
- Pass/fail donut chart
- Step-level heatmap
- Executive risk narrative
- Enterprise metric detail JSON

## Enterprise metrics shown

| Metric | Meaning |
|---|---|
| Faithfulness | Whether generated calls are grounded in framework context |
| Answer relevancy | Whether generated calls answer the functional step intent |
| Contextual relevancy | Whether retrieved page/pageObject context is useful |
| Hallucination safety | Inverse of unsupported-output risk |
| Retrieval quality | Context precision/recall plus method and locator grounding |
| Generation quality | Token F1, ROUGE-L, BLEU, and golden method scores when available |
| Automation correctness | Page file, method, locator, page variable, spec shape, contract, and owner guards |
| Execution reliability | Playwright status plus framework architecture gates |
| Contextual precision | Whether retrieved context is precise enough for the generated action |
| Contextual recall | Whether enough context was retrieved for the testcase step |

## Backend score preference

When RAGAS or DeepEval scores are present, the dashboard uses them. When they are absent, the dashboard falls back to deterministic framework metrics so the management report is never blank.

## Command

```bash
python -m enterprise_rag_playwright.cli generate-tests \
  --framework-dir examples/sample_framework \
  --testcase-file examples/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated \
  --model-validation \
  --validation-backends deterministic,huggingface,deepeval,ragas,ragaai
```

Open:

```text
output/generated/reports/model_validation_dashboard.html
```
