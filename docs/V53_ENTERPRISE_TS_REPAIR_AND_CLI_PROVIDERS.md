# V53 Enterprise TypeScript Repair and CLI Provider Layer

This build extends v52 without removing existing features. It is designed for large Playwright TypeScript frameworks migrated from Selenium Java, including repos with 200+ specs, nested module folders, inline locators inside page classes, VPN-only apps, shadow DOM, API checks, and DB checks.

## What problem this solves

Earlier builds worked well for small clean POM projects where:

```text
/tests
/pages
/pageObjects
```

Large migrated enterprise repos are different:

```text
tests/auth/login/*.spec.ts
tests/cart/regression/*.spec.ts
modules/order/pages/*.ts
src/e2e/smoke/*.spec.ts
pages contain locators directly
no pageObjects folder exists
VPN/auth storage is required
shadow DOM/API/DB validations exist
```

V53 adds an enterprise discovery and repair layer that detects this structure instead of assuming a fixed folder layout.

## New deterministic rules

1. Specs remain orchestration files.
2. Existing page methods are preferred before new methods are generated.
3. If locators are inline in page classes, they are treated as the locator source of truth.
4. If `pageObjects` exists, it remains supported.
5. LLM output is always validated by deterministic guards before file changes are accepted.
6. Shadow DOM steps avoid XPath-first repair where possible.
7. Suite repair runs one spec at a time so 200 tests can be repaired in batches.

## New commands

### 1. Discover a complex framework

```bash
python -m enterprise_rag_playwright.cli analyze-complex-framework \
  --framework-dir path/to/playwright-ts-framework \
  --workspace workspace \
  --output-dir output/generated
```

Output:

```text
output/generated/reports/enterprise_framework_discovery.json
workspace/index/framework_manifest.json
```

### 2. Add optional enterprise API/DB utility templates

```bash
python -m enterprise_rag_playwright.cli prepare-enterprise-framework \
  --framework-dir path/to/playwright-ts-framework
```

Creates only missing optional files:

```text
utils/apiClient.ts
utils/dbClient.ts
AGENTS.md
```

### 3. Repair existing migrated specs one by one

Dry-run first:

```bash
python -m enterprise_rag_playwright.cli repair-existing-suite \
  --framework-dir path/to/playwright-ts-framework \
  --workspace workspace \
  --output-dir output/generated \
  --test-glob "**/tests/**/*.spec.ts" \
  --limit 5 \
  --dry-run
```

Then repair a small batch:

```bash
python -m enterprise_rag_playwright.cli repair-existing-suite \
  --framework-dir path/to/playwright-ts-framework \
  --workspace workspace \
  --output-dir output/generated \
  --test-glob "**/tests/auth/**/*.spec.ts" \
  --limit 10
```

Output:

```text
output/generated/reports/enterprise_suite_repair_report.json
```

## Provider modes

### API-key mode

```env
LLM_PROVIDER=openai
EMBEDDING_PROVIDER=openai
OPENAI_API_KEY=...
```

```env
LLM_PROVIDER=deepseek
EMBEDDING_PROVIDER=openai
DEEPSEEK_API_KEY=...
OPENAI_API_KEY=...
```

### CLI mode

CLI mode does not store LLM keys in this repo. It delegates chat/repair prompts to a locally authenticated CLI.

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

For enterprise-specific syntax, override the command:

```env
LLM_PROVIDER=external_cli
EMBEDDING_PROVIDER=local_hash
EXTERNAL_LLM_COMMAND=your-cli --non-interactive --input {prompt_file}
```

## Why embeddings are separate in CLI mode

Claude/Codex/Copilot CLI are chat/coding agents. They do not provide the framework embedding API used by the RAG indexer. Therefore use one of:

```env
EMBEDDING_PROVIDER=openai
EMBEDDING_PROVIDER=azure_openai
EMBEDDING_PROVIDER=bedrock_cohere
EMBEDDING_PROVIDER=local_hash
```

`local_hash` is private and keyless, but less semantic than hosted embeddings.

## Management explanation

V53 adds a safety layer around LLM repair. The AI can suggest repairs, but deterministic validators decide whether those repairs are allowed. The framework first discovers how the enterprise repo is structured, then repairs tests one at a time, and finally produces validation reports that show pass/fail, repair attempts, locator-contract status, and model-validation scores.
