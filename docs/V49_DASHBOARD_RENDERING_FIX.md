# V49 Dashboard Rendering Fix

This version extends v48 and fixes a blank `model_validation_dashboard.html` issue.

## Root cause

The generated dashboard JavaScript contained an invalid string literal inside the **Download visible CSV** function:

```js
lines.join('
')
```

When the Python HTML template was rendered, the `\n` sequence became a literal newline inside a JavaScript quoted string. That produced a JavaScript syntax error and stopped the dashboard from rendering.

## Fix

- Escaped the newline safely in the Python dashboard template so the browser receives valid JavaScript.
- Added a syntax smoke check for the generated dashboard JavaScript.
- Added a small loading/status line that disappears once the dashboard initializes. If JavaScript fails in the future, this makes the failure easier to identify instead of showing a completely blank page.

## Regenerate dashboard

Run generation with model validation enabled:

```bash
python -m enterprise_rag_playwright.cli generate-tests \
  --framework-dir examples/sample_framework \
  --testcase-file examples/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated \
  --model-validation \
  --validation-backends deterministic,huggingface
```

Then open:

```text
output/generated/reports/model_validation_dashboard.html
```

