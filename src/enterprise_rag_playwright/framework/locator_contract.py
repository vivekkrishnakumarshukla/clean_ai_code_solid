from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, List, Sequence

from enterprise_rag_playwright.dom.semantic_locator import heuristic_definition_for_step, locator_definition_for_element
from enterprise_rag_playwright.framework.parser import LocatorDefinition, PageMethod, parse_locator_definitions, parse_page_methods
from enterprise_rag_playwright.framework.page_catalog import page_object_file_for_class
from enterprise_rag_playwright.framework.patcher import replace_method_body, upsert_locator
from enterprise_rag_playwright.models.domain import FrameworkManifest, GenerationDecision, LocatorCandidate, StepAction
from enterprise_rag_playwright.utils.files import read_text, write_text

_GENERIC_TERMS = {
    'the','and','or','for','with','from','into','onto','page','button','input','field','textbox','text','label','link','icon','menu','list','item',
    'first','second','third','fourth','available','corner','right','left','top','bottom','click','enter','type','fill','verify','assert','validate',
    'check','select','dropdown','locator','element','value','expected','actual','pageobject','generated','step','application','url'
}
_NEGATIVE_CLUES = {
    'username': {'password','login-button','login button','logout','checkout','cart'},
    'user': {'password','login-button','logout','checkout','cart'},
    'password': {'username','user name','login-button','login button','logout','checkout','cart'},
    'login': {'logout'},
    'logout': {'login'},
    'checkout': {'login','logout','username','password'},
    'cart': {'login','logout','username','password'},
    'zip': {'first','last','username','password','login-button'},
    'postal': {'first','last','username','password','login-button'},
    'first': {'last','zip','postal','username','password'},
    'last': {'first','zip','postal','username','password'},
}
_SYNONYMS = {
    'username': {'username','user','user name','user-name','standard_user'},
    'user': {'username','user','user name'},
    'password': {'password','passwd','pwd','secret_sauce'},
    'login': {'login','log in','sign in','signin'},
    'logout': {'logout','log out','sign out','signout'},
    'checkout': {'checkout','check out'},
    'cart': {'cart','shopping cart','basket'},
    'zip': {'zip','postal','postcode','postal code','zip code'},
    'postal': {'zip','postal','postcode','postal code','zip code'},
    'firstname': {'first','first name','firstname'},
    'lastname': {'last','last name','lastname'},
    'products': {'products','inventory'},
}

@dataclass
class LocatorContractResult:
    valid: bool
    score: float
    locator_key: str = ''
    reason: str = ''
    expected_terms: list[str] | None = None
    matched_terms: list[str] | None = None
    negative_terms: list[str] | None = None
    locator_value: str = ''

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _split_camel(value: str) -> str:
    return re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', value or '')


def _normalize(text: str) -> str:
    text = _split_camel(text or '')
    text = text.replace('_', ' ').replace('-', ' ').replace('/', ' ')
    text = re.sub(r'\bcheck\s+out\b', 'checkout', text, flags=re.I)
    text = re.sub(r'\blog\s+in\b', 'login', text, flags=re.I)
    text = re.sub(r'\blog\s+out\b', 'logout', text, flags=re.I)
    return re.sub(r'\s+', ' ', text).strip().lower()


def _tokens(text: str) -> set[str]:
    normalized = _normalize(text)
    tokens = {t for t in re.findall(r'[a-z0-9]+', normalized) if len(t) > 1 and t not in _GENERIC_TERMS}
    # Keep compact compound forms used by method/locator names.
    compact = re.sub(r'[^a-z0-9]+', '', normalized)
    if compact in {'username','password','checkout','backhome','firstname','lastname'}:
        tokens.add(compact)
    if 'user name' in normalized:
        tokens.add('username')
    if 'first name' in normalized:
        tokens.add('firstname')
    if 'last name' in normalized:
        tokens.add('lastname')
    if 'postal' in normalized or 'zip' in normalized:
        tokens.update({'zip','postal'})
    return tokens


