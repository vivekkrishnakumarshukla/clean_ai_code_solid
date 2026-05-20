from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from enterprise_rag_playwright.config import Settings
from enterprise_rag_playwright.framework.parser import parse_inline_locator_definitions, parse_page_methods
from enterprise_rag_playwright.utils.files import iter_files, read_text

IGNORED_DIR_PARTS = {
    'node_modules', '.git', '.idea', '.vscode', 'dist', 'build', 'coverage',
    'playwright-report', 'test-results', 'blob-report', '.auth', '__pycache__'
}

@dataclass(slots=True)
class DiscoveryResult:
    framework_dir: str
    source_files: int
    page_files: list[str]
    test_files: list[str]
    fixture_files: list[str]
    api_files: list[str]
    db_files: list[str]
    inline_locator_files: list[str]
    page_object_files: list[str]
    notes: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except Exception:
        return path.as_posix()


def _ignored(path: Path) -> bool:
    return bool(set(path.parts) & IGNORED_DIR_PARTS)


def _match_any(rel: str, patterns: Iterable[str]) -> bool:
    p = Path(rel)
    return any(p.match(pattern) for pattern in patterns if pattern)


def _looks_like_page_file(path: Path, text: str) -> bool:
    rel = path.as_posix().lower()
    stem = path.stem.lower()
    if '/tests/' in rel or stem.endswith(('.spec', '.test')):
        return False
    if 'page' in stem and re.search(r'\bclass\s+[A-Za-z_][A-Za-z0-9_]*', text):
        return True
    if re.search(r'\bclass\s+[A-Za-z_][A-Za-z0-9_]*\s+extends\s+[A-Za-z_][A-Za-z0-9_]*Page\b', text):
        return True
    if parse_page_methods(path) and parse_inline_locator_definitions(path):
        return True
    return False


def _looks_like_test_file(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith(('.spec.ts', '.test.ts', '.spec.js', '.test.js'))


def _looks_like_fixture(path: Path) -> bool:
    rel = path.as_posix().lower()
    return '/fixtures/' in rel or '/testfixtures/' in rel or 'fixture' in path.name.lower()


def _looks_like_api_file(text: str) -> bool:
    low = text.lower()
    return any(token in low for token in ['request.newcontext', 'apirequestcontext', 'axios.', 'fetch(', 'supertest', 'got('])


def _looks_like_db_file(text: str) -> bool:
    low = text.lower()
    return any(token in low for token in ['createpool(', 'pg.', 'mysql2', 'oracledb', 'mssql', 'mongodb', 'sequelize', 'typeorm'])


def classify_framework_file(path: Path, framework_dir: Path, settings: Settings | None = None) -> str:
    rel = _rel(path, framework_dir)
    low = rel.lower()
    if _ignored(path):
        return 'ignored'
    if 'pageobjects/' in low or 'page-objects/' in low or '/objects/' in low:
        return 'page_locators'
    if settings:
        if _match_any(rel, settings.framework_tests_globs):
            return 'test'
        if _match_any(rel, settings.framework_fixtures_globs):
            return 'fixture'
        if _match_any(rel, settings.framework_pages_globs):
            return 'page_methods'
    if _looks_like_test_file(path):
        return 'test'
    text = read_text(path) if path.exists() else ''
    if _looks_like_fixture(path):
        return 'fixture'
    if _looks_like_page_file(path, text):
        return 'page_methods'
    if _looks_like_api_file(text):
        return 'api'
    if _looks_like_db_file(text):
        return 'db'
    return 'code'


def discover_complex_framework(framework_dir: Path, settings: Settings) -> DiscoveryResult:
    source_files = 0
    page_files: list[str] = []
    test_files: list[str] = []
    fixture_files: list[str] = []
    api_files: list[str] = []
    db_files: list[str] = []
    inline_locator_files: list[str] = []
    page_object_files: list[str] = []
    notes: list[str] = []
    for path in iter_files(framework_dir, extensions={'.ts', '.js', '.tsx', '.jsx'}):
        if _ignored(path):
            continue
        source_files += 1
        category = classify_framework_file(path, framework_dir, settings)
        if category == 'page_methods':
            page_files.append(str(path))
            if parse_inline_locator_definitions(path):
                inline_locator_files.append(str(path))
        elif category == 'page_locators':
            page_object_files.append(str(path))
        elif category == 'test':
            test_files.append(str(path))
        elif category == 'fixture':
            fixture_files.append(str(path))
        elif category == 'api':
            api_files.append(str(path))
        elif category == 'db':
            db_files.append(str(path))
    if not page_object_files and inline_locator_files:
        notes.append('No pageObjects folder detected; inline locators inside page classes will be used as the locator source of truth.')
    if len(test_files) > 100:
        notes.append('Large suite detected. Use repair-existing-suite with --test-glob and incremental batches.')
    if settings.shadow_dom_enabled:
        notes.append('Shadow DOM mode enabled. Prefer Playwright locators/getByRole/getByTestId; XPath is rejected for shadow-root targets.')
    return DiscoveryResult(
        framework_dir=str(framework_dir.resolve()),
        source_files=source_files,
        page_files=sorted(page_files),
        test_files=sorted(test_files),
        fixture_files=sorted(fixture_files),
        api_files=sorted(api_files),
        db_files=sorted(db_files),
        inline_locator_files=sorted(inline_locator_files),
        page_object_files=sorted(page_object_files),
        notes=notes,
    )


def write_discovery_report(result: DiscoveryResult, output_dir: Path) -> Path:
    target = output_dir / 'reports' / 'enterprise_framework_discovery.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result.to_dict(), indent=2), encoding='utf-8')
    return target
