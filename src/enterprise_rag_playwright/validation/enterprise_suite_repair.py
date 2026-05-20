from __future__ import annotations

import json
from pathlib import Path

from enterprise_rag_playwright.config import Settings
from enterprise_rag_playwright.framework.analyzer import analyze_framework, write_manifest
from enterprise_rag_playwright.framework.enterprise_discovery import discover_complex_framework, write_discovery_report
from enterprise_rag_playwright.framework.locator_contract import enforce_decision_locator_contracts
from enterprise_rag_playwright.framework.locator_integrity import enforce_locator_file_integrity
from enterprise_rag_playwright.framework.page_integrity import enforce_page_files_integrity
from enterprise_rag_playwright.providers.base import LLMProvider
from enterprise_rag_playwright.validation.playwright_runner import attempt_runtime_repair, run_playwright_validation, write_validation_report


def _match_glob(framework_dir: Path, pattern: str) -> list[Path]:
    return sorted([p for p in framework_dir.glob(pattern) if p.is_file() and p.suffix.lower() in {'.ts', '.js'}])


def discover_test_files(framework_dir: Path, settings: Settings, test_glob: str | None = None, limit: int = 0) -> list[Path]:
    patterns = [test_glob] if test_glob else settings.framework_tests_globs
    found: list[Path] = []
    seen: set[str] = set()
    for pattern in patterns:
        if not pattern:
            continue
        for path in _match_glob(framework_dir, pattern):
            key = str(path.resolve())
            if key not in seen:
                seen.add(key)
                found.append(path)
    if limit and limit > 0:
        return found[:limit]
    return found


def repair_existing_suite(
    *,
    provider: LLMProvider,
    framework_dir: Path,
    workspace_dir: Path,
    output_dir: Path,
    settings: Settings,
    test_glob: str | None = None,
    limit: int = 0,
    dry_run: bool = False,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    reports_dir = output_dir / 'reports'
    reports_dir.mkdir(parents=True, exist_ok=True)
    discovery = discover_complex_framework(framework_dir, settings)
    discovery_path = write_discovery_report(discovery, output_dir)

    page_changes = enforce_page_files_integrity(framework_dir)
    locator_changes = enforce_locator_file_integrity(framework_dir)
    manifest = analyze_framework(framework_dir, settings=settings)
    write_manifest(manifest, workspace_dir)

    tests = discover_test_files(framework_dir, settings, test_glob=test_glob, limit=limit)
    results: list[dict] = []
    for spec in tests:
        validation = run_playwright_validation(spec, framework_dir, timeout_seconds=settings.validation_timeout_seconds)
        item = {
            'spec': str(spec),
            'initial_status': validation.get('status'),
            'final_status': validation.get('status'),
            'repair_rounds': 0,
            'changed_files': [],
            'failure_summary': validation.get('failure_summary', {}),
        }
        if dry_run or validation.get('status') != 'failed':
            results.append(item)
            continue
        rounds = 0
        changed: list[str] = []
        current = validation
        while current.get('status') == 'failed' and rounds < settings.max_validation_repair_rounds:
            error_message = '\n'.join(part for part in [current.get('stdout', ''), current.get('stderr', '')] if part).strip()
            repair_payload = attempt_runtime_repair(
                provider,
                framework_dir,
                workspace_dir,
                spec,
                error_message or 'Playwright runtime validation failed',
                max_files=settings.runtime_autofix_budget,
            )
            changed.extend(repair_payload.get('changed_files', []))
            # Do not trust the LLM blindly. Re-run deterministic guards after every repair.
            enforce_page_files_integrity(framework_dir)
            enforce_locator_file_integrity(framework_dir)
            current = run_playwright_validation(spec, framework_dir, timeout_seconds=settings.validation_timeout_seconds)
            rounds += 1
            if not repair_payload.get('changed_files'):
                break
        item.update({
            'final_status': current.get('status'),
            'repair_rounds': rounds,
            'changed_files': sorted(set(changed)),
            'failure_summary': current.get('failure_summary', {}),
        })
        results.append(item)

    payload = {
        'framework_dir': str(framework_dir.resolve()),
        'discovery_report': str(discovery_path),
        'total_specs': len(tests),
        'dry_run': dry_run,
        'page_integrity_changes': page_changes,
        'locator_integrity_changes': locator_changes,
        'passed': sum(1 for r in results if r.get('final_status') == 'passed'),
        'failed': sum(1 for r in results if r.get('final_status') == 'failed'),
        'skipped': sum(1 for r in results if r.get('final_status') == 'skipped'),
        'results': results,
    }
    target = reports_dir / 'enterprise_suite_repair_report.json'
    target.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    write_validation_report(output_dir, payload)
    return payload
