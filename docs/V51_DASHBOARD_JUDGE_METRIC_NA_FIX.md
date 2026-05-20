# V51 Dashboard Judge Metric N/A Fix

## Problem
When the validation dashboard was generated with only:

```bash
--validation-backends deterministic,huggingface
```

LLM-as-judge metrics such as faithfulness, answer relevancy, contextual relevancy,
contextual precision, contextual recall, and hallucination safety could appear as `0%`.
That was misleading because those metrics are not produced by deterministic or
Hugging Face classification/text-similarity checks.

## Fix
The dashboard now clearly separates:

1. **Judge metrics** — require DeepEval or RAGAS.
   - Faithfulness
   - Answer relevancy
   - Contextual relevancy
   - Contextual precision
   - Contextual recall
   - Hallucination safety / risk

2. **Derived operational metrics** — safe to calculate from deterministic/HF output.
   - Retrieval grounding quality
   - Generation quality
   - Automation correctness
   - Execution reliability

If DeepEval/RAGAS are not enabled or are skipped, judge metrics are shown as:

```text
N/A - not evaluated, enable deepeval or ragas
```

They are no longer displayed as `0%`.

## Recommended commands

For local deterministic validation:

```bash
python -m enterprise_rag_playwright.cli generate-tests \
  --framework-dir examples/sample_framework \
  --testcase-file examples/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated \
  --model-validation \
  --validation-backends deterministic,huggingface
```

For full enterprise judge validation:

```bash
python -m enterprise_rag_playwright.cli generate-tests-from-catalog \
  --framework-dir examples/sample_framework \
  --catalog-file examples/functional_testcases/catalog.json \
  --workspace workspace \
  --output-dir output/generated \
  --model-validation \
  --validation-backends deterministic,huggingface,deepeval,ragas,ragaai
```

## Dashboard behavior
- `deterministic,huggingface`: judge metrics show **N/A**, derived metrics show scores.
- `deepeval,ragas`: judge metrics populate when evaluators return scores.
- N/A judge metrics are excluded from the radar chart instead of being counted as zero.
