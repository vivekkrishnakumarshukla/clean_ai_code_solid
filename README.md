# Enterprise Playwright RAG Framework v55

This build is an extension of the previous **v54** build. Existing features are kept intact. v55 adds a clearer inspector-guided locator workflow, saved-capture locator refresh, and conservative unused-code cleanup for large migrated suites.

The framework supports two major goals:

1. **Repair existing migrated Playwright suites** that were converted from Selenium Java to Playwright TypeScript/JavaScript.
2. **Generate new Playwright test scripts** from functional testcase `.md` files while reusing existing page methods and locators.

It is designed for small and large enterprise Playwright frameworks, including nested module-wise folders, inline locators inside page files, VPN-only applications, dynamic data, shadow DOM, API checks, DB utilities, and runtime/self-healing repair loops.

---

## 1. Important v55 additions

v55 keeps the v54 installation fix and adds these operational improvements:

1. **Inspector-first guided capture documentation** for high-accuracy locator identification.
2. **Saved guided capture reuse** for both new test generation and existing-suite locator refresh.
3. **`refresh-locators-from-capture` command** to apply captured locator knowledge to `pageObjects/` and inline locators inside `pages/*.ts` / `pages/*.js`.
4. **`cleanup-unused-code` command** to report unused page methods and test helper functions, with conservative `--apply` support for safe page-method removal only.
5. Updated README workflow for complex VPN applications and migrated Selenium-to-Playwright suites.

The package version is now:

```text
0.1.55
```

---

## 2. High-level architecture

The expected automation architecture is:

```text
Functional testcase / existing failing spec
        ↓
RAG + framework discovery
        ↓
Reusable page method selection or repair
        ↓
Locator Contract Guard validates method → locator mapping
        ↓
Generated or repaired Playwright spec
        ↓
Runtime validation + optional self-healing
        ↓
Optional saved guided-capture locator refresh + unused-code cleanup
        ↓
Model Validation Matrix + HTML dashboard
```

The generated spec should stay clean:

```text
tests/**/*.spec.ts or tests/**/*.spec.js
  → calls pages/<PageName>.ts or pages/<PageName>.js methods
      → page methods use locators
```

For frameworks where no `pageObjects/` folder exists, v54 supports locators kept directly inside page files such as:

```text
pages/LoginPage.ts
pages/cart/CartPage.ts
src/pages/checkout/CheckoutPage.ts
```

---

## 3. Installation

### 3.1 Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
python -m playwright install chromium
```

Optional evaluator dependencies for Hugging Face, DeepEval, RAGAS, ROUGE, and BLEU:

```powershell
python -m pip install -e ".[eval]"
```

Alternative:

```powershell
python -m pip install -r requirements-eval.txt
```

### 3.2 Git Bash / Linux / macOS

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
python -m playwright install chromium
```

Optional evaluator dependencies:

```bash
python -m pip install -e ".[eval]"
```

### 3.3 Verify installation

```bash
python -m enterprise_rag_playwright.cli --help
python -m enterprise_rag_playwright.cli index-framework --help
python -m enterprise_rag_playwright.cli repair-existing-suite --help
python -m enterprise_rag_playwright.cli generate-tests --help
python -m enterprise_rag_playwright.cli refresh-locators-from-capture --help
python -m enterprise_rag_playwright.cli cleanup-unused-code --help
```

---

## 4. Configure `.env`

Copy the example file:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

### 4.1 OpenAI mode

```env
LLM_PROVIDER=openai
EMBEDDING_PROVIDER=openai
OPENAI_API_KEY=your_openai_key
OPENAI_MODEL=gpt-5
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

### 4.2 DeepSeek for LLM + OpenAI embeddings

DeepSeek is used for chat/code repair. Since DeepSeek does not provide the embedding model in this framework, use OpenAI, Azure OpenAI, Bedrock Cohere, or local hash for embeddings.

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_deepseek_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat

EMBEDDING_PROVIDER=openai
OPENAI_API_KEY=your_openai_key
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
```