def strong_terms_for_step(step: StepAction) -> set[str]:
    if step.action == 'assert_text' and step.expected:
        base = step.expected
    elif step.action == 'assert_title' and step.expected:
        base = step.expected
    else:
        base = ' '.join([step.target or '', step.expected or '', step.raw_text or ''])
    terms = _tokens(base)
    # Intent-specific pruning reduces false positives such as username -> login button.
    if step.action == 'fill':
        if {'username','user'} & terms:
            return {'username'}
        if 'password' in terms:
            return {'password'}
        if {'zip','postal'} & terms:
            return {'zip','postal'}
        if {'firstname','first'} & terms:
            return {'firstname','first'}
        if {'lastname','last'} & terms:
            return {'lastname','last'}
    if step.action == 'click':
        if 'login' in terms:
            return {'login'}
        if 'logout' in terms:
            return {'logout'}
        if 'checkout' in terms:
            return {'checkout'}
        if 'cart' in terms:
            return {'cart'}
    return terms


def _locator_text(locator: LocatorDefinition | None = None, value: Any = None) -> str:
    raw = locator.value if locator is not None else value
    if isinstance(raw, str):
        payload = raw
    else:
        try:
            payload = json.dumps(raw, sort_keys=True, ensure_ascii=False)
        except Exception:
            payload = repr(raw)
    if locator is not None:
        payload = ' '.join([locator.key, locator.comment, payload])
    return _normalize(payload)


def _expanded_terms(terms: Iterable[str]) -> set[str]:
    expanded: set[str] = set()
    for term in terms:
        expanded.add(term)
        expanded.update(_tokens(term))
        expanded.update(_tokens(' '.join(_SYNONYMS.get(term, set()))))
    return expanded


def _negative_hits(expected: set[str], haystack: str) -> set[str]:
    hits: set[str] = set()
    for term in expected:
        for clue in _NEGATIVE_CLUES.get(term, set()):
            if clue in haystack:
                hits.add(clue)
    return hits


