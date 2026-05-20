from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from enterprise_rag_playwright.framework.enterprise_discovery import discover_complex_framework
from enterprise_rag_playwright.framework.parser import parse_page_methods, _find_block_end
from enterprise_rag_playwright.config import Settings
from enterprise_rag_playwright.utils.files import iter_files, read_text, write_text

_PROTECTED_METHOD_NAMES = {
    'constructor', 'open', 'login', 'beforeEach', 'afterEach', 'beforeAll', 'afterAll',
    'setup', 'teardown', 'dispose', 'navigate', 'goto'
}


def _all_source_text(framework_dir: Path) -> str:
    chunks: list[str] = []
    for path in iter_files(framework_dir, extensions={'.ts', '.js', '.tsx', '.jsx'}):
        if any(part in {'node_modules', '.git', 'dist', 'build', 'coverage', 'playwright-report', 'test-results'} for part in path.parts):
            continue
        chunks.append(read_text(path))
    return '\n'.join(chunks)


def _method_reference_count(source_text: str, method_name: str) -> int:
    # Counts declaration plus calls. If <=1, it normally means declaration only.
    return len(re.findall(rf'\b{re.escape(method_name)}\s*\(', source_text))


def _remove_page_method_by_lines(text: str, line_start: int, line_end: int) -> str:
    lines = text.splitlines()
    start = max(0, line_start - 1)
    end = min(len(lines), line_end)
    # Include immediately preceding generated comments but avoid deleting user documentation blocks aggressively.
    while start > 0 and lines[start - 1].strip().startswith('//') and any(token in lines[start - 1].lower() for token in ['generated', 'autofixed', 'todo', 'vibe']):
        start -= 1
    del lines[start:end]
    return '\n'.join(lines) + ('\n' if text.endswith('\n') else '')


def _test_local_functions(path: Path) -> list[dict[str, Any]]:
    text = read_text(path)
    found: list[dict[str, Any]] = []
    patterns = [
        re.compile(r'(?:async\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\('),
        re.compile(r'const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>'),
    ]
    for pattern in patterns:
        for m in pattern.finditer(text):
            name = m.group(1)
            count = len(re.findall(rf'\b{re.escape(name)}\s*\(', text))
            if count <= 1 and name not in _PROTECTED_METHOD_NAMES:
                found.append({'file': str(path), 'function_name': name, 'reference_count': count})
    return found


def analyze_unused_code(
    *,
    framework_dir: Path,
    settings: Settings,
    output_dir: Path,
    apply: bool = False,
    include_test_helpers: bool = False,
) -> dict[str, Any]:
    """Find unused page methods and test helpers. Apply mode is intentionally conservative."""
    output_dir.mkdir(parents=True, exist_ok=True)
    discovery = discover_complex_framework(framework_dir, settings)
    all_text = _all_source_text(framework_dir)
    unused_page_methods: list[dict[str, Any]] = []
    for page_file_raw in discovery.page_files:
        page_file = Path(page_file_raw)
        for method in parse_page_methods(page_file):
            if method.method_name.startswith('_') or method.method_name in _PROTECTED_METHOD_NAMES:
                continue
            ref_count = _method_reference_count(all_text, method.method_name)
            if ref_count <= 1:
                unused_page_methods.append({
                    'file': str(page_file),
                    'class_name': method.class_name,
                    'method_name': method.method_name,
                    'line_start': method.line_start,
                    'line_end': method.line_end,
                    'reference_count': ref_count,
                    'safe_to_remove': True,
                    'applied': apply,
                })
    unused_test_helpers: list[dict[str, Any]] = []
    for test_file_raw in discovery.test_files:
        unused_test_helpers.extend(_test_local_functions(Path(test_file_raw)))
    if apply:
        by_file: dict[str, list[dict[str, Any]]] = {}
        for item in unused_page_methods:
            by_file.setdefault(item['file'], []).append(item)
        for file_name, items in by_file.items():
            path = Path(file_name)
            text = read_text(path)
            for item in sorted(items, key=lambda x: int(x['line_start']), reverse=True):
                text = _remove_page_method_by_lines(text, int(item['line_start']), int(item['line_end']))
            write_text(path, text)
        # Test-helper removal is report-only unless explicitly added later; removing test helpers can break dynamic test factories.
    payload = {
        'framework_dir': str(framework_dir.resolve()),
        'apply': apply,
        'include_test_helpers': include_test_helpers,
        'unused_page_methods': unused_page_methods,
        'unused_test_helpers': unused_test_helpers if include_test_helpers else [],
        'summary': {
            'unused_page_method_count': len(unused_page_methods),
            'unused_test_helper_count': len(unused_test_helpers) if include_test_helpers else 0,
            'removed_page_method_count': len(unused_page_methods) if apply else 0,
            'removed_test_helper_count': 0,
        },
        'safety_note': 'Only page methods with no static references are removed in --apply mode. Test helper functions are reported, not deleted, to avoid breaking dynamic factories.',
    }
    target = output_dir / 'reports' / 'unused_code_report.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2), encoding='utf-8')
    return payload