### 4.3 DeepSeek + local hash embeddings for offline testing

Use this only for pipeline testing. For enterprise retrieval quality, prefer OpenAI or Cohere embeddings.

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_deepseek_key
DEEPSEEK_MODEL=deepseek-chat

EMBEDDING_PROVIDER=local_hash
LOCAL_EMBEDDING_DIMENSIONS=1024
```

### 4.4 Claude CLI / Codex CLI / Copilot CLI mode

These modes do not store model API keys in `.env`. They call the locally authenticated CLI tools.

```env
LLM_PROVIDER=claude_cli
EMBEDDING_PROVIDER=local_hash
EXTERNAL_LLM_MODEL=sonnet
```

```env
LLM_PROVIDER=codex_cli
EMBEDDING_PROVIDER=local_hash
```

```env
LLM_PROVIDER=copilot_cli
EMBEDDING_PROVIDER=local_hash
```

You can override the CLI command with:

```env
EXTERNAL_LLM_COMMAND=
EXTERNAL_LLM_TIMEOUT_SECONDS=180
EXTERNAL_LLM_WORKING_DIR=
```

### 4.5 Enterprise strict guards

Keep these enabled for large migrated suites:

```env
PROGRAMMING_LANGUAGE=auto
LOCATOR_STORAGE_MODE=auto
INLINE_LOCATOR_DETECTION_ENABLED=true
STRICT_SUITE_REPAIR_MODE=true
RAG_STRICT_LOCATOR_CONTRACT=true
LOCATOR_CONTRACT_MIN_SCORE=0.52
```

---

## 5. Workflow A — Fix existing migrated Playwright TS/JS suite

Use this when you already have a Playwright framework containing many existing `.spec.ts` or `.spec.js` files.

Example structure:

```text
my-playwright-framework/
  tests/
    login/login.spec.ts
    cart/cart.spec.ts
    checkout/checkout.spec.ts
  pages/
    LoginPage.ts
    CartPage.ts
    CheckoutPage.ts
  playwright.config.ts
  package.json
```

### Step A1 — Install Node dependencies in the target Playwright framework

Run this inside your actual Playwright framework folder:

```bash
npm install
npx playwright install
```

or if your project uses pnpm:

```bash
pnpm install
pnpm exec playwright install
```

### Step A2 — Analyze the complex framework

From this RAG repo root:

```bash
python -m enterprise_rag_playwright.cli analyze-complex-framework \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated
```

Output:

```text
output/generated/reports/enterprise_framework_discovery.json
```

This detects nested test folders, page folders, inline locators, fixtures, API helpers, and DB utilities.

### Step A3 — Index the existing framework

```bash
python -m enterprise_rag_playwright.cli index-framework \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace
```

Run this again whenever methods, locators, or framework files are changed.

### Step A3.1 — Capture live locators with Inspector and refresh the migrated suite

For VPN/internal applications, connect to VPN first, then use Inspector mode. This is the recommended high-accuracy flow when locators were migrated from Selenium and are flaky or wrong.

```bash
python -m enterprise_rag_playwright.cli start-guided-capture \
  --base-url https://your-vpn-app-url \
  --workspace workspace \
  --inspector

python -m enterprise_rag_playwright.cli save-captured-locators \
  --workspace workspace
```

Refresh locator knowledge from the saved capture. First run report-only:

```bash
python -m enterprise_rag_playwright.cli refresh-locators-from-capture \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated
```

If your framework stores locators inside page classes and the report looks correct, apply safe inline replacements:

```bash
python -m enterprise_rag_playwright.cli refresh-locators-from-capture \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --apply-inline
```

Re-index after locator refresh:

```bash
python -m enterprise_rag_playwright.cli index-framework \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace
```

### Step A4 — Dry-run existing suite repair

Start with a small batch:

```bash
python -m enterprise_rag_playwright.cli repair-existing-suite \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --test-glob "**/tests/**/*.spec.ts" \
  --limit 5 \
  --dry-run