def locator_value_repr(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    except Exception:
        return repr(value)


def find_locator_by_key(locator_file: Path, locator_key: str) -> LocatorDefinition | None:
    if not locator_file.exists() or not locator_key:
        return None
    wanted = _normalize(locator_key).replace(' ', '')
    for locator in parse_locator_definitions(locator_file):
        if _normalize(locator.key).replace(' ', '') == wanted:
            return locator
    return None


def method_locator_key(method: PageMethod | None) -> str:
    if method is None:
        return ''
    patterns = [
        r"_resolveByKey\(\s*['\"]([^'\"]+)['\"]\s*\)",
        r"_selectorByKey\(\s*['\"]([^'\"]+)['\"]\s*\)",
    ]
    for pattern in patterns:
        match = re.search(pattern, method.body or '')
        if match:
            return match.group(1)
    return ''


def is_locator_compatible(step: StepAction, locator: LocatorDefinition | None = None, value: Any = None, *, minimum_score: float = 0.52) -> LocatorContractResult:
    if step.action in {'navigate', 'assert_title'}:
        return LocatorContractResult(True, 1.0, locator.key if locator else '', 'No element locator required for this action.', [], [], [], locator_value_repr(value if value is not None else (locator.value if locator else '')))
    haystack = _locator_text(locator, value)
    expected = strong_terms_for_step(step)
    if not expected:
        return LocatorContractResult(False, 0.0, locator.key if locator else '', 'No strong semantic target terms could be extracted.', [], [], [], locator_value_repr(value if value is not None else (locator.value if locator else '')))
    expanded = _expanded_terms(expected)
    hay_terms = _tokens(haystack)
    matched = sorted(expanded & hay_terms)
    negatives = sorted(_negative_hits(expected, haystack))
    phrase = _normalize(step.expected if step.action == 'assert_text' and step.expected else step.target or step.expected or '')
    phrase_hit = bool(phrase and phrase in haystack)
    score = 0.0
    if phrase_hit:
        score += 0.65
    if expected:
        score += min(0.7, len(matched) / max(1, min(2, len(expected))) * 0.7)
    if locator is not None and _normalize(locator.key) in haystack:
        score += 0.05
    if step.action == 'fill' and any(token in haystack for token in ['placeholder','textbox','input','label','name']):
        score += 0.08
    if step.action == 'click' and any(token in haystack for token in ['role button','button','link','text']):
        score += 0.08
    if negatives:
        score -= 0.65
    score = round(max(0.0, min(1.0, score)), 4)
    valid = score >= minimum_score and not negatives and bool(matched or phrase_hit)
    reason = 'compatible' if valid else 'rejected: expected target terms not supported by locator or negative clue found'
    return LocatorContractResult(valid, score, locator.key if locator else '', reason, sorted(expected), matched, negatives, locator_value_repr(value if value is not None else (locator.value if locator else '')))


def validate_method_locator_contract(step: StepAction, method: PageMethod | None, locator_file: Path) -> LocatorContractResult:
    if step.action in {'navigate', 'assert_title'}:
        return LocatorContractResult(True, 1.0, '', 'No element locator required for method action.', [], [], [], '')
    key = method_locator_key(method)
    if not key:
        return LocatorContractResult(False, 0.0, '', 'Method does not call this._resolveByKey(<locatorKey>).', sorted(strong_terms_for_step(step)), [], [], '')
    locator = find_locator_by_key(locator_file, key)
    if not locator:
        return LocatorContractResult(False, 0.0, key, f'Method references missing locator key: {key}', sorted(strong_terms_for_step(step)), [], [], '')
    result = is_locator_compatible(step, locator)
    result.locator_key = key
    return result


def _candidate_result(step: StepAction, candidate: LocatorCandidate) -> LocatorContractResult:
    result = is_locator_compatible(step, value=candidate.locator, minimum_score=0.45)
    # DOM candidates from the current accessibility snapshot deserve a small deterministic boost.
    if result.valid or result.score >= 0.42:
        summary_text = _normalize(json.dumps(candidate.element_summary or {}, ensure_ascii=False, sort_keys=True))
        extra_hits = sorted(_expanded_terms(strong_terms_for_step(step)) & _tokens(summary_text))
        if extra_hits:
            result.score = min(1.0, round(result.score + 0.15, 4))
            result.matched_terms = sorted(set(result.matched_terms or []) | set(extra_hits))
            result.valid = result.score >= 0.52 and not result.negative_terms
    return result


def choose_contract_locator(
    *,
    step: StepAction,
    locator_file: Path,
    preferred_key: str,
    locator_candidates: Sequence[LocatorCandidate] | None = None,
) -> tuple[str, Any, LocatorContractResult, bool]:
    """Return an approved locator key/value pair.

    The LLM is not allowed to be the source of truth here. Existing locators and live DOM
    candidates are scored against the functional-step intent. If no existing locator is safe,
    a new deterministic semantic locator is created from the best DOM/accessibility candidate
    or from the conservative heuristic fallback.
    """
    locator_candidates = list(locator_candidates or [])
    existing = parse_locator_definitions(locator_file) if locator_file.exists() else []
    scored_existing: list[tuple[float, LocatorDefinition, LocatorContractResult]] = []
    for locator in existing:
        result = is_locator_compatible(step, locator)
        if result.valid:
            # Prefer exact preferred key, then higher compatibility score, then stable semantic values.
            bonus = 0.08 if _normalize(locator.key).replace(' ', '') == _normalize(preferred_key).replace(' ', '') else 0.0
            scored_existing.append((result.score + bonus, locator, result))
    if scored_existing:
        scored_existing.sort(key=lambda item: item[0], reverse=True)
        _, locator, result = scored_existing[0]
        result.locator_key = locator.key
        return locator.key, _parse_locator_value(locator.value), result, False

    scored_candidates: list[tuple[float, LocatorCandidate, LocatorContractResult]] = []
    for candidate in locator_candidates:
        result = _candidate_result(step, candidate)
        if result.valid:
            scored_candidates.append((result.score + float(candidate.score or 0) * 0.05, candidate, result))
    if scored_candidates:
        scored_candidates.sort(key=lambda item: item[0], reverse=True)
        _, candidate, result = scored_candidates[0]
        key = _unique_locator_key(locator_file, preferred_key)
        return key, candidate.locator, result, True

    # Last deterministic fallback. This may still be generated from a heuristic, but it is transparent
    # and receives a low confidence contract reason in reports.
    key = _unique_locator_key(locator_file, preferred_key)
    value = heuristic_definition_for_step(step)
    result = is_locator_compatible(step, value=value, minimum_score=0.0)
    result.valid = True
    result.reason = 'heuristic fallback selected because no safe existing or DOM locator candidate matched; review recommended'
    result.locator_key = key
    return key, value, result, True


def _parse_locator_value(value: str) -> Any:
    text = (value or '').strip().rstrip(',')
    if text.startswith('{') or text.startswith('['):
        try:
            # Locator objects are written like JS object literals. Convert the common single-quoted
            # format to JSON conservatively for in-memory comparison only.
            jsonish = re.sub(r"'([^'\\]*(?:\\.[^'\\]*)*)'", lambda m: json.dumps(m.group(1)), text)
            jsonish = re.sub(r'([\{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:', r'\1"\2":', jsonish)
            return json.loads(jsonish)
        except Exception:
            return text
    return text.strip('"\'')


def _unique_locator_key(locator_file: Path, preferred_key: str) -> str:
    preferred = re.sub(r'[^A-Za-z0-9_]+', '', preferred_key or '') or 'generatedLocator'
    if not re.match(r'^[A-Za-z_]', preferred):
        preferred = 'generated' + preferred[:1].upper() + preferred[1:]
    existing = {loc.key for loc in parse_locator_definitions(locator_file)} if locator_file.exists() else set()
    if preferred not in existing:
        return preferred
    idx = 2
    while f'{preferred}{idx}' in existing:
        idx += 1
    return f'{preferred}{idx}'


def rebuild_method_body_with_locator(step: StepAction, locator_key: str) -> str:
    if step.action == 'assert_text':
        expected = step.expected or step.raw_text
        return "\n".join(['{', f"    const locator = this._resolveByKey('{locator_key}');", '    if (expectedText) await expect(locator).toContainText(expectedText);', f"    else await expect(locator).toContainText({json.dumps(expected)});", '  }'])
    if step.action == 'fill':
        return "\n".join(['{', f"    await this._resolveByKey('{locator_key}').fill(value);", '  }'])
    if step.action == 'set_date':
        return "\n".join(['{', f"    await this._resolveByKey('{locator_key}').fill(value);", '  }'])
    if step.action == 'select':
        return "\n".join(['{', f"    await this._resolveByKey('{locator_key}').selectOption(value);", '  }'])
    if step.action == 'check':
        return "\n".join(['{', f"    await this._resolveByKey('{locator_key}').check();", '  }'])
    if step.action == 'uncheck':
        return "\n".join(['{', f"    await this._resolveByKey('{locator_key}').uncheck();", '  }'])
    if step.action == 'wait':
        return "\n".join(['{', f"    await this._resolveByKey('{locator_key}').waitFor();", '  }'])
    return "\n".join(['{', f"    await this._resolveByKey('{locator_key}').click();", '  }'])


def enforce_decision_locator_contracts(decisions: Sequence[GenerationDecision], framework_dir: Path, manifest: FrameworkManifest | None = None, report_dir: Path | None = None) -> list[dict[str, Any]]:
    changes: list[dict[str, Any]] = []
    for decision in decisions:
        if decision.is_unmapped or not decision.page_name or not decision.method_name:
            continue
        step = decision.step
        if step.action in {'navigate', 'assert_title'}:
            continue
        page_file = framework_dir / 'pages' / f'{decision.page_name}.js'
        if not page_file.exists():
            page_file = framework_dir / 'pages' / f'{decision.page_name}.ts'
        locator_file = page_object_file_for_class(framework_dir, manifest, decision.page_name) if manifest else framework_dir / 'pageObjects' / f'{decision.page_name}.js'
        inline_locator_mode = False
        if not locator_file.exists() and page_file.exists():
            # v53: TS enterprise frameworks often keep locators as class fields/getters in pages/*.ts.
            # Use the page file itself as the locator source for validation, but do not create a
            # separate pageObjects file unless the generation flow explicitly asks for it.
            locator_file = page_file
            inline_locator_mode = True
        method = next((m for m in parse_page_methods(page_file) if m.class_name == decision.page_name and m.method_name == decision.method_name), None)
        if method is None:
            continue
        result = validate_method_locator_contract(step, method, locator_file)
        if result.valid:
            if not decision.locator_key:
                decision.locator_key = result.locator_key
            continue
        preferred = decision.locator_key or method_locator_key(method) or re.sub(r'[^A-Za-z0-9_]+', '', decision.method_name[:1].lower() + decision.method_name[1:])
        locator_key, locator_value, selection_result, should_upsert = choose_contract_locator(step=step, locator_file=locator_file, preferred_key=preferred, locator_candidates=[])
        if should_upsert and inline_locator_mode:
            changes.append({
                'page': decision.page_name,
                'method': decision.method_name,
                'old_locator_key': method_locator_key(method),
                'new_locator_key': locator_key,
                'step': step.raw_text,
                'reason': 'inline locator mode: no safe existing locator found; method was not rewritten to a non-existent locator',
                'selection': selection_result.to_dict(),
                'skipped': True,
            })
            continue
        if should_upsert:
            upsert_locator(locator_file, locator_key, locator_value, comment='Deterministic locator contract guard')
        replace_method_body(page_file, decision.method_name, rebuild_method_body_with_locator(step, locator_key))
        old_key = method_locator_key(method)
        decision.locator_key = locator_key
        changes.append({
            'page': decision.page_name,
            'method': decision.method_name,
            'old_locator_key': old_key,
            'new_locator_key': locator_key,
            'step': step.raw_text,
            'reason': result.reason,
            'selection': selection_result.to_dict(),
        })
    if report_dir is not None:
        target = report_dir / 'reports' / 'locator_contract_guard.json'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({'changes': changes}, indent=2), encoding='utf-8')
    return changes


def write_portable_validation_schema(output_dir: Path) -> Path:
    target = output_dir / 'reports' / 'portable_model_validation_schema.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    schema = {
        'description': 'Portable schema for plugging the Model Validation Matrix into another test automation framework.',
        'required_fields': ['step_id', 'input_step', 'actual_call'],
        'recommended_fields': ['expected_call', 'expected_page', 'expected_method', 'expected_locator_key', 'retrieved_context', 'status'],
        'example_row': {
            'step_id': 'STEP_001',
            'input_step': 'Enter username as standard_user',
            'actual_call': "await loginPage.enterUsername('standard_user');",
            'expected_call': "await loginPage.enterUsername('standard_user');",
            'expected_page': 'LoginPage',
            'expected_method': 'enterUsername',
            'expected_locator_key': 'userNameInput',
            'retrieved_context': ['pages/LoginPage.js', 'pageObjects/LoginPage.js'],
        },
    }
    target.write_text(json.dumps(schema, indent=2), encoding='utf-8')
    return target
