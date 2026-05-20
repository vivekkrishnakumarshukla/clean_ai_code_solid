from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from enterprise_rag_playwright.dom.capture_catalog import load_capture_catalog, save_captured_locators
from enterprise_rag_playwright.generation.catalog_materializer import materialize_pageobjects_from_catalog
from enterprise_rag_playwright.framework.enterprise_discovery import discover_complex_framework
from enterprise_rag_playwright.framework.parser import parse_inline_locator_definitions
from enterprise_rag_playwright.config import Settings
from enterprise_rag_playwright.utils.files import read_text, write_text


def _tokens(text: str) -> set[str]:
    aliases = {
        'username': 'user name username uname login id',
        'userName': 'user name username uname login id',
        'password': 'password pwd passcode',
        'login': 'login sign in signin submit',
        'checkout': 'checkout check out',
        'cart': 'cart basket trolley',
        'zip': 'zip postal postcode pincode',
        'postal': 'zip postal postcode pincode',
        'firstname': 'first name firstname given name',
        'lastname': 'last name lastname surname',
    }
    raw = re.findall(r'[a-z0-9]+', (text or '').lower())
    expanded: list[str] = []
    for token in raw:
        expanded.append(token)
        expanded.extend(re.findall(r'[a-z0-9]+', aliases.get(token, '')))
    return {t for t in expanded if len(t) > 1}


def _event_text(event: dict[str, Any]) -> str:
    el = event.get('element') or {}
    parts = [
        event.get('summary_text', ''), event.get('url', ''), event.get('title', ''),
        el.get('accessibleName', ''), el.get('ariaLabel', ''), el.get('label', ''),
        el.get('placeholder', ''), el.get('text', ''), el.get('directText', ''),
        el.get('id', ''), el.get('name', ''), el.get('testId', ''), el.get('title', ''),
    ]
    return ' '.join(str(p or '') for p in parts)


def _event_kind(event: dict[str, Any]) -> str:
    el = event.get('element') or {}
    kind = str(event.get('kind', '')).lower()
    tag = str(el.get('tag', '')).lower()
    role = str(el.get('role', '')).lower()
    input_type = str(el.get('inputType', '')).lower()
    if kind in {'input', 'change'} or tag in {'input', 'textarea'} or role == 'textbox':
        if input_type in {'button', 'submit', 'reset'} or role == 'button':
            return 'click'
        return 'input'
    if tag == 'select' or role == 'combobox':
        return 'select'
    if role in {'button', 'link'} or tag in {'button', 'a'} or kind == 'click':
        return 'click'
    return 'any'


def _locator_kind_from_key(key: str) -> str:
    low = key.lower()
    if any(t in low for t in ['input', 'textbox', 'username', 'password', 'email', 'zip', 'postal', 'firstname', 'lastname', 'first', 'last']):
        return 'input'
    if any(t in low for t in ['select', 'dropdown', 'combobox']):
        return 'select'
    if any(t in low for t in ['button', 'btn', 'link', 'menu', 'cart', 'checkout', 'login', 'close', 'icon']):
        return 'click'
    return 'any'


def _score(key: str, event: dict[str, Any], page_hint: str) -> float:
    wanted = _tokens(key)
    hay = _tokens(_event_text(event))
    score = float(len(wanted & hay))
    low_text = _event_text(event).lower()
    if key.lower() in low_text:
        score += 4
    kind = _locator_kind_from_key(key)
    event_kind = _event_kind(event)
    if kind == event_kind:
        score += 4
    elif kind != 'any' and event_kind != kind:
        score -= 8
    if page_hint and page_hint.lower().replace('page', '') in low_text:
        score += 2
    # Hard negative clues protect the common hallucination cases.
    negative_pairs = [
        ('username', ['password', 'login-button', 'submit']),
        ('password', ['username', 'login-button', 'submit']),
        ('zip', ['first', 'last', 'login']),
        ('postal', ['first', 'last', 'login']),
        ('first', ['last', 'zip', 'postal']),
        ('last', ['first', 'zip', 'postal']),
    ]
    low_key = key.lower()
    for clue, negatives in negative_pairs:
        if clue in low_key and any(n in low_text for n in negatives):
            score -= 10
    return score


def _js_string(value: str) -> str:
    return json.dumps(str(value or ''))


def _regex_name(value: str) -> str:
    escaped = re.escape(str(value or '').strip())
    return f"/{escaped}/i" if escaped else "//i"


