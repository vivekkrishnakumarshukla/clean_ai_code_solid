# V54 install and workflow fix

This build extends v53 without removing existing features.

## Fix

`python -m pip install -e .` previously failed because `pyproject.toml` used an invalid version string:

```text
0.1.0-v52
```

Python packaging requires PEP 440 version syntax. v54 changes the project version to:

```text
0.1.54
```

Core runtime dependencies are now declared in `pyproject.toml` so editable install can install the package and runtime dependencies.

## README update

The README was rewritten around two supported workflows:

1. Repair existing migrated Playwright TS/JS suites.
2. Generate new Playwright specs from functional testcase `.md` files.

It also includes provider examples for OpenAI, DeepSeek, local embeddings, and Claude/Codex/Copilot CLI modes.
