# V55 Inspector Guided Capture, Locator Refresh, and Cleanup

This build extends v54 without removing existing behavior.

## Why Inspector mode is documented now

Inspector mode is the recommended high-accuracy capture mode for complex or VPN-only applications. It lets the tester pause and interact intentionally with the application while the RAG framework records accessibility signals, stable attributes, text, CSS, XPath, and route information.

## New command: refresh-locators-from-capture

This command reuses `workspace/dom/guided_capture_session.json` and `workspace/dom/guided_capture_catalog.json` to update locator knowledge.

```bash
python -m enterprise_rag_playwright.cli refresh-locators-from-capture \
  --framework-dir C:/path/to/framework \
  --workspace workspace \
  --output-dir output/generated
```

Use `--apply-inline` only after reviewing the report when locators live inside page classes.

## New command: cleanup-unused-code

```bash
python -m enterprise_rag_playwright.cli cleanup-unused-code \
  --framework-dir C:/path/to/framework \
  --workspace workspace \
  --output-dir output/generated \
  --include-test-helpers
```

Use `--apply` to remove safe unused page methods. Test helper functions are report-only for safety.

## Recommended order for existing migrated suites

1. Analyze framework.
2. Index framework.
3. Start guided capture with `--inspector`.
4. Save captured locators.
5. Refresh locators from capture.
6. Re-index.
7. Repair existing suite in small batches.
8. Generate model validation dashboard.
9. Cleanup unused code in report-only mode first.