```

This only discovers and validates. It does not apply LLM/autofix changes.

### Step A5 — Repair a small batch

```bash
python -m enterprise_rag_playwright.cli repair-existing-suite \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --test-glob "**/tests/**/*.spec.ts" \
  --limit 5
```

After reviewing the report, increase the limit:

```bash
python -m enterprise_rag_playwright.cli repair-existing-suite \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --test-glob "**/tests/**/*.spec.ts" \
  --limit 20
```

For module-wise repair:

```bash
python -m enterprise_rag_playwright.cli repair-existing-suite \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --test-glob "**/tests/login/**/*.spec.ts"
```

### Step A6 — Validate one repaired script

```bash
python -m enterprise_rag_playwright.cli validate-generated \
  --framework-dir C:/path/to/my-playwright-framework \
  --spec-file C:/path/to/my-playwright-framework/tests/login/login.spec.ts \
  --workspace workspace \
  --output-dir output/generated
```

### Step A7 — Review repair reports

```text
output/generated/reports/enterprise_suite_repair_report.json
output/generated/playwright_validation_report.json
output/generated/reports/enterprise_framework_discovery.json
```

---

## 6. Workflow B — Generate new tests from functional testcase `.md` files

Use this when you have manual functional testcases and want new Playwright specs.

Example testcase:

```text
examples/functional_testcases/login_and_new_button.md
```

### Step B1 — Index the current framework

```bash
python -m enterprise_rag_playwright.cli index-framework \
  --framework-dir examples/sample_framework \
  --workspace workspace
```

For your actual project:

```bash
python -m enterprise_rag_playwright.cli index-framework \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace
```

### Step B2 — Recommended guided capture with Inspector for live UI locator knowledge

Use this when the application is accessible, including VPN environments. Inspector mode is recommended when locator accuracy is more important than speed because you can pause, inspect, pick locators, and intentionally interact with the exact elements that matter.

```bash
python -m enterprise_rag_playwright.cli start-guided-capture \
  --base-url https://your-vpn-app-url \
  --workspace workspace \
  --inspector
```

Normal headed mode is still available when you do not need Inspector:

```bash
python -m enterprise_rag_playwright.cli start-guided-capture \
  --base-url https://your-vpn-app-url \
  --workspace workspace
```

After interacting with the app and closing the browser, save the captured locator catalog:

```bash
python -m enterprise_rag_playwright.cli save-captured-locators \
  --workspace workspace