def expression_from_capture_event(event: dict[str, Any]) -> str:
    """Return a Playwright locator expression for inline page-class locators."""
    el = event.get('element') or {}
    test_id = el.get('testId') or ''
    role = el.get('role') or ''
    name = el.get('accessibleName') or el.get('ariaLabel') or el.get('label') or el.get('text') or ''
    placeholder = el.get('placeholder') or ''
    label = el.get('label') or ''
    css = el.get('css') or event.get('selector_css') or ''
    xpath = event.get('selector_xpath') or ''
    if test_id:
        return f"this.page.getByTestId({_js_string(test_id)})"
    if role and name:
        return f"this.page.getByRole({_js_string(role)}, {{ name: {_regex_name(name)} }})"
    if label:
        return f"this.page.getByLabel({_regex_name(label)})"
    if placeholder:
        return f"this.page.getByPlaceholder({_regex_name(placeholder)})"
    if name and _event_kind(event) == 'click':
        return f"this.page.getByText({_regex_name(name)})"
    if css:
        return f"this.page.locator({_js_string(css)})"
    if xpath:
        return f"this.page.locator({_js_string(xpath)})"
    return "this.page.locator('body')"


def refresh_inline_locators_from_catalog(
    *,
    framework_dir: Path,
    catalog_path: Path,
    settings: Settings,
    output_dir: Path,
    apply: bool = False,
    min_score: float = 4.0,
) -> dict[str, Any]:
    catalog = load_capture_catalog(catalog_path)
    events = list(catalog.get('events') or [])
    output_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        'framework_dir': str(framework_dir.resolve()),
        'catalog_path': str(catalog_path.resolve()),
        'apply': apply,
        'event_count': len(events),
        'changes': [],
        'skipped': [],
    }
    discovery = discover_complex_framework(framework_dir, settings)
    page_files = [Path(p) for p in discovery.page_files]
    for page_file in page_files:
        definitions = parse_inline_locator_definitions(page_file)
        if not definitions:
            continue
        text = read_text(page_file)
        updated = text
        page_hint = page_file.stem
        for definition in definitions:
            candidates = sorted(((_score(definition.key, event, page_hint), event) for event in events), key=lambda x: (-x[0], int(x[1].get('sequence', 0))))
            if not candidates or candidates[0][0] < min_score:
                report['skipped'].append({'file': str(page_file), 'locator_key': definition.key, 'reason': 'no safe captured event match'})
                continue
            score, event = candidates[0]
            new_expr = expression_from_capture_event(event)
            old_expr = definition.value
            if old_expr.strip() == new_expr.strip():
                report['skipped'].append({'file': str(page_file), 'locator_key': definition.key, 'reason': 'already current', 'score': score})
                continue
            report['changes'].append({
                'file': str(page_file),
                'locator_key': definition.key,
                'old_expression': old_expr,
                'new_expression': new_expr,
                'score': score,
                'source_sequence': int(event.get('sequence', 0)),
                'source_text': _event_text(event)[:300],
                'applied': apply,
            })
            if apply:
                updated = updated.replace(old_expr, new_expr, 1)
        if apply and updated != text:
            write_text(page_file, updated)
    target = output_dir / 'reports' / 'inline_locator_refresh_report.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, indent=2), encoding='utf-8')
    return report


def refresh_locators_from_guided_capture(
    *,
    framework_dir: Path,
    session_path: Path,
    catalog_path: Path,
    settings: Settings,
    output_dir: Path,
    apply_inline: bool = False,
) -> dict[str, Any]:
    """Convert saved guided capture into locator updates for pageObjects and inline page locators."""
    if session_path.exists():
        save_captured_locators(session_path, catalog_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        'framework_dir': str(framework_dir.resolve()),
        'session_path': str(session_path.resolve()),
        'catalog_path': str(catalog_path.resolve()),
        'pageobjects': None,
        'inline_locators': None,
        'recommendation': 'Review reports first. Re-run with --apply-inline for inline locator replacement after review.',
    }
    po_dir = framework_dir / 'pageObjects'
    if po_dir.exists():
        report_path, decisions = materialize_pageobjects_from_catalog(
            framework_dir=framework_dir,
            catalog_path=catalog_path,
            report_dir=output_dir,
            workspace_dir=settings.workspace_dir,
        )
        result['pageobjects'] = {'report_path': str(report_path), 'decision_count': len(decisions)}
    inline = refresh_inline_locators_from_catalog(
        framework_dir=framework_dir,
        catalog_path=catalog_path,
        settings=settings,
        output_dir=output_dir,
        apply=apply_inline,
    )
    result['inline_locators'] = {
        'change_count': len(inline.get('changes') or []),
        'skipped_count': len(inline.get('skipped') or []),
        'applied': apply_inline,
        'report_path': str((output_dir / 'reports' / 'inline_locator_refresh_report.json').resolve()),
    }
    target = output_dir / 'reports' / 'guided_capture_locator_refresh_report.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result