```

The files created are:

```text
workspace/dom/guided_capture_session.json
workspace/dom/guided_capture_catalog.json
```

### Step B2.1 — Reuse saved guided capture to refresh locators

Use this before generating new scripts or before repairing existing scripts when the UI changed.

Report-only mode:

```bash
python -m enterprise_rag_playwright.cli refresh-locators-from-capture \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated
```

Apply safe inline locator replacements inside `pages/*.ts` / `pages/*.js`:

```bash
python -m enterprise_rag_playwright.cli refresh-locators-from-capture \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --apply-inline
```

Reports:

```text
output/generated/reports/guided_capture_locator_refresh_report.json
output/generated/reports/inline_locator_refresh_report.json
output/generated/guided_catalog_materialization_report.json
```

### Step B3 — Generate one script from one `.md` file

```bash
python -m enterprise_rag_playwright.cli generate-tests \
  --framework-dir C:/path/to/my-playwright-framework \
  --testcase-file C:/path/to/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated
```

### Step B4 — Generate using guided locator catalog

This command first materializes locator knowledge from the guided capture catalog, then generates the test.

```bash
python -m enterprise_rag_playwright.cli generate-tests-from-catalog \
  --framework-dir C:/path/to/my-playwright-framework \
  --testcase-file C:/path/to/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated
```

Use `generate-tests` for one-by-one generation. Use `generate-tests-from-catalog` when guided capture locator catalog should be applied before generation.

### Step B5 — Re-index after new reusable methods/locators are added

```bash
python -m enterprise_rag_playwright.cli index-framework \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace
```

This helps the next testcase reuse the methods created by the previous testcase.

---

## 7. Cleanup unused page methods and test helper functions

Use this after a repair batch or after generating several scripts. The cleanup is intentionally conservative.

Report-only mode:

```bash
python -m enterprise_rag_playwright.cli cleanup-unused-code \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --include-test-helpers
```

Apply safe page-method removal only:

```bash
python -m enterprise_rag_playwright.cli cleanup-unused-code \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace \
  --output-dir output/generated \
  --apply
```

Output:

```text
output/generated/reports/unused_code_report.json
```

Safety rule:

```text
--apply removes only page methods with no static references.
Test helper functions are reported but not deleted automatically, because enterprise suites often use dynamic helpers, fixtures, or data-driven factories.
```

Re-run tests and re-index after cleanup:

```bash
python -m enterprise_rag_playwright.cli index-framework \
  --framework-dir C:/path/to/my-playwright-framework \
  --workspace workspace
```

---

## 8. Model Validation Matrix and enterprise dashboard

The validation matrix proves whether the generated or repaired automation is correct, reusable, grounded, and executable.

### Step C1 — Generate with deterministic validation

```bash
python -m enterprise_rag_playwright.cli generate-tests \
  --framework-dir C:/path/to/my-playwright-framework \
  --testcase-file C:/path/to/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated \
  --model-validation \
  --validation-backends deterministic,huggingface
```

### Step C2 — Generate with golden expected calls

Golden file enables token precision, token recall, token F1, ROUGE, and BLEU.

```bash
python -m enterprise_rag_playwright.cli generate-tests \
  --framework-dir C:/path/to/my-playwright-framework \
  --testcase-file C:/path/to/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated \
  --model-validation \
  --golden-file validation/golden_login_sample.json \
  --validation-backends deterministic,huggingface
```

### Step C3 — Management/demo validation with judge metrics

Use this only when evaluator dependencies and judge-model credentials are configured.

```bash
python -m enterprise_rag_playwright.cli generate-tests-from-catalog \
  --framework-dir C:/path/to/my-playwright-framework \
  --testcase-file C:/path/to/functional_testcases/login_and_new_button.md \
  --workspace workspace \
  --output-dir output/generated \
  --model-validation \
  --golden-file validation/golden_login_sample.json \
  --validation-backends deterministic,huggingface,deepeval,ragas,ragaai
```

### Step C4 — Open the dashboard

```text
output/generated/reports/model_validation_dashboard.html
```

Main outputs:

```text
output/generated/reports/model_validation_matrix.csv
output/generated/reports/model_validation_summary.json
output/generated/reports/model_validation_gate.json
output/generated/reports/model_validation_report.json
output/generated/reports/model_validation_executive_report.md
output/generated/reports/model_validation_dashboard.html
```

---

## 9. Portable Model Validation Matrix

The validation matrix is designed to be portable. Another automation framework can produce a compatible traceability file and reuse the same report concept.

Export the schema:

```bash
python -m enterprise_rag_playwright.cli export-validation-schema \
  --output-dir output/generated
```

Output:

```text
output/generated/reports/portable_model_validation_schema.json
```

Portable row concept:

```json
{
  "step_id": "STEP_001",
  "input_step": "Enter username as standard_user",
  "actual_call": "await loginPage.enterUsername('standard_user');",
  "expected_call": "await loginPage.enterUsername('standard_user');",
  "expected_page": "LoginPage",
  "expected_method": "enterUsername",
  "expected_locator_key": "userNameInput",
  "retrieved_context": ["pages/LoginPage.ts", "LoginPage.userNameInput"]
}
```

---

## 10. Complex website support notes

### VPN applications

Run commands after connecting to VPN. Use headed guided capture so authentication and UI states can be captured.

```bash
python -m enterprise_rag_playwright.cli start-guided-capture \
  --base-url https://internal-vpn-application \
  --workspace workspace
```

### Dynamic data

Keep test data in your framework data files when possible. The RAG layer should repair calls and locators, not hardcode unstable runtime data.

### Shadow DOM

Keep:

```env
SHADOW_DOM_ENABLED=true
```

The framework will not force XPath as the first strategy for shadow DOM-heavy pages. Prefer Playwright locators, role/name, test id, labels, and page methods.

### API and DB testing

Create optional enterprise utilities:

```bash
python -m enterprise_rag_playwright.cli prepare-enterprise-framework \
  --framework-dir C:/path/to/my-playwright-framework
```

Then wire your framework-specific API and DB helpers manually according to your company standards.

---

## 11. Important rules for large migrated suites

1. Start with `--dry-run`.
2. Repair small batches first, for example `--limit 5` or one module glob.
3. Re-index after repairs.
4. Keep `RAG_STRICT_LOCATOR_CONTRACT=true`.
5. Do not let LLM rewrite the full framework at once.
6. Prefer repairing page methods and locators over rewriting test specs.
7. For CLI providers, confirm the CLI works manually before running batch repair.
8. Do not commit real API keys or secrets.

---

## 12. Troubleshooting

### `subprocess-exited-with-error` during `python -m pip install -e .`

Fixed in v54. The package version is now valid PEP 440 syntax. Run:

```bash
python -m pip install --upgrade pip setuptools wheel
python -m pip install -e .
```

### Switching embedding provider/model

Delete the old vector index and rebuild it:

```bash
rm -rf workspace/index
python -m enterprise_rag_playwright.cli index-framework --framework-dir C:/path/to/my-playwright-framework --workspace workspace
```

Windows PowerShell:

```powershell
Remove-Item -Recurse -Force workspace\index
python -m enterprise_rag_playwright.cli index-framework --framework-dir C:/path/to/my-playwright-framework --workspace workspace
```

### DeepSeek embedding confusion

DeepSeek is used as LLM provider. For vector DB embeddings, use one of:

```env
EMBEDDING_PROVIDER=openai
EMBEDDING_PROVIDER=azure_openai
EMBEDDING_PROVIDER=bedrock_cohere
EMBEDDING_PROVIDER=local_hash
```

### Hugging Face / DeepEval / RAGAS not installed

Core generation still works. To enable optional validation metrics:

```bash
python -m pip install -e ".[eval]"
```

### CLI provider fails

Check the tool manually first:

```bash
claude --help
codex --help
gh copilot --help
```

Then configure:

```env
LLM_PROVIDER=claude_cli
EMBEDDING_PROVIDER=local_hash
```

---

## 12. Most used commands

```bash
# Install
python -m pip install -e .

# Analyze large framework
python -m enterprise_rag_playwright.cli analyze-complex-framework --framework-dir C:/repo/playwright-fw --workspace workspace --output-dir output/generated

# Index framework
python -m enterprise_rag_playwright.cli index-framework --framework-dir C:/repo/playwright-fw --workspace workspace

# Repair existing migrated specs, dry run
python -m enterprise_rag_playwright.cli repair-existing-suite --framework-dir C:/repo/playwright-fw --workspace workspace --output-dir output/generated --test-glob "**/tests/**/*.spec.ts" --limit 5 --dry-run

# Repair existing migrated specs
python -m enterprise_rag_playwright.cli repair-existing-suite --framework-dir C:/repo/playwright-fw --workspace workspace --output-dir output/generated --test-glob "**/tests/**/*.spec.ts" --limit 5

# Generate new spec from functional testcase
python -m enterprise_rag_playwright.cli generate-tests --framework-dir C:/repo/playwright-fw --testcase-file C:/repo/functional_testcases/login.md --workspace workspace --output-dir output/generated

# Generate new spec with validation dashboard
python -m enterprise_rag_playwright.cli generate-tests --framework-dir C:/repo/playwright-fw --testcase-file C:/repo/functional_testcases/login.md --workspace workspace --output-dir output/generated --model-validation --validation-backends deterministic,huggingface
```
